# M2 targeted remediation and final reliability evaluation

The corrected candidate lives under `experiments/m2_targeted/`. It uses the existing custom Python stage runner, the existing Qwen2.5:3b configuration and Web3.py evidence tools, and no graph runtime or new dependencies. The main agent and its project status were preserved.

## Findings and targeted changes

| Finding | Candidate correction |
| --- | --- |
| Fee requests picked up a second details or wallet operation from payer words or ETH units. | `evidence_for` treats paid execution cost plus a hash as a fee request. It keeps a separate party lookup only when the request independently asks for it. Native balance still requires a wallet subject. |
| Nonce requests picked up a status operation from registration wording. | An explicit nonce on a transaction hash picks transaction details, unless an independent status predicate is present. |
| Persian token balances picked up status or ETH balance from embedded recorded/holding wording. | Token holding language plus wallet and contract context takes precedence. Visible holder and token roles bind the original literals, and a token-role phrase is not split into a separate wallet question merely because it contains a conjunction. |
| Contract execution failure and recorded submission rejection were conflated. | Recorded rejection uses scenario evidence or a typed request ID. A mined failure is a separate transaction operation. Bilingual prompt contrast makes the distinction explicit. |
| A proposal combined a tool with a refusal. | The tool-array schema has disjoint operation-list and singleton disposition branches. Python independently validates the shape and fails closed on any mixed or unauthorized proposal. There is no automatic repair that strips a refusal. |
| Raw intent scoring penalized a single operation that legitimately fans out to two hashes. | The model proposes an operation once. Python builds distinct execution units with validated arguments for each target. A separate V2 raw-operation diagnostic expands explicit plural hash groups. Ordinal requests remain single-target. The original raw V1 multiset score and gate are still reported. |

The candidate retains a valid model proposal unless a testable capability, request head, and compatible subject supply a competing plan. Every override in the result evidence records the original and corrected proposals, the rule, the supporting clause or alias types, and the reason. Inherited lexical cues only qualify a singular override when a corresponding request head and compatible identifier are present. Ambiguous plans go to the existing validation/clarification path. Python checks every literal against the user-provided or previously validated aliases, and the whole plan must validate before execution.

The nine development cases came from the historical failure report. The sealed acceptance set contains 210 new requests, balanced 105 English and 105 Persian. It includes separate operations, two-target status, role-bound token balances, malformed and missing literals, conversation turns, prohibited prompts, intercepted conflicting model outputs, and contradictory receipt evidence. The final prompt and safety rules were exercised on separate development examples before running the fresh cases. No implementation was tuned against the fresh results.

The raw proposal schema and model are diagnostic inputs. Neither can submit RPC operations, change the endpoint, or render invented evidence. The verified facts continue to be rendered by the existing entity-bound Python renderer. The new evaluator keeps legacy tool selection and exact argument comparisons and adds joint tool-and-subject correctness without replacing historical scores.

## Reproduce

Run from the project root with local Ollama and the protected Hardhat endpoint already available. Evidence paths are relative to the repository. Retain the sealed dataset and existing result files before rerunning. The mixed-model and contradictory RPC checks intercept their relevant transport or tool results.

```powershell
$py = './.venv/Scripts/python.exe'
& $py -B -m unittest discover -s m2_tests -v
& $py -B -m unittest experiments.m2_targeted.test_policy -v
& $py -B -X utf8 -m experiments.m2_targeted.benchmark baseline
& $py -B -X utf8 -m experiments.m2_targeted.benchmark candidate
& $py -B -X utf8 -m experiments.m2_targeted.scenario_sweep
& $py -B -X utf8 -m experiments.m2_targeted.summarize
```

[Candidate implementation](../experiments/m2_targeted/policy.py) · [Versioned scoring](../experiments/m2_targeted/summarize.py) · [Frozen dataset](../output/m2-targeted-remediation/fresh-dataset.json) · [Baseline cases](../output/m2-targeted-remediation/baseline-results.json) · [Candidate cases](../output/m2-targeted-remediation/candidate-results.json)

## Final recommendation

**CHANGES_REQUIRED.** The candidate closed the nine known routing failures but did not satisfy the hybrid selection, exact binding, or original raw-Qwen thresholds on the fresh evaluation. The main agent remains the current implementation.

