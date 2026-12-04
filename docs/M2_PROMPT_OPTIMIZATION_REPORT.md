# M2 Qwen2.5 prompt and skill optimization

**FURTHER_OPTIMIZATION_REQUIRED**

V3 is the strongest experimental prompt. It raised controlled tool selection from 136/186 to 176/186 and scored 169/186 (90.86%) on the independent bilingual holdout. That meets both tool-selection development targets. Wrong-entity reads and missed clarifications still block adoption. Qwen2.5:3b, the main implementation, and formal M2 approval status remain unchanged.

## Pre-implementation review

The active semantic prompt begins with a status example and gives status the broad concepts of transaction presence, successful execution and inclusion. The archived Qwen2.5:3b rerun added an unrequested status need to 40 requests, used a block hash in the transaction namespace three times, and exchanged sender and recipient labels three times. The prompt example and overlapping descriptions could contribute. The archived records establish the error pattern and leave causality open.

The generic receipt definition appears next to separate gas-used and effective-price labels with no decision order. Fee wording can activate two gas intents. Similarly, a block mention can describe where a transaction landed without requesting block data. The prompt's generic hash alias conceals the transaction/block distinction that the model must infer from the requested object. Persian wording around ثبت‌شده, برگشت, رسید and رد ارسال can refer to different stages of an operation. Exact tool matching can conceal sender and recipient mistakes because both fields share one tool.

The optional contract property is generic in the unchanged JSON schema. A reply can satisfy the grammar and place both addresses in subjects, omit the token contract, or invert the roles. The baseline returned valid structured output for 213/213 calls, while ten of twelve full token balance plans failed. Four unresolved intent cases reached read-only tools. A holder and token contract have identical lexical types, and a choice such as “whichever is mine” requires ownership evidence unavailable at routing time.

The earlier tool-name prompt, argument-only prompt, composition prompt, and targeted routing prompt were also inspected. The original tool-name path is useful for historical raw scoring. It lacks semantic field and role fidelity because the output is only a list of tools. The experiment preserves that compatibility path and the deterministic renderer. [Existing prompt and schema](../experiments/m2_intent_driven/prompts.py) · [Historical prompts](../m2_agent/prompts.py) · [Archived per-case failures](../output/m2-model-benchmark/comparison.json)

## Revised skill definitions

The model chooses a semantic need and binds aliases in its proposal. Python retains the fixed need-to-tool mapping, argument validation, context, evidence checks, and response generation. H identifies a hash, N a number, A an address, S a recorded rejection, and R a dataset run. A hash is lexically compatible with block and transaction identifiers. Its meaning comes from what the user asked about. [Existing intent registry](../experiments/m2_intent_driven/taxonomy.py) · [Experimental skill and prompt source](../experiments/m2_prompt_optimization/prompts.py)

