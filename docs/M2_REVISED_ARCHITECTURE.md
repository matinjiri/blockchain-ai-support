# M2 revised architecture

## Execution and trust boundaries

User input → Python literal extraction and conversation checks → local Qwen semantic proposal → hybrid capability matching and complete plan validation → read-only Python tools → Web3.py → Hardhat → shared evidence validation → entity-bound result → Python factual renderer.

The model keeps its natural-language role. It proposes registered operations and can select among typed aliases when roles are unresolved. Python preserves the literal values, evaluates explicit action cues against the tool capabilities, validates the entire plan, and asks for clarification before any execution if binding is ambiguous. Explicit operation cues use bilingual vocabulary and clause, role, and ordinal structure. Requests with independent clauses or an explicit shared operation can carry up to three distinct calls. Plausible model proposals still require compatible argument types and trusted provenance. Neither the model nor the router controls the RPC host or method names.

`Blockchain` pins the loopback endpoint and validates the chain ID. The Web3.py adapter correlates each response to the encoded request ID and blocks redirects, proxy discovery, batch RPC, and non-allowlisted methods. `classification.verify_pair` validates transaction/receipt identity, shape, chain, block position, gas, and fee semantics for legacy, access-list, and dynamic-fee transactions. Unsupported transaction types return an error. Tool failures retain validated partial transaction identifiers as diagnostic observations. These diagnostics do not become verified facts.

## Entity-bound rendering

Every successful or unsuccessful execution carries an immutable evidence snapshot with entity type, canonical identifiers, chain ID, execution ID, source, verification status, and result values. Token balance identity includes both wallet and token contract. The CLI renders successive entity sections in English or Persian. Each section carries its subject, facts, and verification status together. Model-generated presentation is outside the authoritative response path. Changing a result's mutable compatibility fields after binding cannot alter the snapshot. Failure traces are summarized, and diagnostic text is never interpreted as a model instruction.

Custom ABI decoding requires a match to local compiled runtime bytecode. Compiler-declared immutable slots are masked for that comparison. Nested token errors additionally require matching the token bytecode at the scenario contract's immutable token address. The approved historical rejection sources are enumerated by dataset path, checksum, and run ID in a local manifest. Unavailable or unrecognized ABI evidence yields UNKNOWN with a diagnostic when artifacts are missing.

## Conversation transitions

| Event | State transition |
| --- | --- |
| Valid request with missing fields | Save only the specific pending request and missing argument class. Clear previous entity references. |
| Immediate compatible bare identifier | Complete the stored clarification using the user-supplied literal. |
| Refused, cancelled, invalid, or unrelated request | Clear pending clarification and previous entity references. |
| Explicit correction or new identifier | Use current identifiers and do not append older identifiers. |
| Successful single-subject call | Replace previous reference with its validated arguments. |
| Multiple successful calls or no successful call | Clear the implicit reference. A new ambiguous reference requires clarification. |

English and Persian are selected from the current message, with a compatible pending clarification inheriting its original context language. An isolated bare identifier without language cues falls back to English.

## Module responsibilities

| Module | Responsibility |
| --- | --- |
| `context.py`, `hybrid.py`, `routing.py` | Literal extraction, context transitions, constrained semantic proposals, capability checks and binding. The original router is retained for audit comparison. |
| `blockchain.py`, `classification.py`, `execution.py` | Transport enforcement, response correlation, evidence invariants, exact calculations and controlled error handling. |
| `catalog.py`, `failure.py`, `history.py`, `rejection_sources.json` | ABI provenance, trace interpretation and explicit historical evidence sources. |
| `entities.py`, `schemas.py`, `response.py` | Immutable entity evidence and deterministic localized rendering. |

The approved M2 scope and original Ollama model are preserved. See the [remediation report](M2_REMEDIATION_REPORT.md) and [final acceptance audit](M2_FINAL_AUDIT.md).