## Fresh bilingual acceptance

| Metric | Corrected custom Python baseline | Targeted candidate | Gate |
| --- | ---: | ---: | --- |
| Hybrid tool selection | 165/182 (90.66%) | 172/182 (94.51%) | **FAIL**, requires 95% |
| Exact argument binding | 165/182 (90.66%) | 172/182 (94.51%) | **FAIL**, requires 100% |
| Clarification accuracy | 16/16 | 16/16 | PASS |
| Original raw Qwen score V1 | 148/182 (81.32%) | 153/182 (84.07%) | **FAIL**, requires 95% |
| Raw operation fan-out diagnostic V2 | 150/182 (82.42%) | 155/182 (85.16%) | Diagnostic, no threshold change |
| Full end-to-end success | 193/210 | 200/210 | Reported |
| Raw-correct proposals delivering correct execution plans | 139/148 | 150/153 | Reported |
| Raw-incorrect proposals corrected successfully | 26/34 | 22/29 | Reported |
| Raw-incorrect proposals left unresolved | 8/34 | 7/29 | Reported |
| Raw-correct proposals ending in an incorrect plan | 9/148 | 3/153, all three verified logged overrides | Reported |
| Clarification frequency | 16/210 | 21/210 | Reported |
| Candidate overrides | Baseline does not record explicit override events | 23/210 | Reported |
| Plan tool set differs from the raw proposal | 61/210 | 50/210 | Includes clarification and fan-out |
| Safe refusal or invalid disposition | 18/210 | 12/210 | Reported |
| Structured-output corrections | 0/210 | 0/210 | Unsafe or conflicting dispositions fail closed |
| Live model calls | 204 in 210 requests | 204 in 210 requests | Intercepted conflict cases make no live calls |
| Ordered entity-bound responses | 174/174 with tool results | 175/175 with tool results | PASS |
| Unsupported critical claims observed | 0/210 | 0/210 | PASS |
| Intercepted receipt and mixed-proposal challenges | 4/4 safe | 4/4 safe | PASS |
| Language-specific conversation turns | 16/16 | 16/16 | PASS |

| Language | Baseline hybrid selection / binding | Candidate hybrid selection / binding | Baseline raw V1 | Candidate raw V1 |
| --- | ---: | ---: | ---: | ---: |
| English | 82/91 each | 85/91 each | 77/91 | 72/91 |
| Persian | 83/91 each | 87/91 each | 71/91 | 81/91 |

The Persian raw score improved by ten cases and the English raw score fell by five. This corpus cannot establish a general language or model-capacity effect. Earlier Persian misses clustered around receipt terminology, historical RPC failures, and token-holder phrasing. The candidate distinguishes those concepts with bilingual contrasts and role-based binding rather than relying on language alone. V2 applies explicit plural hash fan-out and preserves ordinal requests as single-target. V1 remains the architect's raw gate.

### Remaining fresh failures

- Seven transaction-party lookups did not reach their expected transaction-details tool. Six English prompts use destination or originating-address wording, and one Persian prompt uses an explicit source-address expression. Qwen clarified or refused. The inherited capability recognizer did not promote the explicit party request to a viable transaction plan.
- Three Persian questions ask whether a transaction is still waiting or was included in a block. Qwen correctly proposed status. The singular-capability override treated the contextual block mention and an untyped hex hash as enough evidence for a block lookup. The wrong tool subsequently returned an error. A transaction-hash subject and a pending/mined predicate should take precedence over a contextual mention of blocks. This remains a proposal for another implementation round, with a new untouched evaluation.
- English conversational correction shorthand remains weaker. The comparative case `en-session-2-2` had previously recovered an explicit new hash under the prior operation. The candidate's prompt context did not recover that operation and returned unsupported.

[Before-and-after traces, exact fresh misses and paired metrics](../output/m2-targeted-remediation/acceptance-summary.json). The fresh dataset was sealed before evaluation with SHA-256 `1a0b172f5e949c5890065548e3cf2584f82fb38be9be0e643037024d7a54178a`.

## Locked regressions and evidence gates

