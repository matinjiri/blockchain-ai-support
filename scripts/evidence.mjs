import { RpcError, RpcTransportError } from "./rpc.mjs";

const decimal = (hex) => hex == null ? null : BigInt(hex).toString();

const hashPattern = /^0x[0-9a-f]{64}$/i;
const addressPattern = /^0x[0-9a-f]{40}$/i;
const quantity = /^0x(?:0|[1-9a-f][0-9a-f]*)$/i;

export function classify(transaction, receipt) {
  if (transaction === null && receipt === null) return "NOT_FOUND";
  if (!hashPattern.test(transaction?.hash) || !addressPattern.test(transaction.from) ||
      (transaction.to !== null && !addressPattern.test(transaction.to)) ||
      ![transaction.nonce, transaction.gas, transaction.value].every((field) => quantity.test(field)) ||
      !/^0x(?:[0-9a-f]{2})*$/i.test(transaction.input)) return "RPC_ERROR";
  if (transaction.blockNumber === null && transaction.blockHash === null && receipt === null) {
    return "PENDING";
  }
  if (!quantity.test(transaction.blockNumber) || !hashPattern.test(transaction.blockHash) ||
      receipt?.transactionHash !== transaction.hash || receipt.blockHash !== transaction.blockHash ||
      receipt.blockNumber !== transaction.blockNumber) return "RPC_ERROR";
  if (receipt.status === "0x1") return "SUCCESS";
  if (receipt.status === "0x0") return "FAILED";
  return "RPC_ERROR";
}
export async function investigate(hash, receipt, transaction, interfaces, query) {
  const trace = await query("debug_traceTransaction", hash, {
    disableStorage: true, disableMemory: true, disableStack: true,
  });
  const lastStep = trace.structLogs.at(-1) ?? null;
  const data = trace.returnValue ? `0x${trace.returnValue.replace(/^0x/, "")}` : "0x";
  const evidence = { failed: trace.failed, returnData: data, lastStep };
  if (!trace.failed) return { reason: null, evidence };

  for (const abi of data.length >= 10 ? interfaces : []) {
    const decoded = abi.parseError(data);
    if (decoded) {
      return {
        reason: {
          name: decoded.name,
          signature: decoded.signature,
          arguments: Array.from(decoded.args, String),
          source: "debug_traceTransaction",
        },
        evidence,
      };
    }
  }
  // EDR may report gasCost as zero for an opcode that could not execute.
  // JUMPI has a fixed 10-gas charge on the configured EVM.
  const terminalCost = lastStep?.op === "JUMPI" ? 10 : lastStep?.gasCost;
  if (data === "0x" && lastStep && lastStep.op !== "REVERT" &&
      BigInt(receipt.gasUsed) === BigInt(transaction.gas) &&
      (lastStep.gas < terminalCost || /out of gas/i.test(lastStep.error ?? ""))) {
    return { reason: { name: "OUT_OF_GAS", source: "debug_traceTransaction" }, evidence };
  }
  return { reason: null, evidence };
}

export async function observation({
  id, scenario, expected, request, hash = null, contractAddress = null,
  rejection = null, interfaces = [], query,
}) {
  const lookup = hash ? await probeLookup(hash, query) : null;
  const transaction = lookup?.rawTransaction ?? null;
  const receipt = lookup?.rawReceipt ?? null;
  const observed = rejection ? "REJECTED" : lookup?.outcome ?? "NOT_FOUND";
  const failure = observed === "FAILED"
    ? await investigate(hash, receipt, transaction, interfaces, query)
    : null;
  const block = receipt ? await query("eth_getBlockByNumber", receipt.blockNumber, false) : null;

  return {
    scenarioId: id, scenario, expectedOutcome: expected, observedOutcome: observed,
    transactionHash: hash, sender: transaction?.from ?? request.from,
    recipient: transaction?.to ?? request.to ?? null, contractAddress,
    transactionValueWei: decimal(transaction?.value ?? request.value),
    gasLimit: decimal(transaction?.gas ?? request.gas),
    gasUsed: decimal(receipt?.gasUsed), effectiveGasPriceWei: decimal(receipt?.effectiveGasPrice),
    transactionFeeWei: receipt?.effectiveGasPrice
      ? (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice)).toString() : null,
    blockNumber: receipt ? Number(receipt.blockNumber) : null,
    nonce: transaction ? Number(transaction.nonce) : request.nonce == null ? null : Number(request.nonce),
    receiptStatus: receipt ? Number(receipt.status) : null,
    verifiedFailureReason: failure?.reason ?? null,
    traceEvidence: failure?.evidence ?? null,
    rpcError: rejection ?? lookup?.rpcError ?? null,
    timestamp: block ? new Date(Number(block.timestamp) * 1000).toISOString()
      : new Date().toISOString(),
    timestampSource: block ? "block" : "observed_at",
    request,
    rawTransaction: transaction,
    rawReceipt: receipt,
  };
}



export async function probeLookup(hash, query) {
  let method = "eth_getTransactionByHash";
  let rawTransaction = null;
  try {
    rawTransaction = await query(method, hash);
    method = "eth_getTransactionReceipt";
    const rawReceipt = await query(method, hash);
    const outcome = rawTransaction && rawTransaction.hash !== hash
      ? "RPC_ERROR" : classify(rawTransaction, rawReceipt);
    return { hash, outcome, rawTransaction, rawReceipt, rpcError: null };
  } catch (error) {
    if (!(error instanceof RpcError || error instanceof RpcTransportError)) throw error;
    const details = error instanceof RpcError
      ? error.details : { code: null, message: error.message };
    return { hash, outcome: "RPC_ERROR", rawTransaction, rawReceipt: null,
      rpcError: { ...details, method } };
  }
}



