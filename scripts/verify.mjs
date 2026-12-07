import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { checkChain, readOnlyRpc, RpcError } from "./rpc.mjs";
import { contracts } from "./contracts.mjs";
import { classify } from "./evidence.mjs";
import { plan, STANDARD_PROFILE } from "./plan.mjs";
import { Interface } from "ethers";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const failureAbi = new Interface([
  "error Unauthorized(address caller)", "error InvalidInput(uint256 value)",
  "error ScenarioError(uint256 code)", "error ERC20InsufficientAllowance(address spender,uint256 allowance,uint256 needed)",
  "error ERC20InsufficientBalance(address sender,uint256 balance,uint256 needed)",
]);

function withoutParserPosition(details) {
  // Hardhat's JSON column includes the request ID, which can differ during independent replay.
  const clean = (message) => typeof message === "string" ? message.replace(/ at line \d+ column \d+$/, "") : message;
  const { data } = details;
  return { ...details, message: clean(details.message),
    ...(data && typeof data.message === "string" ? { data: { ...data, message: clean(data.message) } } : {}) };
}

async function verifyFailure(rpc, transaction, receipt) {
  const trace = await rpc("debug_traceTransaction", transaction.hash, {
    disableMemory: true, disableStack: true, disableStorage: true,
  });
  assert.equal(trace.failed, true);
  const returnData = "0x" + (trace.returnValue ?? "").replace(/^0x/, "");
  const lastStep = trace.structLogs.at(-1);
  const evidence = { failed: true, returnData, lastStep };
  if (returnData === "0x") {
    assert.equal(lastStep.op, "JUMPI");
    assert.equal(lastStep.depth, 1);
    assert.ok(lastStep.gas < 10);
    assert.equal(receipt.gasUsed, transaction.gas);
    assert.ok(trace.structLogs.filter((step) => step.pc === lastStep.pc).length > 1);
    return { evidence, reason: { name: "OUT_OF_GAS", source: "debug_traceTransaction" } };
  }
  const decoded = failureAbi.parseError(returnData);
  assert.ok(decoded, "Execution trace returned an unrecognized error");
  return { evidence, reason: {
    name: decoded.name, signature: decoded.signature,
    arguments: Array.from(decoded.args, String), source: "debug_traceTransaction",
  } };
}