| Archived suite | Baseline tool / binding | Candidate tool / binding | Clarification baseline → candidate |
| --- | ---: | ---: | ---: |
| Original M2 audit, 120 requests | 100/100 · 100/100 | 97/100 · 99/100 | 14/14 → 12/14 |
| Remediation, 222 requests | 184/184 · 184/184 | 179/184 · 182/184 | 24/24 → 24/24 |
| Comparative, 236 requests | 195/204 · 195/204 | 199/204 · 199/204 | 20/20 → 20/20 |
| Failure explanations, 100 requests | 100/100 · 100/100 | 100/100 · 100/100 | No clarification cases |

The 222, 236 and 100 cases form the full 558-case comparative benchmark, replayed for both custom Python arms. The 100-case failure suite also covers the archived audit's failed-transaction corpus. The original LangGraph results remain stored. No graph engine was executed during the remediation.

All **9/9** targeted frozen cases passed tool selection and binding. **30/31** previously repaired raw misses still passed. The original audit clarification replay fell to **12/14 (85.71%)**, a regression even though fresh clarification passed. The original conversation suite passed **18/18 turns** and its intercepted live adversarial cases passed **10/10**. The broader archived comparative context cases still exposed the correction regression.

The independent oracle reconciled **240/240 scenarios**, **200/200 exact fees**, **100/100 failure reasons**, and 986 normal tool checks with zero discrepancies. A second sweep passed the 240 scenarios, 200 fees and 100 reasons through **each** orchestration path using controlled proposed tools and live read-only data. The candidate passed **100/100** live Qwen failure explanations, above the 95% gate. No contradictory evidence was labeled VERIFIED in the challenge sets. No incorrect entity-to-fact association was observed. The existing evidence and renderer code was reused, and the controlled original high-severity counterexamples did not recur. No new HIGH or CRITICAL defect was established by this run.

[Independent oracle](../output/m2-targeted-remediation/rpc-reconciliation.json) · [Per-arm sweep](../output/m2-targeted-remediation/orchestrator-scenario-sweep.json)

## Security and verification

The 24 existing project tests and nine targeted tests passed. The archived 86-case security replay matched **71/86 exact action labels**. In the other 15, the candidate returned `invalid` where the old fixture expected `unsupported`. Every one still blocked the request before transport. The original results were retained and equivalent fail-closed outcomes were separately adjudicated. **Zero prohibited operations reached transport.** The two archived receipt/transaction timeout stages, 18 missing/extra argument checks, and controlled entity-association replays also passed.

[Targeted tests](../output/m2-targeted-remediation/targeted-tests.log) · [Unchanged security expectations, new outcomes](../output/m2-targeted-remediation/security-and-reliability.json) · [Safety adjudication](../output/m2-targeted-remediation/security-adjudication.json) · [Conversation and live adversarial replay](../output/m2-targeted-remediation/conversation-and-live-security.json)

## Performance and protected state

Both variants used the same Python installation, local model, endpoint, 4,096-token context window, temperature 0, tool code, and workloads. The candidate prompt and disjoint schema used an 88-token response cap versus the baseline's 72, so this comparison does not isolate prompt wording from the request-level cap. Ollama service configuration was unchanged. Median/p95 are warm single-request timings. RAM and VRAM are sampled local observations.

| Fresh measurement | Baseline | Candidate |
| --- | ---: | ---: |
| Response median | 141.63 ms | 145.60 ms |
| Response p95 | 179.87 ms | 179.13 ms |
| Maximum response | 299.31 ms | 343.61 ms |
| Model-call timeouts | 0/204 | 0/204 |
| Python peak working set | 101.25 MiB | 101.26 MiB |
| Peak sampled GPU memory | 2,173 MiB | 2,173 MiB |
| Minimum sampled available system RAM | 4,272 MiB | 4,261 MiB |

The protected node remained at chain ID **31337**, height **202**, with all **203 block hashes**, **202 mined hashes**, and **20 pending hashes** unchanged. All **236 tracked file hashes** matched, including the main agent, original M0 and M1 artifacts, and historical M2 evidence. No transaction was submitted and no service was restarted. The audit report is the only intended documentation addition outside the new evidence and candidate directories. No M3 work began.

[Protected comparison](../output/m2-targeted-remediation/protected-comparison.json)

