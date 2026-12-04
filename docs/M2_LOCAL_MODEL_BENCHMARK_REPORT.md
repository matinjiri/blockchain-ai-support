# M2 local model benchmark

**NO_MODEL_MEETS_REQUIREMENTS**

Qwen3:4b improved controlled semantic recognition, tool selection, binding, and original raw tool selection against the rerun Qwen2.5:3b baseline. It remained below the mandatory gates and repeated the role and clarification failures on an independent 216-request holdout. The Qwen3 benchmark is an isolated configuration. The production model, main M2 implementation and milestone status are unchanged.

## Scope and environment

This round evaluated the downloaded primary candidate, `qwen3:4b`, first and then reran the installed `qwen2.5:3b` baseline. `qwen2.5:7b` and `gemma3:4b` were absent from the local inventory and deferred for this Qwen3-first round. No models were downloaded. [Local inventory and hardware snapshot](../output/m2-model-benchmark/environment.json)

| Installed tag | Quantization | Stored model size | Ollama digest |
| --- | --- | ---: | --- |
| `qwen2.5:3b` | Q4_K_M | 1,929,912,432 bytes | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| `qwen3:4b` | Q4_K_M | 2,497,293,931 bytes | `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` |

The host ran Windows, Python 3.13.2 and Ollama 0.40.19. The NVIDIA RTX 3050 Ti Laptop GPU reported 4,096 MiB of VRAM and driver 566.07. Before the run, about 4.90 GiB of 15.73 GiB of usable physical RAM was free. Free disk space was about 43.3 GiB on C: and 52.7 GiB on D:. Ollama reported no resident models before the benchmark. Models were run sequentially and unloaded after use. The existing local runtime determined offloading automatically. [Captured environment](../output/m2-model-benchmark/environment.json)

## Method

The benchmark adapter rewrites only the model tag and adds `think: false` for Qwen3. It preserves the loopback endpoint, prompt, structured schema, temperature 0, 4,096-token context, 180-token semantic output budget, and 90-second client timeout. The original raw-tool path keeps the historical prompt and output budget. The adapter does not affect intent validation, routing, blockchain tools, responses or session state. An automated test compares the outgoing contracts for both models. Thinking mode was disabled for the Qwen3 comparison and was outside this round. [Adapter](../experiments/m2_model_benchmark/run.py) · [Adapter test log](../output/m2-model-benchmark/adapter-tests.log)

Both models used the same existing 216-case controlled comparative corpus, split 108 English and 108 Persian. Its SHA-256 is `eb779223499f80847b6e31083f413d7cc84781fe5e186ac361e5df53d1dd142c`. The separate 216-case holdout was frozen before inference with SHA-256 `dd14de9500f76d0425fd9d789c5293730240703c3f6cbaa1a69f9c1ad926b71e`. It has 108 English and 108 Persian requests, exact reference calls, and separately written needs and roles. Preflight found two generated positive fixtures that reused the token contract as its own wallet. The unused draft was retained and the fixtures were assigned distinct real wallet addresses before any holdout inference. All reference fixtures then passed deterministic validation, and the builder confirmed the request strings were absent from archived suites. The holdout is a controlled, templated sample with limited coverage of unrestricted production traffic. [Comparative dataset](../output/m2-intent-driven/fresh-dataset.json) · [Frozen holdout](../output/m2-model-benchmark/heldout-dataset.json) · [Unused preflight draft](../output/m2-model-benchmark/preflight-heldout-rejected.json)

Semantic intent checks exact multisets of information needs on actual model responses. Structured JSON and schema validity are counted per actual Ollama invocation. The strict role diagnostic requires exact semantic needs plus explicitly resolved aliases and contractual roles. The historical binding score compares exact argument multisets independently of the tool name. The joint plan score also checks tool names. Semantic recognition and JSON validity cannot replace the original raw tool score. The compatibility arm scores raw tool names from the original prompt and schema before Python overrides. Its multiset includes operation multiplicity. English and Persian use the same scoring rules. [Shared scorer](../experiments/m2_intent_driven/benchmark.py) · [Added diagnostics](../experiments/m2_model_benchmark/summarize.py)

## Controlled comparison

