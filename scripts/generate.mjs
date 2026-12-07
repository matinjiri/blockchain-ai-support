import assert from "node:assert/strict";
import { writeFile } from "node:fs/promises";
import { checkChain, RpcError } from "./rpc.mjs";
import { contracts, deploy } from "./contracts.mjs";
import { observation, probeLookup } from "./evidence.mjs";
import { plan, STANDARD_PROFILE } from "./plan.mjs";
import { randomUUID } from "node:crypto";
import { requireDisposable } from "./disposable.mjs";

export async function generate(rpc, destination, profile = STANDARD_PROFILE) {
  requireDisposable(rpc);
  const runId = randomUUID();
  const network = await checkChain(rpc);
  assert.equal(await rpc("eth_blockNumber"), "0x0", "Restart Hardhat with a fresh chain");
  assert.deepEqual((await rpc("eth_getBlockByNumber", "pending", false)).transactions, [],
    "Start with an empty mempool");

  const accounts = await rpc("eth_accounts");
  const definitions = await contracts();
  const interfaces = Object.values(definitions).map((definition) => definition.abiInterface);
  await rpc("evm_setAutomine", true);
  const deployments = await deploy(accounts[profile.accountOffset], definitions, rpc);
  const rows = [];
  for (const entry of plan(accounts, definitions, deployments, profile)) {
    const { expected, request, expectedReason } = entry;
    if (entry.id === `${profile.prefix}pending-001`) await rpc("evm_setAutomine", false);
    request.nonce = await rpc("eth_getTransactionCount", request.from, "pending");
    let hash = null;
    let rejection = null;
    let rejectionEvidence = null;
    try {
      hash = await rpc("eth_sendTransaction", request);
    } catch (error) {
      if (expected !== "REJECTED" || !(error instanceof RpcError)) throw error;
      rejection = { ...error.details, method: "eth_sendTransaction" };
      rejectionEvidence = { scenarioId: entry.id, runId, ...error.exchange };
    }
    const row = await observation({ ...entry, interfaces, hash, rejection, query: rpc });
    assert.equal(row.observedOutcome, expected, entry.id);
    assert.equal(row.verifiedFailureReason?.name ?? null, expectedReason, entry.id);
    rows.push({ ...row, rejectionEvidence });
  }

  const lookupObservations = [
    await probeLookup(`0x${"ff".repeat(32)}`, rpc),
    await probeLookup("0x01", rpc),
  ];
  assert.deepEqual(lookupObservations.map(({ outcome }) => outcome), ["NOT_FOUND", "RPC_ERROR"]);

  const dataset = { schemaVersion: 2, runId, network, deployments, rows, lookupObservations };
  if (profile.name) dataset.profile = profile.name;
  await writeFile(destination, JSON.stringify(dataset) + "\n", { flag: "wx" });
  return dataset;
}
