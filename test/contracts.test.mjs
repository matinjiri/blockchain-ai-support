import assert from "node:assert/strict";
import { test } from "node:test";
import { disposableEndpoint } from "../scripts/rpc.mjs";
import { withDisposable } from "../scripts/disposable.mjs";
import { call, contracts, deploy } from "../scripts/contracts.mjs";
import { classify, investigate } from "../scripts/evidence.mjs";
import { plan } from "../scripts/plan.mjs";

test("contracts on an owned disposable Hardhat node", async (t) => {
  await withDisposable(disposableEndpoint, async (rpc) => {
    const accounts = await rpc("eth_accounts");
    const [owner, empty, recipient] = accounts;
    const definitions = await contracts();
    const deployments = await deploy(owner, definitions, rpc);
    const tokenInterface = definitions.token.abiInterface;
    const interfaces = Object.values(definitions).map(({ abiInterface }) => abiInterface);
    const spender = deployments.scenarios.address;
    const supply = 10n ** 24n;

    const txData = (key, method, ...args) => call(definitions, deployments, key, method, ...args);
    const read = async (key, method, ...args) => {
      const result = await rpc("eth_call", txData(key, method, ...args), "latest");
      return definitions[key].abiInterface.decodeFunctionResult(method, result)[0];
    };
    const balance = async (address) => BigInt(await rpc("eth_getBalance", address, "latest"));
    const tokenBalance = (address) => read("token", "balanceOf", address);
    const allowance = () => read("token", "allowance", owner, spender);
    const tokenState = () => Promise.all([tokenBalance(owner), tokenBalance(recipient), allowance()]);
    const send = async (request) => {
      const hash = await rpc("eth_sendTransaction", { gas: "0x30d40", ...request });
      const transaction = await rpc("eth_getTransactionByHash", hash);
      const receipt = await rpc("eth_getTransactionReceipt", hash);
      return { hash, transaction, receipt };
    };
    const sendCall = (from, key, method, ...args) => send({ from, ...txData(key, method, ...args) });
    const event = (receipt, name, expected) => {
      assert.equal(receipt.logs.length, 1);
      assert.equal(receipt.logs[0].address, deployments.token.address);
      const decoded = tokenInterface.parseLog(receipt.logs[0]);
      assert.equal(decoded.name, name);
      assert.deepEqual(Array.from(decoded.args, (value) => String(value).toLowerCase()), expected);
    };
    const failure = async (result, name, args) => {
      const { hash, receipt, transaction } = result;
      assert.equal(classify(transaction, receipt), "FAILED");
      assert.deepEqual(receipt.logs, []);
      const { reason } = await investigate(hash, receipt, transaction, interfaces, rpc);
      assert.equal(reason?.name, name);
      if (args) assert.deepEqual(reason.arguments.map((value) =>
        /^0x[0-9a-f]{40}$/i.test(value) ? value.toLowerCase() : value), args);
    };

    await t.test("deployment initializes ERC-20 supply and scenario immutables", async () => {
      assert.equal(await read("token", "name"), "Local Test Token");
      assert.equal(await read("token", "symbol"), "LTT");
      assert.equal(await read("token", "decimals"), 18n);
      assert.equal(await read("token", "totalSupply"), supply);
      assert.equal(await tokenBalance(owner), supply);
      assert.equal((await read("scenarios", "owner")).toLowerCase(), owner);
      assert.equal((await read("scenarios", "token")).toLowerCase(), deployments.token.address);
    });

    await t.test("ETH transfer debits value and actual fee and credits recipient", async () => {
      const from = await balance(owner);
      const to = await balance(recipient);
      const { receipt } = await send({ from: owner, to: recipient, value: "0x7", gas: "0x5208" });
      assert.equal(receipt.status, "0x1");
      const fee = BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice);
      assert.ok(fee > 0n);
      assert.equal(await balance(owner), from - 7n - fee);
      assert.equal(await balance(recipient), to + 7n);
    });

    await t.test("ERC-20 transfer changes both balances and emits Transfer", async () => {
      const { receipt } = await sendCall(owner, "token", "transfer", recipient, 3n);
      assert.equal(receipt.status, "0x1");
      assert.deepEqual(await tokenState(), [supply - 3n, 3n, 0n]);
      event(receipt, "Transfer", [owner, recipient, "3"]);
    });

    await t.test("approval changes allowance only and emits Approval", async () => {
      const { receipt } = await sendCall(owner, "token", "approve", spender, 7n);
      assert.equal(receipt.status, "0x1");
      assert.deepEqual(await tokenState(), [supply - 3n, 3n, 7n]);
      event(receipt, "Approval", [owner, spender, "7"]);
    });

    await t.test("unauthorized pull cannot spend an approved funded source", async () => {
      const before = await tokenState();
      assert.ok(before[0] >= 2n && before[2] >= 2n);
      await failure(await sendCall(empty, "scenarios", "pull", owner, recipient, 2n),
        "Unauthorized", [empty]);
      assert.deepEqual(await tokenState(), before);
    });

    await t.test("authorized pull spends allowance and emits Transfer", async () => {
      const before = await tokenState();
      const { receipt } = await sendCall(owner, "scenarios", "pull", owner, recipient, 2n);
      assert.equal(receipt.status, "0x1");
      assert.deepEqual(await tokenState(), [before[0] - 2n, before[1] + 2n, before[2] - 2n]);
      event(receipt, "Transfer", [owner, recipient, "2"]);
    });

    await t.test("owner-only accepts the owner and rejects another caller", async () => {
      assert.equal((await sendCall(owner, "scenarios", "ownerOnly")).receipt.status, "0x1");
      await failure(await sendCall(empty, "scenarios", "ownerOnly"), "Unauthorized", [empty]);
    });

    await t.test("validation accepts nonzero input", async () => {
      assert.equal((await sendCall(owner, "scenarios", "validate", 1n)).receipt.status, "0x1");
    });

    const expectedArgs = {
      "insufficient-allowance": [spender, "0", "1"],
      "insufficient-token-balance": [empty, "0", "1"],
      "invalid-input": ["0"],
      "explicit-revert": ["Controlled revert"],
      "custom-error": ["42"],
    };
    const checked = new Set(["unauthorized-access"]);
    for (const entry of plan(accounts, definitions, deployments)) {
      if (entry.expected !== "FAILED" || checked.has(entry.scenario)) continue;
      checked.add(entry.scenario);
      await t.test(entry.scenario, async () => {
        const before = await tokenState();
        const emptyBefore = await tokenBalance(empty);
        await failure(await send(entry.request), entry.expectedReason, expectedArgs[entry.scenario]);
        assert.deepEqual(await tokenState(), before);
        assert.equal(await tokenBalance(empty), emptyBefore);
      });
    }
  });
});
