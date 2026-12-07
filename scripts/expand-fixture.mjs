import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { promisify } from "node:util";
import { withDisposable } from "./disposable.mjs";
import { generate } from "./generate.mjs";
import { EXPANDED_PROFILE } from "./plan.mjs";
import { checkChain, disposableEndpoint, readOnlyRpc } from "./rpc.mjs";
import { verify } from "./verify.mjs";

async function protectedState() {
  const rpc = readOnlyRpc();
  const network = await checkChain(rpc);
  const latest = await rpc("eth_getBlockByNumber", "latest", false);
  const pending = await rpc("eth_getBlockByNumber", "pending", false);
  const mined = [];
  for (let height = 1; height <= Number(latest.number); height++) {
    const block = await rpc("eth_getBlockByNumber", `0x${height.toString(16)}`, false);
    mined.push(...block.transactions);
  }
  const data = await readFile(new URL("../output/m1-dataset.json", import.meta.url));
  return { network, block: latest.number, blockHash: latest.hash, mined, pending: pending.transactions,
    sha256: createHash("sha256").update(data).digest("hex") };
}

async function generateVerified(output) {
  const destination = resolve(output, "dataset.json");
  return await withDisposable(disposableEndpoint, async (rpc, node) => {
    const dataset = await generate(rpc, destination, EXPANDED_PROFILE);
    const verification = await verify(destination, disposableEndpoint, EXPANDED_PROFILE);
    return { runId: dataset.runId, profile: dataset.profile, endpoint: node.endpoint, verification };
  });
}

async function generateInContainer(output, image) {
  assert.match(image, /^sha256:[0-9a-f]{64}$/, "Use an image already installed locally");
  const root = fileURLToPath(new URL("../", import.meta.url));
  const args = ["run", "--rm", "--pull", "never", "--network", "none", "--entrypoint", "node", "-w", "/fixture"];
  for (const path of ["package.json", "scripts", "node_modules", "artifacts"]) {
    args.push("--mount", `type=bind,source=${resolve(root, path)},target=/fixture/${path},readonly`);
  }
  // The config is valid JavaScript. Use it directly to avoid the host's Windows-only TS transformer.
  args.push("--mount", `type=bind,source=${resolve(root, "hardhat.config.ts")},target=/fixture/hardhat.config.js,readonly`);
  args.push("--mount", `type=bind,source=${output},target=/archive`, image,
    "scripts/expand-fixture.mjs", "/archive", "--isolated-worker");
  const { stdout } = await promisify(execFile)("docker", args);
  return JSON.parse(stdout);
}

async function main([directory, mode, image, ...rest]) {
  if (!directory || rest.length || ![undefined, "--container", "--isolated-worker"].includes(mode)
      || (mode === "--container") !== Boolean(image)) {
    throw new Error("Usage: node scripts/expand-fixture.mjs NEW_OUTPUT_DIRECTORY [--container LOCAL_IMAGE_ID]");
  }
  const output = resolve(directory);
  if (mode === "--isolated-worker") {
    console.log(JSON.stringify(await generateVerified(output)));
    return;
  }
  const before = await protectedState();
  await mkdir(output);
  const report = image ? await generateInContainer(output, image) : await generateVerified(output);
  const raw = await readFile(resolve(output, "dataset.json"));
  const dataset = JSON.parse(raw);
  assert.equal(dataset.runId, report.runId);
  const originalHashes = new Set([...before.mined, ...before.pending]);
  const additionalHashes = [...dataset.rows.map(row => row.transactionHash),
    ...Object.values(dataset.deployments).map(deployment => deployment.hash)];
  assert.equal(new Set(additionalHashes).size, 1002);
  assert.ok(additionalHashes.every(hash => hash && !originalHashes.has(hash)));
  assert.deepEqual(await protectedState(), before);
  const published = { ...report, isolatedContainer: Boolean(image), sha256: createHash("sha256").update(raw).digest("hex"),
    protectedUnchanged: true, distinctFromProtected: true };
  await writeFile(resolve(output, "verification.json"), JSON.stringify(published, null, 2) + "\n", { flag: "wx" });
  console.log(JSON.stringify(published, null, 2));
}

await main(process.argv.slice(2));