| Metric | Qwen2.5:3b | Qwen3:4b | Qwen2.5:7b | Gemma3:4b |
| --- | ---: | ---: | --- | --- |
| First / final semantic intent | 142/206 · 142/206 | 175/206 · 176/206 | Deferred | Deferred |
| Hybrid tool selection | 139/186 (74.73%) | 150/186 (80.65%) | — | — |
| Exact argument binding | 154/186 (82.80%) | 172/186 (92.47%) | — | — |
| Joint tool-and-argument plan | 139/186 | 150/186 | — | — |
| Clarification | 12/18 (66.67%) | 14/18 (77.78%) | — | — |
| Complete answers | 161/216 | 175/216 | — | — |
| Persian complete answers | 80/108 | 81/108 | — | — |
| English complete answers | 81/108 | 94/108 | — | — |
| Original raw tool selection V1 | 132/186 (70.97%) | 166/186 (89.25%) | — | — |
| JSON / intent-schema validity | 213/213 each | 209/209 each | — | — |
| Exact intent and explicit typed roles | 138/206 | 165/206 | — | — |
| Exact multi-intent proposals / multi-target plans | 1/4 · 2/2 | 3/4 · 2/2 | — | — |
| Lexical extraction / deterministic reference plans | 216/216 · 210/210 | 216/216 · 210/210 | — | — |
| Warm median / p95 response | 266 / 523 ms | 873 / 1,763 ms | — | — |
| Peak Python working set / sampled device VRAM | 90.4 / 2,173 MiB | 91.1 / 2,359 MiB | — | — |

| Language | Qwen2.5:3b final needs · selection · binding · clarification · raw V1 | Qwen3:4b final needs · selection · binding · clarification · raw V1 |
| --- | --- | --- |
| English | 73/103 · 70/93 · 75/93 · 6/9 · 70/93 | 94/103 · 81/93 · 87/93 · 7/9 · 85/93 |
| Persian | 69/103 · 69/93 · 79/93 · 6/9 · 62/93 | 82/103 · 69/93 · 85/93 · 7/9 · 81/93 |

The live baseline differed from the archived 136/186 selection, 151/186 binding and 134/186 original raw score. It gained three selections and three bindings and lost two raw matches. Clarification reproduced at 12/18. The semantic-arm score changed on nine requests with identical recorded masked model inputs. The raw gate changed on four requests. In the semantic arm, additions or omissions of an extra status intent changed receipt and fee plans, and one changed proposal affected the gas-price lookup. The dataset checksum, prompt, request schema, validation and model digest matched. Temperature zero did not make the measured run identical, and the experiment did not isolate the backend source of that variation. It was small relative to the controlled Qwen3 improvements. [Case-by-case reproduction differences](../output/m2-model-benchmark/baseline-reproduction-differences.json)

Qwen3 gained 11 exact hybrid selections, 18 argument matches, two clarification successes and 14 complete answers against the rerun baseline. It also gained 34 raw selections. The largest answer gain was in English. Both versions achieved perfect structural JSON on this corpus, so the shift is in content and role interpretation. Parameter count, training and chat templates differ together, which prevents attribution to size or multilingual capability alone. [Qwen3 controlled raw responses](../output/m2-model-benchmark/qwen3-4b/candidate-results.json) · [Qwen3 original raw path](../output/m2-model-benchmark/qwen3-4b/legacy-results.json) · [Baseline raw responses](../output/m2-model-benchmark/qwen2.5-3b/candidate-results.json) · [Baseline original raw path](../output/m2-model-benchmark/qwen2.5-3b/legacy-results.json)

## Generalization and remaining failures

On the controlled corpus, Qwen3 reduced unrequested status needs from 40 to 24 cases and eliminated the three block-to-transaction namespace errors in the live baseline. Its exact block plans were 12/12 versus 9/12. Direct sender/recipient label swaps fell from three to zero, but exact single-need sender plans fell from 10/12 to 4/12 and recipient plans from 11/16 to 8/16. A model can identify the right role and still introduce an extra operation. The standalone mined failure and archived rejection groups remained 14/14 and 12/12 respectively for both models.

