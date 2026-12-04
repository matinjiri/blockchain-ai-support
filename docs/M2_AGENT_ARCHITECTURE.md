# M2 initial agent architecture

The [revised architecture](M2_REVISED_ARCHITECTURE.md) describes the remediated runtime. This document records the initial implementation.

## Modules

| Module | Responsibility |
| --- | --- |
| `__main__.py`, `agent.py` | One-shot and interactive CLI, bounded orchestration, preflight guards, structured result dispatch |
| `ollama_client.py`, `prompts.py` | Local qwen2.5:3b client, constrained routing, extraction, and response composition prompts |
| `context.py`, `routing.py` | Conversation references, literal aliasing, routing and alias binding |
| `registry.py`, `validation.py` | Explicit tool definitions and strict parameter schemas |
| `blockchain.py`, `errors.py` | Endpoint-locked Web3.py read adapter, method allowlist, and typed boundary errors |
| `classification.py`, `failure.py` | Transaction/receipt consistency, exact unit conversion, ABI and trace interpretation |
| `execution.py`, `history.py` | Tool implementation and checksum-verified historical rejection lookup |
| `schemas.py`, `response.py` | Validated evidence envelopes and English/Persian response rendering |

## Execution flow

1. Python checks input size and known prohibited-operation patterns. It aliases explicit literals so model output cannot supply arbitrary addresses, hashes, or endpoints.
2. Ollama returns a bounded list of registered operations, a clarification, or an unsupported intent. Python resolves unambiguous arguments. For multiple possible bindings, Ollama can select only among the existing aliases. Conversation context comes from the last validated call and explicit references or an unfinished clarification.
3. Python revalidates the entire plan. Each live call checks chain ID 31337. Only the fixed loopback endpoint is accepted. Redirects, proxy lookup, batch RPC, and write methods are disabled.
4. Python computes exact facts from the evidence. Inconsistent transaction and receipt pairs produce RPC_ERROR. Receipt status alone cannot prove the failure cause. The failure tool returns UNKNOWN when its trace and ABI cannot substantiate the reason.
5. Python builds localized sentences. Ollama selects their order using an ID array. The validator requires all IDs exactly once. Invalid output falls back to the deterministic sentence order. Tools and results are available to the CLI with `--json`. No raw trace is shown or sent to the model.

## Tool schemas

| Tool | Required arguments | Optional arguments |
| --- | --- | --- |
| `get_transaction` | `transaction_hash` | |
| `get_transaction_receipt` | `transaction_hash` | |
| `get_transaction_status` | `transaction_hash` | |
| `get_balance` | `address` | |
| `get_token_balance` | `address`, `token_address` | |
| `get_block` | `block` as integer height or 32-byte hash | |
| `calculate_transaction_fee` | `transaction_hash` | |
| `analyze_transaction_failure` | `transaction_hash` | |
| `get_rejected_attempt` | `identifier` as rejected scenario ID or integer request ID | `run_id`, required for integer request IDs |

The result includes execution status, chain, transaction identity and status where available, verified facts, failure evidence, source, verification status, error code/details, timestamp, and duration. Null represents unavailable fields. Wei and base-unit values are serialized as decimal strings. Historical results use RECORDED status and carry no fabricated transaction hash. Live data does not rely on M1 labels.

The original architecture diagram is outside the workspace. This module layout follows the approved written architecture. The runtime consists of the CLI, Python agent, local Ollama, and read-only Web3.py.
