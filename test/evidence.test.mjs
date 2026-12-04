import assert from "node:assert/strict";
import { test } from "node:test";
import { classify, probeLookup } from "../scripts/evidence.mjs";
import { requireDisposable, withDisposable } from "../scripts/disposable.mjs";
import { replayRejections } from "../scripts/replay.mjs";
import { RpcError, protectedEndpoint, readOnlyRpc } from "../scripts/rpc.mjs";

const hash = "0x" + "11".repeat(32);
const blockHash = "0x" + "22".repeat(32);
const blockNumber = "0x2";
const sender = "0x" + "33".repeat(20);
const tx = { hash, blockHash, blockNumber, from: sender, to: sender, nonce: "0x0",
  gas: "0x5208", value: "0x0", input: "0x" };
const receipt = { transactionHash: hash, blockHash, blockNumber, status: "0x1" };

for (const [scenario, transaction, result, expected] of [
  ["status 1 consistent", tx, receipt, "SUCCESS"],
  ["status 0 consistent", tx, { ...receipt, status: "0x0" }, "FAILED"],
  ["missing transaction with receipt", null, receipt, "RPC_ERROR"],
  ["mismatched transaction hash", tx, { ...receipt, transactionHash: blockHash }, "RPC_ERROR"],
  ["mismatched block hash", tx, { ...receipt, blockHash: hash }, "RPC_ERROR"],
  ["mismatched block number", tx, { ...receipt, blockNumber: "0x3" }, "RPC_ERROR"],
  ["invalid receipt status", tx, { ...receipt, status: "0x2" }, "RPC_ERROR"],
  ["empty transaction with receipt", {}, receipt, "RPC_ERROR"],
  ["malformed transaction without receipt", { ...tx, hash: "0x01" }, null, "RPC_ERROR"],
  ["pending without receipt", { ...tx, blockHash: null, blockNumber: null }, null, "PENDING"],
  ["pending with receipt", { ...tx, blockHash: null, blockNumber: null }, receipt, "RPC_ERROR"],
  ["mined without receipt", tx, null, "RPC_ERROR"],
  ["unknown with both results null", null, null, "NOT_FOUND"],
]) {
  test(`classifies ${scenario}`, () => assert.equal(classify(transaction, result), expected));
}

const details = { code: -32000, message: "test RPC failure", data: { detail: "preserved" } };
for (const method of ["eth_getTransactionByHash", "eth_getTransactionReceipt"]) {
  test(`attributes ${method} failures and preserves completed lookups`, async () => {
    const calls = [];
    const result = await probeLookup(hash, async (called, parameter) => {
      calls.push(called);
      assert.equal(parameter, hash);
      if (called === method) throw new RpcError(details);
      return tx;
    });
    const first = method === "eth_getTransactionByHash";
    assert.deepEqual(calls, first ? [method] : ["eth_getTransactionByHash", method]);
    assert.deepEqual(result, { hash, outcome: "RPC_ERROR", rawTransaction: first ? null : tx,
      rawReceipt: null, rpcError: { ...details, method } });
  });
}

test("rejects a consistent lookup pair for a different requested transaction", async () => {
  const result = await probeLookup(blockHash,
    async (method) => method === "eth_getTransactionByHash" ? tx : receipt);
  assert.equal(result.outcome, "RPC_ERROR");
  assert.equal(result.rawTransaction, tx);
  assert.equal(result.rawReceipt, receipt);
});

test("default RPC blocks writes, snapshots, mining and configuration before transport", async () => {
  const sent = [];
  const query = readOnlyRpc(undefined, async (url, init) => {
    const { id, method } = JSON.parse(init.body);
    sent.push({ url, method, redirect: init.redirect });
    return { ok: true, json: async () => ({ jsonrpc: "2.0", id, result: "0xca" }) };
  });
  for (const method of [
    "eth_sendTransaction", "eth_sendRawTransaction", "evm_mine", "hardhat_mine",
    "evm_snapshot", "evm_revert", "hardhat_reset", "evm_setAutomine",
    "evm_setIntervalMining", "hardhat_setBalance", "hardhat_setLoggingEnabled",
  ]) assert.throws(() => query(method), /Read-only RPC disallows/);
  assert.deepEqual(sent, []);
  assert.equal(await query("eth_blockNumber"), "0xca");
  assert.deepEqual(sent, [{ url: protectedEndpoint, method: "eth_blockNumber", redirect: "error" }]);
});

test("explicit replay rejects protected and unowned RPC clients before transport", async () => {
  let calls = 0;
  const unowned = () => { calls++; };
  assert.throws(() => requireDisposable(unowned), /owned by this run/);
  await assert.rejects(replayRejections(unowned, { rows: [] }), /owned by this run/);
  await assert.rejects(withDisposable(protectedEndpoint, () => { calls++; }), /port 8546/);
  assert.equal(calls, 0);
});

test("transport failure at receipt lookup preserves the transaction and failed method", async () => {
  const query = readOnlyRpc(undefined, async (_url, options) => {
    const { id, method } = JSON.parse(options.body);
    if (method === "eth_getTransactionReceipt") throw new Error("connection interrupted");
    return { ok: true, json: async () => ({ jsonrpc: "2.0", id, result: tx }) };
  });
  assert.deepEqual(await probeLookup(hash, query), {
    hash, outcome: "RPC_ERROR", rawTransaction: tx, rawReceipt: null,
    rpcError: { method: "eth_getTransactionReceipt", code: null, message: "connection interrupted" },
  });
});
