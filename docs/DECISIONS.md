# Decisions

- Use Hardhat 3 and its EDR-backed local Ethereum network. Keep failed transactions mineable and return their hashes by setting `throwOnTransactionFailures` to false.
- Use OpenZeppelin ERC-20 with a fixed initial supply. The separate scenario contract exercises calls, nested token failures, revert strings, custom errors, and execution gas exhaustion.
- Pin Hardhat 3.0.15, OpenZeppelin Contracts 5.4.0, ethers 6.15.0, and Solidity 0.8.30. The npm lockfile pins transitive dependencies. ethers handles ABI encoding and error decoding in the M1 harness. Web3.py stays in the approved Python agent architecture.
- Run one ordered scenario plan on a clean chain. Use separate accounts for pending and rejected scenarios so rejected attempts can be checked without modifying pending transactions. Keep pending transactions in the mempool for live verification.
- Derive failure reasons from the mined execution trace. Decode ABI revert data where present. Require explicit terminal trace evidence and full gas consumption for the controlled out-of-gas case.
- Save raw RPC transaction and receipt objects alongside normalized fields, with null for unavailable values.

- Keep the existing npm registry and lockfile integrity hashes. EDR package `0.12.0-next.14` is the dependency version. EDR `0.3.8` is reported by the Hardhat RPC client string.
- Restrict the default verifier to allowlisted read-only calls. Verify rejected attempts from recorded evidence. Replay is opt-in and requires a disposable process owned by the harness.
- Represent inconsistent transaction/receipt pairs as `RPC_ERROR` within the existing outcome taxonomy. Preserve available lookup results and attribute a JSON-RPC error to the method that returned it.
- Keep the original schema v1 dataset unchanged. Export schema v2 separately with complete, correlated JSON-RPC request and response evidence for each rejection.

## M2 decisions

- Use qwen2.5:3b for enum-constrained JSON tool selection. The native M0 rerun produced duplicate calls and invented placeholders in some no-call cases. Split tool choice from literal selection. Resolve unique explicit candidates deterministically, and use a second constrained selection only for ambiguous roles.
- Keep all business logic in Python. Verify chain ID with the configured read-only Web3.py provider before any live tool. Limit the plan to three distinct validated tool calls. Reject contradictory evidence as RPC_ERROR.
- Render evidence into localized Python sentences. The model orders those sentences through a JSON schema. Response validation requires an exact permutation. Invalid composition falls back to the deterministic order, so model prose cannot add facts.
- Read historical rejection evidence from checksum-verified M1 datasets. A schema v2 request ID requires its verified run ID. A schema v1 scenario is queryable by its recorded scenario ID and has no request ID.
- Keep sample-based M2 acceptance scripts out of the runtime path. The permanent AI evaluation milestone remains M5.

## M2 remediation decisions

- Couple verified values to an immutable subject and execution record. Render complete factual sections in Python in the user's language. The model does not reorder or write those sections.
- Validate mined, pending, and missing evidence through a shared validator. Keep partial observations diagnostic. Correlate JSON-RPC replies to their own requests.
- Use hybrid routing with explicit capability cues and bounded model proposals. Keep raw-model performance visible as a separate acceptance gate. Preserve frozen benchmarks and use new requests for independent evaluation.
- Scope custom error decoding to matching local runtime bytecode. Use a checksummed manifest for explicitly approved historical rejection evidence.
