import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { readFile, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { join, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { withDisposable } from "../scripts/disposable.mjs";
import { generate } from "../scripts/generate.mjs";
import { disposableEndpoint, protectedEndpoint, readOnlyRpc } from "../scripts/rpc.mjs";
import { verify } from "../scripts/verify.mjs";

const directory = resolve(process.argv[2]);
const datasetFile = join(directory, "dataset.json");
const promotionFile = join(directory, "promote.request");
const stopFile = join(directory, "stop.request");
const readMethods = new Set([
  "eth_chainId", "web3_clientVersion", "eth_accounts", "eth_blockNumber",
  "eth_getBlockByNumber", "eth_getBlockByHash", "eth_getTransactionByHash",
  "eth_getTransactionReceipt", "eth_getTransactionCount", "eth_getCode",
  "eth_getBalance", "eth_call", "debug_traceTransaction",
]);

async function save(name, value) {
  await writeFile(join(directory, name), JSON.stringify(value, null, 2) + "\n", { flag: "wx" });
}

function relay() {
  return createServer(async (request, response) => {
    const reply = (id, code, message) => {
      response.writeHead(200, { "Content-Type": "application/json" });
      response.end(JSON.stringify({ jsonrpc: "2.0", id, error: { code, message } }));
    };
    if (request.method !== "POST" || request.url !== "/") {
      response.writeHead(405).end();
      return;
    }
    let body;
    try {
      let raw = "";
      for await (const chunk of request) {
        raw += chunk.toString("utf8");
        if (Buffer.byteLength(raw) > 262144) {
          response.writeHead(413).end();
          return;
        }
      }
      body = JSON.parse(raw);
    } catch {
      reply(null, -32700, "Invalid JSON");
      return;
    }
    if (!body || body.jsonrpc !== "2.0" || !Number.isSafeInteger(body.id)
        || typeof body.method !== "string" || !Array.isArray(body.params)) {
      reply(null, -32600, "Expected one JSON-RPC request with an integer ID");
      return;
    }
    if (!readMethods.has(body.method)) {
      reply(body.id, -32601, "Method is outside the baseline read allowlist");
      return;
    }
    try {
      const upstream = await fetch(disposableEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
        redirect: "error",
        signal: AbortSignal.timeout(9000),
      });
      const value = await upstream.text();
      response.writeHead(upstream.status, { "Content-Type": "application/json" });
      response.end(value);
    } catch {
      reply(body.id, -32000, "Baseline chain unavailable");
    }
  });
}

await withDisposable(disposableEndpoint, async (rpc, node) => {
  const dataset = await generate(rpc, datasetFile);
  const verification = await verify(datasetFile, disposableEndpoint);
  const sha256 = createHash("sha256").update(await readFile(datasetFile)).digest("hex");
  const latest = await rpc("eth_getBlockByNumber", "latest", false);
  const pending = await rpc("eth_getBlockByNumber", "pending", false);
  const deployments = {};
  for (const [key, name] of [["token", "TestToken"], ["scenarios", "TransactionScenarios"]]) {
    const { address, hash } = dataset.deployments[key];
    const receipt = await rpc("eth_getTransactionReceipt", hash);
    deployments[name] = { address, transactionHash: hash, blockNumber: Number(receipt.blockNumber),
      blockHash: receipt.blockHash, receiptStatus: Number(receipt.status) };
  }
  await save("deployments.json", { runId: dataset.runId, chainId: node.chainId,
    datasetSha256: sha256, deployments });
  await save("independent-verification-8546.json", verification);
  await save("generated.json", { runId: dataset.runId, sha256, node,
    height: Number(latest.number), latestBlockHash: latest.hash,
    pendingTransactionHashes: pending.transactions });

  const deadline = Date.now() + 180000;
  while (!existsSync(promotionFile)) {
    if (existsSync(stopFile) || Date.now() > deadline) throw new Error("Baseline promotion cancelled or timed out");
    await delay(250);
  }
  const server = relay();
  try {
    await new Promise((resolveListen, rejectListen) => {
      server.once("error", rejectListen);
      server.listen({ host: "127.0.0.1", port: 8545, exclusive: true }, resolveListen);
    });
    const read = readOnlyRpc(protectedEndpoint);
    assert.deepEqual(await read("eth_getBlockByNumber", "latest", false), latest);
    await save("active.json", { runId: dataset.runId, sha256, endpoint: protectedEndpoint,
      backend: node, supervisorPid: process.pid, height: Number(latest.number),
      latestBlockHash: latest.hash, pending: pending.transactions.length,
      verifiedAt: new Date().toISOString() });
    process.once("SIGINT", () => { void writeFile(stopFile, "stop\n"); });
    process.once("SIGTERM", () => { void writeFile(stopFile, "stop\n"); });
    while (!existsSync(stopFile)) {
      assert.equal(await read("eth_blockNumber"), latest.number, "Baseline height changed");
      await delay(10000);
    }
  } finally {
    server.close();
    server.closeAllConnections();
  }
});
