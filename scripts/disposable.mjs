import { spawn } from "node:child_process";
import { createServer } from "node:net";
import { fileURLToPath } from "node:url";
import { checkChain, disposableEndpoint, disposableTransport } from "./rpc.mjs";

const ownedClients = new WeakSet();

export function requireDisposable(query) {
  if (!ownedClients.has(query)) throw new Error("Operation requires a Hardhat process owned by this run");
}

export async function withDisposable(endpoint, run) {
  if (endpoint !== disposableEndpoint) throw new Error("Disposable Hardhat must use port 8546");
  const url = new URL(endpoint);
  const port = Number(url.port);
  const reservation = createServer();
  await new Promise((resolve, reject) => {
    reservation.once("error", reject);
    reservation.listen({ host: url.hostname, port, exclusive: true }, resolve);
  });
  await new Promise((resolve, reject) => reservation.close((error) => error ? reject(error) : resolve()));

  const root = new URL("../", import.meta.url);
  const cli = fileURLToPath(new URL("node_modules/hardhat/dist/src/cli.js", root));
  const child = spawn(process.execPath,
    [cli, "--network", "node", "node", "--hostname", url.hostname, "--port", url.port],
    { cwd: root, windowsHide: true, env: { ...process.env, HARDHAT_DISABLE_TELEMETRY: "true" } });
  const closed = new Promise((resolve) => child.once("close", resolve));
  let startup = "";
  let startupError = "";
  const onStderr = (chunk) => { startupError = (startupError + chunk).slice(-2500); };
  child.stderr.on("data", onStderr);
  try {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => finish(new Error("Disposable Hardhat startup timed out")), 15000);
      const onError = (error) => finish(error);
      const onExit = (code) => finish(new Error(`Disposable Hardhat exited during startup (${code}): ${startupError.trim()}`));
      const onOutput = (chunk) => {
        startup = (startup + chunk).slice(-4096);
        if (startup.includes(`server at ${endpoint}/`)) finish();
      };
      function finish(error) {
        clearTimeout(timer);
        child.off("error", onError);
        child.off("exit", onExit);
        child.stdout.off("data", onOutput);
        if (error) reject(error);
        else resolve();
      }
      child.once("error", onError);
      child.once("exit", onExit);
      child.stdout.on("data", onOutput);
    });
    child.stderr.off("data", onStderr);
    child.stderr.resume();
    child.stdout.resume();
    const send = disposableTransport(endpoint);
    const query = (...args) => {
      if (child.exitCode !== null || child.signalCode !== null) throw new Error("Disposable Hardhat has stopped");
      return send(...args);
    };
    const network = await checkChain(query);
    ownedClients.add(query);
    try {
      return await run(query, { endpoint, pid: child.pid, ...network });
    } finally {
      ownedClients.delete(query);
    }
  } finally {
    if (child.exitCode === null && child.signalCode === null) child.kill();
    await closed;
  }
}