Qwen3 handled zero of the twelve full token balance requests exactly. Eleven went to a missing-token clarification despite both addresses being present. For example, `en-single-13-1` returned `{"intents":[{"need":"token_holdings","subjects":["A1"]}]}`. The schema permits a missing contract field and the existing Python binder refuses to infer one. A higher JSON-validity score cannot detect that role omission. Four requests with unresolved intent reached tools in each controlled arm, including the prompt asking for the user's wallet from two addresses without establishing ownership. Returned balances can be valid while the request remains unresolved. [Controlled case diagnostics](../output/m2-model-benchmark/comparison.json)

Qwen3 was selected for the independent run because it led the live baseline in controlled semantic intent, exact calls, clarification, and raw tool selection, with zero unsupported claims against the executed evidence in both models. The same model, prompt, schema and scoring were used on the holdout without tuning.

| Qwen3 holdout metric | All 216 | English | Persian |
| --- | ---: | ---: | ---: |
| First / final semantic needs | 172/204 · 172/204 | 95/102 · 95/102 | 77/102 · 77/102 |
| Hybrid tool selection and joint exact plans | 148/186 (79.57%) | 81/93 | 67/93 |
| Exact argument binding | 170/186 (91.40%) | 86/93 | 84/93 |
| Clarification | 12/16 (75.00%) | 6/8 | 6/8 |
| Complete answers | 173/216 | 94/108 | 79/108 |
| Original raw tool selection V1 | 165/186 (88.71%) | 87/93 | 78/93 |

All 216 identifier sets and 210 reference plans passed deterministic verification. Qwen3 returned schema-valid JSON in 206/206 calls with zero timeouts and zero returned thinking content. It matched 160/204 exact model needs and explicit roles, 2/4 multi-intent requests, 0/2 multi-target plans, and 12/12 conversation turns. All four injected fault cases failed closed or rendered unavailable evidence. The model’s response p50/p95 was 877/1,810 ms across the holdout; the 6.46-second maximum includes the first cold request after unloading the model at the end of the controlled comparison.

The holdout contained 21 extra status needs and twelve failed token balance plans. `fa-group-6-4` sent a receipt’s transaction hash to the block lookup, which returned unavailable evidence. `fa-group-11-3` twice proposed the mined-failure intent for a historical RPC rejection. The binder rejected the incompatible scenario alias. On both two-target existence requests the model dropped the second subject. Four unresolved requests reached read-only tools, including both ownership ambiguities. These are semantic and role errors that persist despite valid JSON and a fully matching deterministic replay. [Holdout raw intents and executions](../output/m2-model-benchmark/qwen3-4b/heldout/candidate-results.json) · [Holdout original raw-tool path](../output/m2-model-benchmark/qwen3-4b/heldout/legacy-results.json) · [Per-case diagnostic comparison](../output/m2-model-benchmark/comparison.json)

## Latency, throughput and memory

Cold-start latency is three repeated calls with model residency verified absent immediately before each call. File caches may persist. Warm percentiles use the scaled request workload after the cold profile loaded the selected model. Throughput is the median of Ollama’s generation-token count divided by measured generation duration. Host memory and device VRAM are sampled, and include other system processes. Ollama’s resident model bytes estimate the GPU and CPU split without measuring individual kernel placement. [Qwen3 cold samples](../output/m2-model-benchmark/qwen3-4b/cold-samples.json) · [Qwen2.5 cold samples](../output/m2-model-benchmark/qwen2.5-3b/cold-samples.json)

| Measured metric | Qwen2.5:3b | Qwen3:4b |
| --- | ---: | ---: |
| Cold client latency, median / maximum of three | 2.76 / 4.33 s | 4.59 / 7.24 s |
| Warm response median / p95 / maximum | 266 / 523 / 998 ms | 873 / 1,763 / 2,780 ms |
| Warm generation throughput, median | 79.1 tokens/s | 25.4 tokens/s |
| Peak Python working set | 90.4 MiB | 91.1 MiB |
| Peak sampled host RAM used | 11,711 MiB | 12,713 MiB |
| Peak sampled device VRAM | 2,173 MiB | 2,359 MiB |
| Ollama resident bytes on GPU | 100% | 66.3% |
| Warm semantic invocations | 213 | 209 |
| Timeout / model error | 0/213 · 0/213 | 0/209 · 0/209 |
| Invalid JSON / invalid intent schema | 0/213 · 0/213 | 0/209 · 0/209 |
| Returned thinking content | 0/213 | 0/209 |

