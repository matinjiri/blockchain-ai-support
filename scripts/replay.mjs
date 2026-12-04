import assert from "node:assert/strict";
import { requireDisposable } from "./disposable.mjs";
import { RpcError } from "./rpc.mjs";

export async function replayRejections(rpc, dataset) {
  requireDisposable(rpc);
  let count = 0;
  for (const row of dataset.rows.filter(({ observedOutcome }) => observedOutcome === "REJECTED")) {
    const { method, ...details } = row.rpcError;
    await assert.rejects(rpc("eth_sendTransaction", row.request), (error) => {
      assert.ok(error instanceof RpcError);
      assert.deepEqual(error.details, details);
      return true;
    });
    count++;
  }
  assert.equal(count, 20);
  return count;
}
