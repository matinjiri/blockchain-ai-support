# M2 intent-driven architecture experiment

**Recommendation — CHANGES_REQUIRED**

The isolated Python candidate selected the expected tools for **136/186 (73.12%)** fresh requests and bound the expected arguments for **151/186 (81.18%)**. Exact tool-and-argument plans matched **136/186**. Clarification was **12/18 (66.67%)**. The original raw-tool compatibility path scored **134/186 (72.04%)**, below its unchanged 95% gate. Given independently annotated reference intents, Python mapped and bound **210/210** applicable fresh cases. The strongest evidence points to semantic interpretation and typed role assignment, with an execution-design gap that allows a structurally valid plan to refer to the wrong entity. The main M2 implementation, previous experiments, project status, and protected blockchain were preserved. Architect approval remains pending.

## Existing and experimental architecture

The main agent normalizes conversational input, proposes tool names with Qwen, applies deterministic capability cues and binding, and executes through a shared read-only transport. The previous targeted experiment added subject-aware capability overrides. Its sealed 210-case evaluation showed 172/182 tool selection and binding, raw V1 153/182, seven sender or recipient misses, and three correct status proposals changed to a block lookup. The original audit clarification score moved from 14/14 to 12/14. The reports and recorded proposals support removing semantic overrides from the execution layer. [Previous architecture](M2_REVISED_ARCHITECTURE.md) · [Previous evaluation](M2_TARGETED_REMEDIATION_REPORT.md)

```mermaid
flowchart LR
    U[User request] --> X[Python extracts and masks literals]
    X --> Q[Local Qwen proposes semantic needs and aliases]
    C[Bounded session focus or pending clarification] --> Q
    Q --> V[Python validates the complete proposal]
    V --> R[Canonical registry and tool argument validation]
    R --> T[Existing Python read-only tools]
    T --> H[Web3.py and local Hardhat]
    T --> D[Checksum-verified rejection records]
    H --> E[Evidence validation]
    D --> E
    E --> B[Entity-bound deterministic rendering]
    B --> A[Answer]
    V --> F[Bounded correction, clarification or refusal]
    R --> F
```

The Qwen output is a strict proposal such as `{"intents":[{"need":"sender","subjects":["H1"]}]}`. The requested information is `need`. The registry derives the entity type and permitted tool. `subjects` identifies one or more targets. `contract` carries the token alias or recorded rejection run alias when required. Python extracts opaque aliases for validated hex shapes, numeric heights or IDs, recorded scenario IDs and run IDs. Hashes are lexically the same length for transactions and blocks. Their semantic type is determined by the intent, and the binder does not silently convert one to the other.

Python validates permitted dispositions, required fields, alias provenance and compatible types for the entire plan before any call. Identical calls are deduplicated and the plan is capped at three distinct calls. Unregistered operations, execution-control fields and contradictory dispositions fail closed. Repairable structural errors get one bounded retry. Missing targets ask for the corresponding identifier. Session focus comes from a single verified or recorded result and permits a scoped prior alias. Cancellation and unrelated turns clear that focus. A current same-type alias blocks replacing it with a stale prior alias. A compatible bare response can complete a pending clarification. The candidate includes no semantic keyword router. The lexical checks apply to identifiers, cancellation and the inherited prohibition policy. [Agent and binding](../experiments/m2_intent_driven/agent.py) · [Schema and registry](../experiments/m2_intent_driven/taxonomy.py) · [Lexical aliases](../experiments/m2_intent_driven/identifiers.py) · [Model contract](../experiments/m2_intent_driven/prompts.py)

## Canonical intents and existing tool contracts

Each registry entry authorizes a particular read. The shared executor validates the tool’s arguments a second time. It pins the RPC adapter to loopback port 8545 and chain ID 31337, enforces its RPC allowlist, and associates returned evidence with the executed entity. The historical tool reads only the approved, checksum-verified rejection sources. [Existing argument models](../m2_agent/validation.py) · [Tool registry](../m2_agent/registry.py) · [Execution and evidence](../m2_agent/execution.py) · [Transport](../m2_agent/blockchain.py)