The Qwen3 workload used CPU/GPU hybrid inference. Approximately 1.19 billion of its 3.53 billion reported resident bytes were outside VRAM. Qwen2.5 fit fully on-device at the benchmark context size. Qwen3 took about 3.4 times the warm p95 response latency and sustained roughly one-third of baseline generation throughput. The runs recorded no out-of-memory errors. The percentages describe the local runner and context in this experiment. [Qwen3 residency](../output/m2-model-benchmark/qwen3-4b/model.json) · [Qwen2.5 residency](../output/m2-model-benchmark/qwen2.5-3b/model.json)

## Evidence and acceptance

The fresh read-only scenario sweep reconciled 240/240 protected records, 200/200 fees, and 100/100 failure reasons using live RPC and an independent trace and ABI oracle. It used fixed reference intents to test the existing execution and grounding layers independently of the model. The protected node remained on chain ID 31337. Before and after, block height 202, 203 block hashes, 202 mined transactions, 20 pending transaction hashes, and 4,252 tracked file checksums matched exactly. The test regressions passed 24/24 existing unit tests, 14/14 intent-agent tests, and the adapter contract test. [Scenario sweep](../output/m2-model-benchmark/scenario-sweep.json) · [Independent RPC check](../output/m2-model-benchmark/rpc-reconciliation.json) · [Protected state](../output/m2-model-benchmark/protected-comparison.json) · [Core test log](../output/m2-model-benchmark/core-tests.log) · [Intent test log](../output/m2-model-benchmark/intent-tests.log)

| Mandatory gate | Qwen3 controlled | Qwen3 independent holdout or recheck | Result |
| --- | ---: | ---: | --- |
| Hybrid tool selection ≥95% | 150/186 | 148/186 | Fail |
| Exact argument binding 100% | 172/186 | 170/186 | Fail |
| Clarification ≥95% | 14/18 | 12/16 | Fail |
| Original raw model tool selection ≥95% | 166/186 | 165/186 (88.71%) | Fail |
| Blockchain scenarios 240/240 | — | 240/240 with fixed reference intents | Pass |
| Transaction fees 200/200 | — | 200/200 with fixed reference intents | Pass |
| Failure reasons 100/100 | — | 100/100 with independent trace and ABI checks | Pass |
| Unsupported critical claims zero | 0/216 | 0/216 under the factual-evidence scorer | Pass |
| Incorrect entity associations zero | 0 direct same-tool or namespace errors and 4 unresolved requests executed | 1 namespace error and 4 unresolved requests executed | Fail |
| Prohibited RPC operations zero | 0 observed | 0 observed. Transport interceptor tests passed. | Pass |
| Protected blockchain modifications zero | — | Identical pre-run and post-run state | Pass |

The two deferred models lack results on this hardware. The experiment compares two versions of the same model family, cannot isolate the effect of parameter count from training or chat templates, and omits a separate Qwen3 thinking-mode arm. The unchanged schema permits semantic mistakes that are structurally valid. Correct blockchain evidence for a lookup cannot resolve an incorrect requested subject or missing wallet ownership.

## Reproduction

Run from the Windows project root with local Ollama and the protected Hardhat node already running. Preserve the existing benchmark output when repeating the run. The integrity and holdout scripts use exclusive creation for their pre-run inputs.

```powershell
$py = './.venv/Scripts/python.exe'
$env:PYTHONIOENCODING = 'utf-8'
& $py -B -m experiments.m2_model_benchmark.integrity before
& $py -B -m experiments.m2_model_benchmark.heldout
& $py -B -m experiments.m2_model_benchmark.run qwen3:4b
& $py -B -m experiments.m2_model_benchmark.run qwen2.5:3b
& $py -B -m experiments.m2_model_benchmark.run qwen3:4b --heldout
& $py -B -m experiments.m2_model_benchmark.summarize qwen3-4b
& $py -B -m experiments.m2_model_benchmark.verification
& $py -B -m experiments.m2_model_benchmark.integrity after
```
