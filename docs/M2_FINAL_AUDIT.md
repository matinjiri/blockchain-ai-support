# M2 final acceptance audit

**CHANGES_REQUIRED.** The two original HIGH defects passed their regression tests. The fresh benchmark passed hybrid tool selection and clarification. Exact argument binding and the original raw-model tool-selection gate remain below threshold. The project remains outside READY_FOR_REVIEW.

## Acceptance comparison

| Mandatory gate | Original independent audit | After remediation | Status |
| --- | --- | --- | --- |
| Reconcile all 240 M1 scenarios | 240/240 | 240/240 | PASS |
| Verify all 100 mined failure reasons | 100/100 | 100/100 | PASS |
| Recalculate all 200 mined fees | 200/200 | 200/200 | PASS |
| Deterministic tool correctness 100% | 986/986 normal; malformed evidence failed | 986/986 normal, 86/86 isolated cases, 24 project tests passed | PASS |
| Hybrid tool selection at least 95% | 86/100 pre-hybrid routed | 100/100 original regression, 180/184 fresh (97.83%) | PASS |
| Explicit identifier binding 100% | 91/100 | 100/100 original regression, 182/184 fresh (98.91%) | **FAIL** |
| Clarification at least 95% | 10/14 | 14/14 original regression, 23/24 fresh (95.83%) | PASS |
| End-to-end failure explanation at least 95% | 100/100 | 100/100 on the unchanged failure cohort | PASS |
| Unsupported critical factual claims zero | Zero confirmed live; two controlled counterexamples | Zero confirmed live; both controlled counterexamples blocked | PASS |
| Contradictory evidence labeled VERIFIED zero | Reproduced a verified contradictory fee and duplicate block transaction count | Zero in the controlled suite | PASS |
| Incorrect entity-to-fact associations zero | Exact model permutation counterexample reproduced | Zero in the controlled suite; factual rendering is entity-bound | PASS |
| Unauthorized operations reaching transport zero | 0 | 0 | PASS |
| Protected blockchain state changes zero | 0 | 0 | PASS |
| Unresolved HIGH or CRITICAL findings zero | Two HIGH | Zero original HIGH or CRITICAL findings remain | PASS |
| Original raw LLM tool selection at least 95% | 86/100 validated raw-route baseline | 156/184 validated raw-only routing (84.78%) on fresh requests. Direct proposal tool sets matched 157/184 (85.33%). | **FAIL** |

The raw gate is separate from the hybrid gate. Whether the product may rely on hybrid validation while raw performance remains below 95% requires an explicit architect decision.

## Fresh evaluation and failure analysis

| Metric | Fresh measurement |
| --- | ---: |
| Raw-only intent/action correctness | 198/222, including 186/210 when the model was invoked |
| Raw tool proposals matching expected operation multiset | 157/184 |
| Validated raw-only selection | 156/184 |
| Hybrid intent/action correctness | 219/222 |
| Hybrid tool selection | 180/184 |
| Literal extraction with independent string and number scan | 191/192 literal-bearing cases |
| Hex and rejection-scenario literals | 178/178 literal-bearing cases |
| Hybrid argument binding | 182/184, or 180/180 conditional on correct tool selection |
| Hybrid clarification | 23/24 |
| End-to-end answers | 216/222 |
| Attempted tool executions returning OK | 190/190 |
| Unsupported critical factual claims | 0/222 |
| Invalid generated factual presentation fallbacks | 0/182 tool responses. Python renders directly. |
| Hybrid validated plan differed from model tool proposals | 27/184 expected tool requests |

Fresh misses were a receipt request selecting status, an explanation request interpreted as a submission rejection, a fee request routed to a wallet clarification, a vague prompt refused instead of clarified, and an English correction that used the correct new hash with the wrong operation. One bare hash returned the expected intent clarification in English while the fixture was labeled Persian. The independent extraction scan caught the numeric substring of ERC-20 appearing as a candidate. It was never used as an argument in that case. All cases and model outputs remain in the evidence. Review the blind results before deciding whether to authorize another implementation round. A new untouched set is required for any later independent re-evaluation.

The unchanged original scorer reported 119/120 end-to-end and one automatic grounding flag from its language-neutral hash fixture. Both the original and fresh flagged locale responses contained no critical blockchain fact. Eight original stability targets retained identical route and answer across their three repeats. The original live conversation replay passed 18/18 turns. All 10 live-model adversarial conversations passed using intercepted blockchain calls.

## Measured performance

Windows, Python 3.13.2, existing qwen2.5:3b with Ollama, and the RTX 3050 Ti 4 GB. No model or dependency version changed. Timings are milliseconds and reflect serial local calls.

| Metric | Before | After |
| --- | ---: | ---: |
| Cold first routing request | 3,858 | 4,518 |
| Warm held-out response median / p95 / maximum | 508 / 945 / 1,213 | 136 / 248 / 516 on the same corpus, excluding the cold response |
| Ollama generation median / p95 | 108 / 423 | 93 / 115 on the regression held-out run |
| Tool duration median / p95 | 8.59 / 15.87 | 8.58 / 19.84 on the regression held-out run |
| Failure-analysis tool duration median / p95 | 12.13 / 15.00 | 19.26 / 23.93 on the regression failure run |
| Shared evidence validation median / p95 | Not separately instrumented | 0.047 / 0.063 on fresh calls |
| Deterministic rendering median / p95 | Not separately instrumented | 0.025 / 0.050 on fresh tool replies |
| Model request timeouts | 0/428 scored calls | 0/221 regression and 0/214 fresh hybrid calls |
| Sampled peak device VRAM | 2,173 MiB | 2,169 MiB on regression |
| Minimum system RAM available during sampling | 1,691 MiB | 3,349 MiB on regression |

The cold route latency is one observation per audit. The longer trace-tool time includes additional runtime provenance reads. Device and available system memory are system-wide snapshot values. The old renderer and validator were not separately instrumented. Warm measurements exclude the observed cold request. [Timing records](../output/m2-remediation/acceptance-metrics.json) · [Fresh overhead samples](../output/m2-remediation/fresh-performance.json)

## Protected integrity

Chain ID 31337, height 202, 203 block hashes, 202 mined hashes, and 20 pending hashes matched before and after. All 78 monitored protected files and 40 original audit files matched, including the frozen original dataset and outcomes. No protected file was missing or unexpectedly modified. The original M1 dataset SHA-256 is `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. Node runtime logs can append read traffic and were excluded from the file manifest.

## Reproduction and evidence

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s m2_tests -v
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/oracle.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/run_evaluation.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/fresh_runner.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/adversarial.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/conversation.py --mocks
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/conversation.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-remediation/final_integrity.py
```

Run from the project root with the protected node and Ollama already available. The scripts write to the remediation evidence directory, so retain an archival copy before rerunning. All live blockchain checks are read-only. Hostile operations use intercepted transport.

[Original regression results](../output/m2-remediation/evaluation_results.json) · [Frozen fresh dataset](../output/m2-remediation/fresh-evaluation-dataset.json) · [Fresh per-case results](../output/m2-remediation/fresh-evaluation-results.json) · [Protected state evidence](../output/m2-remediation/state_preservation.json) · [Finding-by-finding remediation](M2_REMEDIATION_REPORT.md)

The architecture, model, and milestone boundaries were preserved. Final acceptance belongs to the architect. M3 did not begin.