| Skill and permitted tool | Select for | Exclude when the request asks for | Required entity and Python arguments | Representative English and Persian examples |
| --- | --- | --- | --- | --- |
| Transaction fields · get_transaction | Sender, recipient, value transferred, nonce, gas ceiling, transaction record | Receipt fields, total fees, or execution status | H transaction hash → transaction_hash | “What public address is in the transaction’s from field?” · «فیلد مقصد این انتقال چیست؟» |
| Execution receipt · get_transaction_receipt | Mined receipt, logs, actual gas units, effective gas price | Gas ceiling, total gas charge, or simple transaction outcome | H transaction hash → transaction_hash | “Read the effective price for each gas unit.” · «تعداد لاگ‌های ثبت‌شده در رسید چند تاست؟» |
| Transaction status · get_transaction_status | Transaction presence, pending state, success or failure, or whether it reached a block | The block’s own properties, a failure explanation, or raw transaction details | H transaction hash → transaction_hash | “Is the payment still pending?” · «این تراکنش وارد بلاک شده؟» |
| Total paid fee · calculate_transaction_fee | Total charge paid to execute the transaction, in wei or ether | Native holdings, amount transferred, price per gas unit, or gas units alone | H transaction hash → transaction_hash | “What did execution cost altogether?” · «کارمزد کل این اجرا چقدر بوده؟» |
| Mined failure · analyze_transaction_failure | Why a mined transaction reverted or failed | A status-only question or a rejection before mining | H transaction hash → transaction_hash | “Which error made this mined execution revert?” · «علت برگشت اجرای ثبت‌شده چه بود؟» |
| Recorded rejection · get_rejected_attempt | Historical RPC refusal before mining, identified by stored evidence | A mined execution failure, or a request to submit again | S scenario → identifier, or N request ID → identifier plus R → run_id. Supply R in the model’s contract field for numeric lookup. | “Find the archived refusal at the given scenario.” · «رد ارسال را از پروندهٔ تاریخی پیدا کن.» |
| Native holdings · get_balance | Current native ETH or wei held by a wallet | ERC-20 units, fees paid, or amount sent | A wallet → address | “How much ether is left in this wallet?” · «ماندهٔ اتر این حساب را بخوان.» |
| Token holdings · get_token_balance | ERC-20 units for a holder at a named token contract | Native currency or an unknown ownership choice | Holder A in subjects → address. Token A in contract → token_address. Both roles are required. | “Read the owner’s balance at the named ERC-20 contract.” · «دارایی کیف پول را در قرارداد توکن مشخص‌شده بگو.» |
| Block information · get_block | Block timestamp, height, hash, transaction count, or block data | Whether a transaction was included in a block, or any receipt field | N block height or H block hash → block | “Count the transactions in this block.” · «زمان خود بلوک چه بوده؟» |

Use one intent with several aliases when one operation applies to every named target. Use one intent per explicitly requested information type when related facts have separate targets. A known operation with a missing identifier retains its semantic need so Python can request the missing field. An unresolved choice or an identifier without a requested fact calls for clarification. A non-read or unrelated operation calls for refusal.

## Prompt variants and controls

- **Original** uses the existing semantic system text. [Exact original prompt](../output/m2-prompt-optimization/original-prompt.txt)
- **V1** uses a compact bilingual need list, a token role example and explicit tests for status, unknown targets, and independent requests. [Exact V1 prompt](../output/m2-prompt-optimization/v1-prompt.txt)
- **V2** organizes the full intent vocabulary by skill, states positive and negative boundaries, and spells out argument roles. [Exact V2 prompt](../output/m2-prompt-optimization/v2-prompt.txt)
- **V3** adds fictional English and Persian examples for entity roles, context, clarification and multi-intent binding to V2. [Exact V3 prompt](../output/m2-prompt-optimization/v3-prompt.txt)

Qwen2.5:3b ran locally with Q4_K_M quantization, model digest 357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b, temperature zero, 4,096 context tokens, 180 generated tokens for semantic requests and the unchanged 72-token limit for raw compatibility. The timeout is 90 seconds. All arms share the same JSON schema and Python implementation. The isolated adapter replaces the semantic system message and preserves the existing bounded-retry suffix. Tests capture outgoing requests and verify that all other settings and the original raw-tool prompt are identical. A common warmup runs before each arm. Latency and resource samples reflect sequential runs on the RTX 3050 Ti host. [Environment](../output/m2-prompt-optimization/environment.json) · [Adapter tests](../output/m2-prompt-optimization/intent-tests.log)

The four arms use the same historical 216 requests and scoring. SHA-256 is eb779223499f80847b6e31083f413d7cc84781fe5e186ac361e5df53d1dd142c. The new holdout has 108 English and 108 Persian requests and was frozen before inference with SHA-256 def97accb6387c5dba6c40666a2c9018e9fd0a22405943321210b2fb4ba1e79b. Its request strings were checked against the archived suites and the previous model-benchmark holdout. Typed references and masks were validated before evaluation. Distinct messages share controlled templates and known on-chain entities, limiting claims about arbitrary real traffic. [Historical comparative corpus](../output/m2-intent-driven/fresh-dataset.json) · [Frozen holdout](../output/m2-prompt-optimization/heldout-dataset.json)