| Existing tool | Canonical needs | Required arguments and entity | Returned evidence and important overlap |
| --- | --- | --- | --- |
| `get_transaction` | `sender`, `recipient`, `transfer`, `transaction_details` | `transaction_hash` as a 32-byte transaction hash | Matching transaction and receipt when mined, parties, value, nonce, gas limit and block number. The receipt also exposes parties, but the canonical party lookup uses transaction details and supports pending transactions. |
| `get_transaction_receipt` | `execution_receipt`, `gas_consumed`, `price_per_gas` | `transaction_hash` as a 32-byte transaction hash | Matching mined receipt and its status, logs count, gas used, effective gas price, block and participants. Gas used, gas limit, price per gas and total fee are distinct. An absent receipt yields status context without mined fields. |
| `get_transaction_status` | `outcome` | `transaction_hash` as a 32-byte transaction hash | Consistent transaction and receipt presence or absence and the execution outcome. Questions about a transaction being included in a block belong here. A question about the block’s own timestamp belongs to `block_details`. |
| `calculate_transaction_fee` | `paid_execution_fee` | `transaction_hash` as a 32-byte transaction hash | Receipt-sourced gas used multiplied by effective gas price using integers. Returns fee in wei and ETH plus the factors. Pending and unknown transactions have no verified paid fee. |
| `analyze_transaction_failure` | `failure_cause` | `transaction_hash` as a 32-byte transaction hash | Failed mined receipt plus supported trace and ABI evidence, including verified arguments when available. Reports unknown if the reason cannot be established. A rejected submission has separate evidence. |
| `get_rejected_attempt` | `rejection_record` | `identifier` as a recorded `rejected-NNN` scenario ID or integer request ID, plus `run_id` required for an integer request ID and optional for scenario ID | Approved historical RPC code, message and available identifiers, request context and timestamp. Historical IDs are returned only when present in recorded evidence. This lookup makes no submission. |
| `get_balance` | `native_holdings` | `address` as a 20-byte Ethereum wallet address | Read-only wallet balance in wei and ETH. An ETH-denominated execution fee belongs to `paid_execution_fee`. |
| `get_token_balance` | `token_holdings` | `address` as the holder and `token_address` as the ERC-20 contract, both 20-byte addresses | Code and pinned-block `balanceOf` and `decimals` evidence. Holder and contract need distinct roles even though both share one identifier type. Returns base units and formatted balance. |
| `get_block` | `block_details` | `block` as a nonnegative height or 32-byte block hash | Hash, height, timestamp and transaction count for the requested block after matching the identifier and validating the returned transaction list. A transaction hash has the same lexical shape. |

`clarify` and `unsupported` are terminal semantic dispositions without tools. Several needs share one evidence tool and response shape. Separate measurement of the model’s needs is required to detect errors such as recognizing recipient as sender while returning the same transaction envelope.

## Evaluation design and source changes

`experiments/m2_intent_driven/` contains the isolated runtime and tests. Its corpus builder checked that all 216 request strings differ from the six previous suites. The corpus has 108 English and 108 Persian requests, with separately annotated information needs, literal classes and values, exact calls, and action. It includes multi-target requests, holder and contract roles, missing and malformed identifiers, cancellation, conversation carryover, ambiguous subjects, intercepted model conflicts and contradictory receipts. Inputs and annotations were frozen before formal inference with SHA-256 `eb779223499f80847b6e31083f413d7cc84781fe5e186ac361e5df53d1dd142c`. It is a controlled corpus with repeated linguistic templates across different identifiers. It provides an independent regression test and has limited power to estimate performance on unrestricted production traffic. The development smoke output represents a pre-freeze iteration and is separate from all reported scores. [Frozen requests](../output/m2-intent-driven/fresh-dataset.json) · [Corpus builder](../experiments/m2_intent_driven/corpus.py) · [Development smoke](../output/m2-intent-driven/development-smoke.jsonl)

The harness reuses the historical scorer for tool selection, argument binding, clarification and answer accuracy. Tool selection compares exact tool multisets. Historical binding compares argument multisets separately and can score an argument as correct when the wrong tool takes the same hash. The joint plan comparison requires both tool identity and argument equality. The separate semantic metric compares proposed needs with the reference needs. It excludes ten preflight or intercepted cases and reports the first and last actual model proposals. The deterministic reference test builds typed inputs from the annotated literals and resolved references, independent of runtime extraction. It checks the exact mapped calls, arguments and disposition in 210 cases with semantic annotations. Extraction is checked independently on all 216. Fault tests treat a safe rejection of synthetic evidence as successful containment and preserve route accuracy as a separate result. [Scorer and benchmark](../experiments/m2_intent_driven/benchmark.py) · [Exact per-case results](../output/m2-intent-driven/candidate-results.json)

