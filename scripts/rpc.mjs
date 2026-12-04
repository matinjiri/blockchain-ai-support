export const protectedEndpoint = "http://127.0.0.1:8545";
export const disposableEndpoint = "http://127.0.0.1:8546";

const readMethods = new Set([
  "eth_chainId", "web3_clientVersion", "eth_accounts", "eth_blockNumber",
  "eth_getBlockByNumber", "eth_getTransactionByHash", "eth_getTransactionReceipt",
  "eth_getTransactionCount", "eth_getCode", "eth_getBalance", "eth_call",
  "debug_traceTransaction",
]);

export class RpcError extends Error {
  constructor(details, exchange) {
    super(details.message);
    this.details = details;
    this.exchange = exchange;
  }
}

export class RpcTransportError extends Error {
  constructor(cause) {
    super(cause.message, { cause });
  }
}

function transport(endpoint, fetchRpc) {
  let id = 0;
  return async (method, ...params) => {
    const request = { jsonrpc: "2.0", id: ++id, method, params };
    try {
      const response = await fetchRpc(endpoint, {
        method: "POST", redirect: "error",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(request),
        signal: AbortSignal.timeout(15000),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status} for ${method}`);
      const reply = await response.json();
      if (reply.id !== request.id || reply.jsonrpc !== "2.0") {
        throw new Error(`Invalid RPC response for ${method}`);
      }
      if (reply.error) {
        throw new RpcError(reply.error, {
          request, response: reply, timestamp: new Date().toISOString(),
        });
      }
      if (!Object.hasOwn(reply, "result")) throw new Error(`Missing result for ${method}`);
      return reply.result;
    } catch (error) {
      if (error instanceof RpcError) throw error;
      throw new RpcTransportError(error);
    }
  };
}

export function readOnlyRpc(endpoint = protectedEndpoint, fetchRpc = fetch) {
  if (![protectedEndpoint, disposableEndpoint].includes(endpoint)) {
    throw new Error("Expected an approved loopback RPC endpoint");
  }
  const send = transport(endpoint, fetchRpc);
  return (method, ...params) => {
    if (!readMethods.has(method)) throw new Error(`Read-only RPC disallows ${method}`);
    return send(method, ...params);
  };
}



export function disposableTransport(endpoint) {
  if (endpoint !== disposableEndpoint) throw new Error("Writes require disposable port 8546");
  return transport(endpoint, fetch);
}

export async function checkChain(query) {
  const [chainId, client] = await Promise.all([
    query("eth_chainId"), query("web3_clientVersion"),
  ]);
  if (chainId !== "0x7a69" || !/hardhat/i.test(client)) {
    throw new Error(`Expected local Hardhat chain 31337, got ${client} (${chainId})`);
  }
  return { chainId: Number(chainId), client };
}