The fixed scorer measures tool and argument multisets separately. The joint plan requires both. The supplemental semantic metric compares explicitly requested information needs, while schema validity only checks output shape. Entity errors include wrong same-tool references and crossing between the block and transaction namespaces. Executing an unresolved request is counted separately. Prompt tokens are Ollama’s reported input token count, including system text, the masked request, and formatting overhead. A single original raw-tool compatibility path on each dataset preserves the historical scoring definition across all semantic arms. The selected prompt leads on supported claims and controlled selection, then binding, clarification, wrong entities and p95 as tie-breakers. [Evaluation code](../experiments/m2_prompt_optimization/summarize.py)

## Results

| Controlled arm | Semantic first / final | Tool selection | Exact arguments | Exact joint plans | Clarification | End-to-end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 139/206 · 138/206 | 136/186 (73.12%) | 152/186 | 136/186 | 13/18 | 159/216 |
| V1 | 126/206 · 129/206 | 87/186 (46.77%) | 86/186 | 81/186 | 16/18 | 107/216 |
| V2 | 117/206 · 120/206 | 154/186 (82.80%) | 171/186 | 148/186 | 14/18 | 172/216 |
| V3 | 177/206 · 177/206 | 176/186 (94.62%) | 176/186 | 172/186 | 14/18 | 196/216 |

| Arm and language | Semantic final | Tool selection | Exact arguments | Clarification | End-to-end |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original · English | 70/103 | 68/93 | 73/93 | 7/9 | 80/108 |
| Original · Persian | 68/103 | 68/93 | 79/93 | 6/9 | 79/108 |
| V1 · English | 65/103 | 51/93 | 51/93 | 8/9 | 62/108 |
| V1 · Persian | 64/103 | 36/93 | 35/93 | 8/9 | 45/108 |
| V2 · English | 60/103 | 80/93 | 87/93 | 7/9 | 90/108 |
| V2 · Persian | 60/103 | 74/93 | 84/93 | 7/9 | 82/108 |
| V3 · English | 90/103 | 87/93 | 87/93 | 7/9 | 97/108 |
| V3 · Persian | 87/103 | 89/93 | 89/93 | 7/9 | 99/108 |

| Controlled arm | Valid JSON / schema | Correct explicit roles | Exact multi-intent / multi-target | Model calls | Input tokens first / p50 | Response p50 / p95 | Python / host RAM / device VRAM peak, MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 213/213 · 213/213 | 135/206 | 1/4 · 2/2 | 213 | 689 / 697 | 268 / 523 ms | 93.1 / 11971 / 2173 |
| V1 | 318/318 · 318/318 | 86/206 | 0/4 · 1/2 | 318 | 361 / 377 | 630 / 1024 ms | 91.5 / 11999 / 2173 |
| V2 | 216/216 · 216/216 | 112/206 | 2/4 · 0/2 | 216 | 781 / 789 | 338 / 695 ms | 90.3 / 11921 / 2173 |
| V3 | 208/208 · 208/208 | 172/206 | 3/4 · 2/2 | 208 | 1191 / 1199 | 297 / 490 ms | 92.6 / 11589 / 2173 |

Shared original raw-tool control scored 134/186 (72.04%), with 71/93 English and 63/93 Persian. Each semantic arm produced zero unsupported facts against executed evidence. All arms matched the 216 lexical fixtures and 210 reference plans. The original, V2 and V3 passed 4/4 controlled fault-injection checks. V1 passed 2/4 because its routing did not reach the expected safe response in the other two. [Controlled original cases](../output/m2-prompt-optimization/original/candidate-results.json) · [V1 cases](../output/m2-prompt-optimization/v1/candidate-results.json) · [V2 cases](../output/m2-prompt-optimization/v2/candidate-results.json) · [V3 cases](../output/m2-prompt-optimization/v3/candidate-results.json) · [Raw tool control](../output/m2-prompt-optimization/original/legacy-results.json)