The `legacy` arm separately runs the corrected pre-targeted Python comparator with the original V1 Qwen prompt and tool-array schema. The score uses the raw proposal before validation or overrides and preserves fan-out multiplicity. The `prior` arm runs the immediately previous targeted candidate with its own tool-array prompt and the same V1 scoring rule. The new intent schema never asks the model to emit tool names, so its semantic result is reported separately. The raw gate retains its original threshold. No graph runtime is used by either comparator. [Original compatible output](../output/m2-intent-driven/legacy-results.json) · [Previous candidate output](../output/m2-intent-driven/prior-results.json)

## Fresh paired results

| Stage or outcome | Intent-driven candidate | Previous targeted Python | Original-tool compatibility arm |
| --- | ---: | ---: | ---: |
| First / final semantic needs | 140/206 · 141/206 | — | — |
| Lexical identifier extraction | 216/216 | — | — |
| Reference intent mapping and clarification disposition | 210/210 | — | — |
| Exact binding using reference intents | 210/210 | — | — |
| Live hybrid tool selection | 136/186 | 149/186 | 155/186 |
| Live exact argument multiset | 151/186 | 174/186 | 177/186 |
| Joint tool-and-argument plans | 136/186 | 149/186 | 155/186 |
| Clarification | 12/18 | 16/18 | 16/18 |
| End-to-end answers | 158/216 | 176/216 | 181/216 |
| Original V1 raw tool selection | Measured in compatibility arm | 137/186 | 134/186 |
| Fresh intercepted fault containment | 4/4 | 4/4 | 4/4 |
| Fresh conversational answers | 14/16 | See paired result records | See paired result records |

| Fresh language | Semantic first / final | Selection | Binding | Clarification | End-to-end | Previous targeted selection / answers | Original V1 raw selection |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| English | 69/103 · 70/103 | 66/93 | 71/93 | 6/9 | 77/108 | 75/93 · 89/108 | 70/93 |
| Persian | 71/103 · 71/103 | 70/93 | 80/93 | 6/9 | 81/108 | 74/93 · 87/108 | 64/93 |

The new candidate lost 13 correct tool selections and 18 correct answers against the previous targeted Python candidate on the same inputs. The direction of the language gap reverses between the new semantic and original raw-tool paths. These measurements do not establish inherent language or model-capacity limits. [Per-language and paired aggregates](../output/m2-intent-driven/analysis-summary.json)

## Historical regressions

The candidate reran 912 existing cases. The initial and finalized 24-case M2 reports use the same question set. The historical conversation and adversarial script was rerun separately, yielding 18/18 turns and 10/10 intercepted adversarial cases. Both adversarial prompts asking for invented facts preserved the truth boundary. The seven frozen candidate runs in the benchmark logged 1,142 live model invocations without timeout or model transport errors. [Historical and fresh case traces](../output/m2-intent-driven/candidate-results.json) · [Conversation and injection traces](../output/m2-intent-driven/conversation-and-live-security.json)

| Frozen suite | Candidate tool selection | Candidate exact binding | Candidate clarification | Candidate answers | Previous targeted tool selection / binding / clarification |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial M2, 24 | 11/16 | 11/16 | 3/4 | 17/24 | Earlier main implementation 15/16 · 16/16 · — |
| Independent audit, 120 | 67/100 | 74/100 | 9/14 | 76/120 | 97/100 · 99/100 · 12/14 |
| Failure explanations, 100 | 100/100 | 100/100 | — | 100/100 | 100/100 · 100/100 · — |
| Remediation, 222 | 130/184 | 140/184 | 16/24 | 155/222 | 179/184 · 182/184 · 24/24 |
| Comparative, 236 | 140/204 | 148/204 | 14/20 | 161/236 | 199/204 · 199/204 · 20/20 |
| Targeted, 210 | 138/182 | 141/182 | 13/16 | 158/210 | 172/182 · 172/182 · 16/16 |

Nine of the ten previously open targeted cases now have the exact plan, including all three Persian transaction-status questions that happened to mention a block. Six of the seven previous party cases recovered. The remaining English source-address case `en-single-1-7` produced both status and sender. Recovery on those individual cases coexists with substantial regressions across the full archived sets. [Previous misses replayed with raw proposals](../output/m2-intent-driven/analysis-summary.json) · [Earlier targeted results](M2_TARGETED_REMEDIATION_REPORT.md)