export async function verify(file, endpoint, profile = STANDARD_PROFILE) {
  const rpc = readOnlyRpc(endpoint);
  const { schemaVersion, runId, network, deployments, rows, lookupObservations, profile: recordedProfile } =
    JSON.parse(await readFile(file, "utf8"));
  assert.ok([1, 2].includes(schemaVersion));
  assert.equal(recordedProfile, profile.name);
  assert.deepEqual(network, await checkChain(rpc));
  const definitions = await contracts();
  const requestIds = new Set();
  const failureReasons = {};
  for (const deployment of Object.values(deployments)) {
    const receipt = await rpc("eth_getTransactionReceipt", deployment.hash);
    assert.equal(receipt?.status, "0x1");
    assert.equal(receipt.contractAddress, deployment.address);
    assert.notEqual(await rpc("eth_getCode", deployment.address, "latest"), "0x");
  }

  const accounts = await rpc("eth_accounts");
  const entries = new Map(plan(accounts, definitions, deployments, profile).map((entry) => [entry.id, entry]));
  const counts = { SUCCESS: 0, FAILED: 0, PENDING: 0, REJECTED: 0 };
  const hashes = new Set(Object.values(deployments).map(({ hash }) => hash));
  const pendingHashes = new Set();

  for (const row of rows) {
    const entry = entries.get(row.scenarioId);
    assert.ok(entry, `Unknown or duplicate ID ${row.scenarioId}`);
    entries.delete(row.scenarioId);
    assert.equal(row.scenario, entry.scenario);
    assert.equal(row.expectedOutcome, entry.expected);
    const { nonce, ...request } = row.request;
    assert.deepEqual(request, entry.request);
    assert.equal(row.sender, request.from);
    assert.equal(row.recipient, request.to);
    assert.equal(row.contractAddress, entry.contractAddress);
    assert.equal(row.transactionValueWei, BigInt(request.value).toString());
    assert.equal(row.gasLimit, BigInt(request.gas).toString());
    assert.equal(row.nonce, Number(nonce));

    let outcome;
    if (row.transactionHash === null) {
      assert.equal(entry.expected, "REJECTED");
      assert.equal(nonce, await rpc("eth_getTransactionCount", request.from, "pending"));
      const error = row.rpcError;
      assert.equal(error.method, "eth_sendTransaction");
      assert.equal(error.code, -32000);
      assert.equal(error.data?.message, error.message);
      if (row.scenario === "intrinsic-gas-too-low") {
        assert.equal(error.message, `Transaction requires at least 21000 gas but got ${BigInt(request.gas)}`);
      } else {
        const balance = BigInt(await rpc("eth_getBalance", request.from, "latest"));
        assert.ok(BigInt(request.value) > balance);
        assert.match(error.message, /enough funds to send tx/);
        assert.ok(error.message.endsWith(`sender's balance is: ${balance}.`));
      }
      if (schemaVersion === 2) {
        const evidence = row.rejectionEvidence;
        assert.equal(evidence.runId, runId);
        assert.equal(evidence.scenarioId, row.scenarioId);
        assert.ok(Number.isSafeInteger(evidence.request.id) && evidence.request.id > 0);
        assert.ok(!requestIds.has(evidence.request.id));
        requestIds.add(evidence.request.id);
        assert.deepEqual(evidence.request, {
          jsonrpc: "2.0", id: evidence.request.id, method: error.method, params: [row.request],
        });
        const { method, ...details } = error;
        assert.deepEqual(evidence.response, { jsonrpc: "2.0", id: evidence.request.id, error: details });
        assert.ok(Number.isFinite(Date.parse(evidence.timestamp)));
        assert.ok(Date.parse(evidence.timestamp) <= Date.parse(row.timestamp));
      }
      assert.equal(row.rawTransaction, null);
      assert.equal(row.rawReceipt, null);
      outcome = "REJECTED";
    } else {
      const hash = row.transactionHash;
      assert.ok(!hashes.has(hash), `Duplicate hash ${hash}`);
      hashes.add(hash);
      const transaction = await rpc("eth_getTransactionByHash", hash);
      const receipt = await rpc("eth_getTransactionReceipt", hash);
      assert.ok(transaction);
      assert.equal(transaction.hash, hash);
      assert.equal(transaction.nonce, nonce);
      assert.equal(transaction.from, request.from);
      assert.equal(transaction.to, request.to);
      assert.equal(transaction.value, request.value);
      assert.equal(transaction.input, request.data ?? "0x");
      assert.equal(transaction.gas, request.gas);
      assert.deepEqual(row.rawTransaction, transaction);
      assert.deepEqual(row.rawReceipt, receipt);
      assert.equal(row.rpcError, null);
      if (schemaVersion === 2) assert.equal(row.rejectionEvidence, null);
      const classification = classify(transaction, receipt);
      assert.ok(["SUCCESS", "FAILED", "PENDING"].includes(classification), row.scenarioId);
      if (receipt === null) {
        assert.equal(transaction.blockNumber, null);
        pendingHashes.add(hash);
        outcome = classification;
      } else {
        assert.equal(receipt.transactionHash, hash);
        assert.ok(["0x0", "0x1"].includes(receipt.status));
        outcome = classification;
        assert.equal(row.receiptStatus, Number(receipt.status));
        assert.equal(row.blockNumber, Number(receipt.blockNumber));
        assert.equal(row.gasUsed, BigInt(receipt.gasUsed).toString());
        assert.equal(row.effectiveGasPriceWei, BigInt(receipt.effectiveGasPrice).toString());
        assert.equal(row.transactionFeeWei,
          (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice)).toString());
        const block = await rpc("eth_getBlockByNumber", receipt.blockNumber, false);
        assert.ok(block.transactions.includes(hash));
        assert.equal(row.timestamp, new Date(Number(block.timestamp) * 1000).toISOString());
        assert.equal(row.timestampSource, "block");
        if (outcome === "FAILED") {
          const { reason, evidence } = await verifyFailure(rpc, transaction, receipt);
          assert.equal(reason.name, entry.expectedReason);
          failureReasons[reason.name] = (failureReasons[reason.name] ?? 0) + 1;
          assert.deepEqual(row.verifiedFailureReason, reason);
          assert.deepEqual(row.traceEvidence, evidence);
        }
      }
    }
    if (outcome !== "FAILED") {
      assert.equal(row.verifiedFailureReason, null);
      assert.equal(row.traceEvidence, null);
    }
    if (outcome === "PENDING" || outcome === "REJECTED") {
      for (const field of ["gasUsed", "effectiveGasPriceWei", "transactionFeeWei", "blockNumber", "receiptStatus"]) {
        assert.equal(row[field], null);
      }
      assert.equal(row.timestampSource, "observed_at");
      assert.ok(Number.isFinite(Date.parse(row.timestamp)));
    }
    assert.equal(row.observedOutcome, outcome);
    assert.equal(row.expectedOutcome, outcome);
    counts[outcome]++;
  }

  assert.equal(entries.size, 0);
  assert.deepEqual(counts, profile.counts);
  const pending = await rpc("eth_getBlockByNumber", "pending", false);
  assert.deepEqual(new Set(pending.transactions), pendingHashes);
  const latest = Number(await rpc("eth_blockNumber"));
  const minedHashes = new Set();
  for (let height = 1; height <= latest; height++) {
    const block = await rpc("eth_getBlockByNumber", `0x${height.toString(16)}`, false);
    block.transactions.forEach((hash) => minedHashes.add(hash));
  }
  assert.deepEqual(minedHashes, new Set([...hashes].filter((hash) => !pendingHashes.has(hash))));
  const unknown = `0x${"ff".repeat(32)}`;
  assert.equal(await rpc("eth_getTransactionByHash", unknown), null);
  assert.equal(await rpc("eth_getTransactionReceipt", unknown), null);
  assert.equal(lookupObservations.length, 2);
  assert.deepEqual(lookupObservations[0], { hash: unknown, outcome: "NOT_FOUND",
    rawTransaction: null, rawReceipt: null, rpcError: null });
  await assert.rejects(rpc("eth_getTransactionByHash", "0x01"), (error) => {
    assert.ok(error instanceof RpcError);
    const recorded = lookupObservations[1];
    assert.deepEqual({ ...recorded, rpcError: withoutParserPosition(recorded.rpcError) }, {
      hash: "0x01", outcome: "RPC_ERROR", rawTransaction: null, rawReceipt: null,
      rpcError: { method: "eth_getTransactionByHash", ...withoutParserPosition(error.details) },
    });
    return true;
  });
  return { verified: counts, minedIncludingDeployments: minedHashes.size,
    lookupChecks: ["NOT_FOUND", "RPC_ERROR"], failureReasons, correlatedRejections: requestIds.size,
    historicalRejections: schemaVersion === 1 ? counts.REJECTED : 0, latestBlock: latest };
}
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  if (process.argv.length > 4 || process.argv.slice(2).some((argument) => argument.startsWith("--"))) {
    throw new Error("Usage: node scripts/verify.mjs [dataset] [loopback endpoint]");
  }
  const file = process.argv[2] ?? new URL("../output/m1-dataset.json", import.meta.url);
  console.log(JSON.stringify(await verify(file, process.argv[3]), null, 2));
}