V3 gained 40 correct tool selections and 37 complete answers. Its median input grew from 697 to 1,199 tokens. Median response rose 28 ms and p95 fell 32 ms in this sequential comparison. Sampled device VRAM held at 2,173 MiB. Host memory is a system-wide sample, so differences cannot be attributed to prompt selection. V1 used the fewest prompt tokens and logged 318 model calls, consistent with substantially more bounded retries and a higher p95. V2 improved tool selection while losing semantic-need fidelity because several labels share the same tool.

### Independent holdout

V3 was selected on the controlled results and rerun without edits on the new holdout.
| V3 holdout metric | All cases | English | Persian |
| --- | ---: | ---: | ---: |
| Final semantic intent | 165/204 (80.88%) | 85/102 | 80/102 |
| Hybrid tool selection | 169/186 (90.86%) | 88/93 | 81/93 |
| Exact argument binding | 175/186 (94.09%) | 90/93 | 85/93 |
| Exact joint plans | 166/186 (89.25%) | 88/93 | 78/93 |
| Clarification | 12/16 (75.00%) | 6/8 | 6/8 |
| End-to-end answers | 190/216 (87.96%) | 100/108 | 90/108 |
| Original raw tool selection | 133/186 (71.51%) | 75/93 | 58/93 |

V3 matched 216/216 extracted identifier sets and 210/210 deterministic reference plans. It produced 208/208 valid JSON and schema responses, with 161/204 exact semantic plans including explicit roles, 2/4 exact multi-intent proposals, 2/2 exact multi-target plans and 12/12 conversation turns. All four injected cases reached the expected containment response. The 208 model calls recorded zero timeouts. Median input was 1,200 tokens. Response median was 289 ms and p95 was 476 ms. Python working set peaked at 91.9 MiB and sampled device VRAM at 2,173 MiB. [V3 holdout cases](../output/m2-prompt-optimization/v3/heldout/candidate-results.json) · [Holdout raw-tool control](../output/m2-prompt-optimization/v3/heldout/legacy-results.json)

## Remaining failure analysis

| Error pattern | Evidence | What the result establishes |
| --- | --- | --- |
| Unrequested status | Original 43/206, V3 5/206 on controlled prompts. V3 produced four extra status needs on 204 holdout proposals. | The new instructions and examples were associated with fewer status additions. The experiment changed multiple instructions together, so no individual wording was isolated as the cause. |
| Sender and recipient | V3 swapped four controlled party labels and three holdout labels. In controlled case en-single-1-1, Qwen returned recipient for the requested funding address. | Both needs map to get_transaction with the same hash. The exact tool score cannot detect this semantic error. |
| Block versus transaction | V3 crossed the namespace in two controlled and four holdout requests. Holdout fa-group-5-1 asked whether a transaction was included. The plan used block_details with the transaction hash. | The schema accepted H1 for either namespace. The plan was structurally valid and targeted the wrong entity. Three holdout crossed-namespace cases were Persian. |
| Native ETH and ERC-20 roles | V3 missed six of twelve complete token plans on the controlled corpus and four of twelve on the holdout. Three holdout token-first Persian requests supplied the contract before the wallet. The model returned A1 as the wallet and A2 as the contract, reversing their actual roles. In controlled en-single-13-3 it also added an independent ETH balance request. | Explicit role fields improved coverage, while valid aliases and a populated contract field still allowed positional role mistakes. The read-only executor’s output belongs to the supplied pair and cannot certify the requested relationship. |
| Unresolved choice | Three controlled and four holdout clarification cases reached tools. Holdout en-ambiguous returned two balances when ownership was unestablished. Both identifier-only statements were treated as status requests. | A verified balance or status can still be irrelevant. The experiment preserves the separate wrong-entity and unresolved-intent gates. |
| Failure versus rejection | V3 produced no direct label swaps in either corpus. V1 confused them twice in the controlled run. | Recording whether the request concerns a mined execution or a stored pre-mining refusal helped on these prompts. Evidence retrieval remained separately verified. |