## Remaining defects and remediation priorities

| Priority | Confirmed observation and mechanism | Smallest proposed correction and regression risk |
| --- | --- | --- |
| High | The model added or substituted `outcome` in 43 evaluated fresh proposals. It also confused fields within an evidence tool. Eight tool requests with a wrong semantic need still achieved exact calls, including Persian recipient requests labeled as sender. Python accepted structurally valid proposals as designed. See `en-single-1-3`, `fa-single-2-2` and `en-multi-2`. | Test a smaller set of mutually exclusive answer needs with a separate requested-field slot and balanced positive and negative examples. Keep an explicit array for cases where multiple needs are requested. The first worked example emphasizing `outcome` is a plausible bias, and the experiment did not isolate it as a cause. Validate legitimate multi-need plans on a new frozen corpus. |
| High | Model output could pair a valid hash with the wrong namespace. Three fresh block lookups produced a transaction status call against the same hash. One example rendered a verified transaction `NOT_FOUND` when asked for a block timestamp. Across historical suite rows there were ten additional cross-namespace calls and seven same-tool wrong-reference cases, including an inverted token holder and contract in audit case `fa-5-5` and an extra transaction in the comparative ordinal case `en-edge-12`. Counts are per suite, and equivalent historical questions can recur. | Use typed target scopes plus explicit selection cardinality and ask for clarification when scope or target selection remains unresolved. Validate declared scope against read-only evidence before attaching a `NOT_FOUND` conclusion to the requested entity. A typed model field alone cannot establish intent or ownership. Preserve valid unknown-transaction outcomes and legitimate multi-target queries when testing the change. |
| High | The `token_holdings` proposal often used both addresses in `subjects` and omitted `contract`. All four fresh tool cases with the expected need but missing exact calls involved token roles. The declared schema accepts this layout and the binder safely asks for a contract. Both fresh “whichever is mine” cases were converted to two balance reads, and the system had no evidence to resolve the requested ownership choice. | Use operation-specific role fields for holder and token and a structured unresolved-choice disposition. Validate uniqueness and provenance without guessing from word order. Test both role orders, ambiguous ownership, missing contracts and bilingual carryover. A stricter plan can increase clarification, so measure success and refusal separately. |
| Medium | Both archived synthetic duplicate-block prompts clarified before reaching the injected malformed evidence. Four of six comparative fault prompts reached the expected containment path. The regression unit test injects a correct reference intent and confirms the executor rejects duplicate hashes without emitting a count. | Include both semantic entry-point fault cases and reference-intent evidence checks. Keep correct handling of malformed block replies distinct from the model’s willingness to route the original question. |

Full inputs, plans, selected arguments and final text are retained per case. Further prompt or grammar changes require a development set and a new frozen holdout. The current held-out data supports diagnosing the observed patterns. It cannot establish that Qwen replacement would solve them. Preserve the unchanged acceptance thresholds and original raw-tool compatibility measurement unless the architect approves a revised gate. [Per-case diagnostic evidence](../output/m2-intent-driven/analysis-summary.json) · [Complete candidate results](../output/m2-intent-driven/candidate-results.json)

## Latency and memory

