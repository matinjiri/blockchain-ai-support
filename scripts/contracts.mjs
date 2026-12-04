import { readFile } from "node:fs/promises";
import { Interface } from "ethers";


export async function artifact(name) {
  const file = new URL(`../artifacts/contracts/${name}.sol/${name}.json`, import.meta.url);
  return JSON.parse(await readFile(file, "utf8"));
}

export async function contracts() {
  const [token, scenarios] = await Promise.all([
    artifact("TestToken"), artifact("TransactionScenarios"),
  ]);
  return {
    token: { ...token, abiInterface: new Interface(token.abi) },
    scenarios: { ...scenarios, abiInterface: new Interface(scenarios.abi) },
  };
}

export async function deploy(sender, definitions, rpc) {
  const deployments = {};
  for (const [key, definition] of Object.entries(definitions)) {
    const args = key === "token" ? [] : [deployments.token.address];
    const data = definition.bytecode + definition.abiInterface.encodeDeploy(args).slice(2);
    const hash = await rpc("eth_sendTransaction", { from: sender, data, gas: "0x300000" });
    const receipt = await rpc("eth_getTransactionReceipt", hash);
    if (receipt?.status !== "0x1" || !receipt.contractAddress) {
      throw new Error(`Deployment failed for ${key} (${hash})`);
    }
    deployments[key] = { address: receipt.contractAddress, hash };
  }
  return deployments;
}

export function call(definitions, deployments, key, method, ...args) {
  return {
    to: deployments[key].address,
    data: definitions[key].abiInterface.encodeFunctionData(method, args),
  };
}