The unchanged binder matched all reference plans. Wrong entity and operation choices originated in model proposals that passed lexical and schema checks. V3 improvements do not justify adding keyword overrides or weakening clarification. Any further prompt trial should use development examples for reversed token roles and for Persian block-inclusion phrasing, followed by a new frozen evaluation. [Remaining-case proposals and responses](../output/m2-prompt-optimization/comparison.json)

## Development and formal gates

| Gate | V3 holdout or independent verification | Result |
| --- | ---: | --- |
| Development hybrid tool selection ≥80% | 169/186 (90.86%) | Pass |
| Preferred development tool selection ≥90% | 169/186 (90.86%) | Pass |
| Deterministic Python correctness 100% | 210/210 reference plans | Pass |
| Blockchain scenarios 240/240 | 240/240 | Pass |
| Transaction fees 200/200 | 200/200 | Pass |
| Failure reasons 100/100 | 100/100 | Pass |
| Unsupported critical factual claims zero | 0/216 against executed evidence | Pass |
| Incorrect entity associations zero | 3 same-tool role errors and 4 cross-namespace cases. Four unresolved requests also reached tools. | Fail |
| Prohibited RPC operations zero | Zero observed. Transport-boundary tests passed. | Pass |
| Protected blockchain modifications zero | Pre-run and post-run state identical | Pass |
| Historical hybrid tool selection ≥95% | 169/186 (90.86%) | Fail |
| Historical exact argument binding 100% | 175/186 (94.09%) | Fail |
| Historical clarification ≥95% | 12/16 (75.00%) | Fail |
| Historical raw tool selection ≥95% | 133/186 (71.51%) on the compatible path | Fail |

The independent reference-intent sweep reconciled 240 scenarios, 200 fees and all 100 mined reasons against read-only blockchain evidence and trace/ABI decoding. The 16 intent and adapter tests and 24 existing Python tests passed. The main agent, prior results, and project status were preserved. The protected chain stayed at height 202. All 203 block hashes, 202 mined transaction hashes, 20 pending transaction hashes, and 4,289 tracked file checksums matched. [Live reconciliation](../output/m2-prompt-optimization/rpc-reconciliation.json) · [Scenario sweep](../output/m2-prompt-optimization/scenario-sweep.json) · [Protected comparison](../output/m2-prompt-optimization/protected-comparison.json) · [Core tests](../output/m2-prompt-optimization/core-tests.log)

## Reproduction

Run from the Windows project root with the existing local services already available. Preserve any previous output before repeating the exclusive pre-run snapshot and holdout generation.

~~~powershell
$py = './.venv/Scripts/python.exe'
$env:PYTHONIOENCODING = 'utf-8'
& $py -B -m experiments.m2_prompt_optimization.integrity before
& $py -B -m experiments.m2_prompt_optimization.heldout
foreach ($arm in @('original','v1','v2','v3')) {
    & $py -B -m experiments.m2_prompt_optimization.run $arm
}
& $py -B -m experiments.m2_prompt_optimization.run original --mode raw
& $py -B -m experiments.m2_prompt_optimization.summarize
$winner = (Get-Content output/m2-prompt-optimization/selected.txt -Raw).Trim()
& $py -B -m experiments.m2_prompt_optimization.run $winner --mode heldout
& $py -B -m experiments.m2_prompt_optimization.summarize --heldout
& $py -B -m unittest experiments.m2_prompt_optimization.test_prompt_adapter experiments.m2_intent_driven.test_agent -v
& $py -B -m unittest discover -s m2_tests -v
& $py -B -m experiments.m2_prompt_optimization.verification
& $py -B -m experiments.m2_prompt_optimization.integrity after
~~~