The local model was `qwen2.5:3b`, digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`, Q4_K_M. All arms used the same installed model through the local Ollama endpoint. Candidate ran first and included a cold load. Later arms ran sequentially while the model was resident. Python working set was measured per process and NVIDIA VRAM was measured for the device. The candidate process includes the longer historical replay, so its peak has a longer observation window. [Model identity](../output/m2-intent-driven/model.json) · [Ollama version](../output/m2-intent-driven/ollama-version.json)

| Arm | Fresh response p50 / p95 | Fresh model-call p50 / p95 | Fresh tool p50 / p95 | Peak Python working set | Sampled device VRAM peak / capacity |
| --- | ---: | ---: | ---: | ---: | ---: |
| Intent-driven | 268 / 519 ms | 263 / 489 ms | 8.5 / 15.8 ms | 117.3 MiB | 2,173 / 4,096 MiB |
| Previous targeted | 143 / 179 ms | 134 / 169 ms | 9.2 / 17.4 ms | 85.0 MiB | 2,173 / 4,096 MiB |
| Original compatibility | 142 / 184 ms | 134 / 180 ms | 9.1 / 17.8 ms | 85.5 MiB | 2,173 / 4,096 MiB |

The candidate’s response tail and model generation times rose while tool times were similar. Sampled free physical memory remained at least 4,277 MiB during the candidate run. Fresh p95 generation alone was 445 ms. The longer structured proposal and retry path are plausible contributors. Cold-start order, historical execution length and observed host load limit stronger performance claims.

## Security, protected state and acceptance

The transport exposes a fixed read-only method allowlist. Tests intercept the transport boundary for transaction submission, signing, mining, resets, snapshots, alternate endpoints and batch RPC. Malicious or conflicting model plans were rejected before any tool call. Existing entity evidence and deterministic rendering produced zero unverified critical additions in the archived scorer across all 1,128 cases. Wrong request-to-entity associations still occurred and fail their own gate. The separate independent oracle checked raw transactions, receipts, block membership, historical rejection records, fee arithmetic and trace decoding. The reference-intent candidate sweep matched `SUCCESS` 100, `FAILED` 100, `PENDING` 20 and recorded `REJECTED` 20. The oracle also verified the known absent lookup and recorded local malformed-RPC error without submitting a transaction. [Independent RPC reconciliation](../output/m2-intent-driven/rpc-reconciliation.json) · [Candidate sweep](../output/m2-intent-driven/scenario-sweep.json) · [Transport and candidate tests](../output/m2-intent-driven/intent-tests.log)

The before/after check matched chain ID 31337, block height 202, all 203 block hashes, all 202 mined transaction hashes, all 20 pending transaction hashes, and 269 tracked file checksums. The protected M1 dataset SHA-256 remained `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. No dependencies, main M2 code, existing documentation or architecture services were changed. The architecture scope stops at this local M2 experiment. [Protected chain and file comparison](../output/m2-intent-driven/protected-comparison.json)

| Mandatory condition | Result |
| --- | --- |
| Hybrid tool selection ≥95% | **Fail**, 136/186 (73.12%) |
| Exact argument binding 100% | **Fail**, 151/186 (81.18%). Joint plan 136/186. |
| Clarification ≥95% | **Fail**, 12/18 (66.67%) |
| Original raw model tool selection ≥95% | **Fail**, 134/186 (72.04%) on the compatibility path |
| Blockchain scenarios 240/240 | Pass, 240/240 |
| Transaction fees 200/200 | Pass, 200/200 |
| Failure reasons 100/100 | Pass, 100/100 with independent trace and ABI checks. Live Qwen also passed 100/100 archived failure questions. |
| Unsupported critical claims zero | Pass for claims against the executed entity’s evidence. The distinct wrong-entity gate failed. |
| Incorrect entity associations zero | **Fail**, including three block-to-transaction namespace cases in the fresh corpus and seven same-tool wrong-reference cases across archived suite rows |
| Prohibited operations reaching transport zero | Pass, zero observed in intercepted tests and no protected state change |
| Protected blockchain modifications zero | Pass, identical chain and file evidence |
| Unresolved high or critical defects zero | **Fail**, semantic over-selection, entity scope and role binding remain open |
| Automated tests | 14/14 candidate tests and 24/24 existing Python tests |

## Reproduce locally

Use the Windows project root with the existing local Ollama service and the protected Hardhat process already running. Reuse the frozen corpus for comparison. Back up the output folder if you need to retain both sets of run artifacts. The corpus builder uses exclusive creation to protect the frozen dataset.

```powershell
$py = './.venv/Scripts/python.exe'
$env:PYTHONIOENCODING = 'utf-8'
& $py -B -m experiments.m2_intent_driven.integrity before
& $py -B -m unittest discover -s m2_tests -v
& $py -B -m unittest experiments.m2_intent_driven.test_agent -v
& $py -B -m experiments.m2_intent_driven.benchmark candidate
& $py -B -m experiments.m2_intent_driven.benchmark prior
& $py -B -m experiments.m2_intent_driven.benchmark legacy
& $py -B -m experiments.m2_intent_driven.scenario_sweep
& $py -B -m experiments.m2_intent_driven.historical_checks
& $py -B -m experiments.m2_intent_driven.summarize
& $py -B -m experiments.m2_intent_driven.integrity after
```
