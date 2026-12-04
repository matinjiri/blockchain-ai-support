import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { disposableEndpoint } from "./rpc.mjs";
import { withDisposable } from "./disposable.mjs";
import { generate } from "./generate.mjs";
import { replayRejections } from "./replay.mjs";
import { verify } from "./verify.mjs";

const [endpoint, directory, mode] = process.argv.slice(2);
if (!endpoint || !directory || ![undefined, "--replay"].includes(mode) || process.argv.length > 5) {
  throw new Error("Usage: node scripts/reproduce.mjs ENDPOINT NEW_OUTPUT_DIRECTORY [--replay]");
}
if (endpoint !== disposableEndpoint) throw new Error("Reproduction requires disposable port 8546");
const output = resolve(directory);
await mkdir(output);
const results = [];
const datasets = [];

async function chainState(rpc) {
  const latest = await rpc("eth_blockNumber");
  const mined = [];
  for (let height = 1; height <= Number(latest); height++) {
    const block = await rpc("eth_getBlockByNumber", `0x${height.toString(16)}`, false);
    mined.push(...block.transactions);
  }
  const pending = (await rpc("eth_getBlockByNumber", "pending", false)).transactions;
  return { latest, mined, pending };
}

for (const run of [1, 2]) {
  await withDisposable(endpoint, async (rpc, node) => {
    const destination = resolve(output, `run-${run}.json`);
    const dataset = await generate(rpc, destination);
    const before = await chainState(rpc);
    const verification = await verify(destination, endpoint);
    assert.deepEqual(await chainState(rpc), before);
    const replayed = mode === "--replay" ? await replayRejections(rpc, dataset) : 0;
    assert.deepEqual(await chainState(rpc), before);
    results.push({ run, node, runId: dataset.runId, verification, replayed,
      chainUnchangedByVerificationAndReplay: true,
      sha256: createHash("sha256").update(await readFile(destination)).digest("hex") });
    datasets.push(dataset);
  });
}

function comparable(dataset) {
  const { runId, rows, ...rest } = dataset;
  return {
    ...rest,
    rows: rows.map(({ timestamp, rawTransaction, rawReceipt, rejectionEvidence, ...row }) => ({
      ...row,
      rawTransaction: rawTransaction && { ...rawTransaction, blockHash: null },
      rawReceipt: rawReceipt && {
        ...rawReceipt, blockHash: null,
        logs: rawReceipt.logs.map((log) => ({ ...log, blockHash: null })),
      },
      rejectionEvidence: rejectionEvidence && {
        scenarioId: rejectionEvidence.scenarioId,
        request: rejectionEvidence.request,
        response: rejectionEvidence.response,
      },
    })),
  };
}

assert.deepEqual(comparable(datasets[0]), comparable(datasets[1]));
const report = { results, deterministicRecordsCompared: datasets[0].rows.length,
  excludedFromComparison: ["timestamps", "block hashes", "run IDs"] };
await writeFile(resolve(output, "reproduction.json"), JSON.stringify(report, null, 2) + "\n",
  { flag: "wx" });
console.log(JSON.stringify(report, null, 2));

