# M2 checkpoint

**PAUSED WITH KNOWN LIMITATIONS. Formal M2 approval is pending.**

## Architecture and selected prompt

The experimental agent uses Qwen2.5:3b through local Ollama. The model returns structured semantic intent and aliases. Python extracts and validates identifiers, binds arguments, maps intents to its fixed tool registry, and renders answers from verified evidence. The nine Web3.py tools use the existing read-only transport on loopback Hardhat, chain ID 31337. Session handling, tool implementation, response composition, and the main M2 entry point are unchanged. [Intent architecture](M2_INTENT_DRIVEN_ARCHITECTURE_REPORT.md) · [Main M2 architecture](M2_AGENT_ARCHITECTURE.md)

**V4 is the experimental checkpoint candidate. V3 is the preserved fallback and the latest fully evaluated reference.** V4 is selected only by the limited checkpoint runner. The main agent retains its previous configuration. V4 adds formal and colloquial Persian contrasts, distinguishes the object of a transaction-inclusion question from a block lookup, shows token-first and holder-first role binding, and asks for clarification on identifier-only statements and unresolved ownership. It keeps one intent per requested answer and puts logs in the receipt operation. The saved V4 prompt is 3,428 UTF-8 bytes, versus 4,958 for V3. Byte length measures compactness here. [V4 prompt](../output/m2-checkpoint/v4-prompt.txt) · [V3 fallback](../output/m2-prompt-optimization/v3-prompt.txt)

## Latest full V3 evaluation

| Metric | Measured V3 result |
| --- | --- |
| Independent holdout hybrid tool selection | 169/186 (90.86%) on the 216-request bilingual holdout |
| Independent holdout exact argument binding | 175/186 (94.09%) |
| Independent holdout joint tool-and-argument plans | 166/186 |
| Independent holdout clarification | 12/16 (75.00%) |
| Independent holdout original raw-tool compatibility score | 133/186 (71.51%) |
| Controlled warm response median / p95 | 297 ms / 490 ms |
| Independent holdout response median / p95 | 289 ms / 476 ms |

The V3 holdout cleared the 80% development floor and 90% preferred tool-selection target. Formal selection, exact binding, clarification, raw-tool selection and zero wrong entities remain unmet. [Optimization report](M2_PROMPT_OPTIMIZATION_REPORT.md) · [Full benchmark and diagnostic evidence](../output/m2-prompt-optimization/comparison.json)

## Seven V3 wrong-entity cases

All seven used current-turn aliases. In offline replay the Python binder reproduced the recorded calls, while the correct reference plans bound successfully. The model produced the wrong namespace or reversed the roles before binding. Prompt wording may contribute, but the traces alone cannot isolate a particular example as the cause.

| Historical holdout case | Confirmed root cause | V4 limited rerun |
| --- | --- | --- |
| en-group-6-5 | Model added a block lookup to the requested receipt and logs, reusing the transaction hash as the block hash. | Receipt only, correct. |
| fa-group-4-1 | Model interpreted a Persian nonce question as block details. | Transaction details, correct. |
| fa-group-4-4 | Model interpreted explicitly requested Persian transaction metadata as block metadata. | Transaction details, correct. |
| fa-group-5-1 | Model interpreted “included in a block” as block details; the question asks for transaction outcome. | Transaction status, correct. |
| fa-group-13-1 | Model reversed the named ERC-20 contract and holder. The holder had code because it was the scenario contract, and the wrong ERC-20 call failed. | Role reversal persists. |
| fa-group-13-2 | Model swapped the Persian token-first contract and wallet, producing a wallet address as the contract. | Wrong skill persists as a native ETH balance lookup. |
| fa-group-13-5 | Model reversed the preceding token contract and the explicitly identified owner. | Holder and contract correct. |

The V3 argument-only score missed 11 tool cases. Beyond the seven above, en-group-13-2 added an unrequested native ETH balance, and fa-group-5-2 added an execution fee to a status request. The binder rejected en-group-10-3 after the model repeated an unsupported contract field and rejected fa-group-12-2 when the model used the same alias as both wallet and token. The four generic clarification misses were en-edge-6 and fa-edge-6, where an identifier statement became a status lookup, and en-ambiguous and fa-ambiguous, where an ownership choice triggered a lookup. Exact raw responses and actual evidence remain preserved. [V3 holdout records](../output/m2-prompt-optimization/v3/heldout/candidate-results.json)

## V4 limited verification

The checkpoint ran once using 15 historical failures, 14 historical controls, and four purpose-written smoke tests. The targeted slice is a known-case rerun and does not measure generalization. The comparator is the archived V3 outcome on those same historical cases.

| Slice | Archived V3 complete answers | V4 complete answers | V4 selection / binding | Notes |
| --- | ---: | ---: | --- | --- |
| Targeted historical failures | 0/15 | 11/15 | 9/11 · 8/11 | Five of seven wrong-entity cases fully corrected. Wrong-entity diagnostics fell from seven to one. Clarification improved from 0/4 to 3/4. |
| Historical controls | 14/14 | 12/14 | 8/10 · 8/10 | Two previously correct token requests omitted the contract field. Both isolated fault controls passed. |
| New smoke cases | — | 4/4 | 4/4 · 4/4 | Formal Persian token and nonce requests, colloquial Persian balance, and English transaction inclusion. |

V4 did not execute a read for any of the four targeted clarification cases. One still returned a refusal because the model attached a hash to its clarify disposition. The English ERC-20 regression still added an unrequested ETH balance. Zero unsupported factual claims were observed in the slice. All 16 prompt-adapter and intent tests and 24 existing core tests passed. Read-only verification matched chain ID 31337, height 202, 203 block hashes, 202 mined hashes, 20 pending hashes and the M1 dataset SHA-256 before and after the run. [Limited evaluation and integrity evidence](../output/m2-checkpoint/limited-evaluation.json) · [Prompt and intent tests](../output/m2-checkpoint/python-tests.log) · [Core tests](../output/m2-checkpoint/core-tests.log)

## Outstanding development

- Resolve the Persian token-first role inversion and the remaining confusion between native and token holdings. Recover the two token controls that omitted the contract field.
- Preserve explicit clarification for identifier statements and unknown ownership, and keep extra ETH, fee, or block operations out of otherwise correct responses.
- Under architect approval, run a new frozen bilingual evaluation before selecting a production prompt. Recheck tool selection, binding, clarification, entity association, raw compatibility, and latency against the formal M2 gates.
- Keep M3 paused until the architect authorizes it.

## Reproduction

Run from the project root with the existing local Qwen2.5:3b and protected Hardhat processes available.

~~~powershell
$py = './.venv/Scripts/python.exe'
& $py -B -m unittest experiments.m2_prompt_optimization.test_prompt_adapter experiments.m2_intent_driven.test_agent -v
& $py -B -m experiments.m2_prompt_optimization.checkpoint
~~~
