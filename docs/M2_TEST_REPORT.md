# M2 test report

**READY_FOR_REVIEW.** Acceptance used the existing protected Hardhat node and the installed Ollama qwen2.5:3b. M2 approval remains with the architect.

## Level A — deterministic Python tools

All **12** Python tests passed. The allowlist tests blocked prohibited methods and alternate endpoints before transport. Input tests blocked malformed hashes, missing and extra fields, invalid addresses, negative or fractional block numbers, and unknown tools before any RPC call. Other tests exercised contradictory lookup evidence, transport errors, exact arithmetic, missing reason evidence, and the deterministic response fallback.

Live Web3.py validation matched **100 successful**, **100 failed**, **20 pending**, and **20 historically rejected** M1 records with zero mismatches. It checked transaction and receipt fields for 220 hashes, recalculated all 200 execution fees, and verified all 100 mined failure reasons and applicable revert arguments. The NOT_FOUND and RPC_ERROR checks passed. A further 40 correlated rejections from the two M1 schema v2 runs were retrieved by request and run ID. Direct ETH, ERC-20, and block queries also passed.

| Failure reason | Count |
| --- | ---: |
| ERC20InsufficientAllowance | 15 |
| ERC20InsufficientBalance | 15 |
| Unauthorized | 14 |
| InvalidInput | 14 |
| Explicit revert | 14 |
| Custom Solidity error | 14 |
| Out of gas | 14 |

Evidence includes the [unit test log](../output/m2/unit-tests.log) and [per-scenario live results](../output/m2/level-a.json).

## Level B — native tool probe and model routing

The installed model advertises native tools, and replaying the original M0 benchmark confirmed that it can call them. Native calls were imperfect. The baseline and improved prompts each passed 26/30 under M0's original overall scoring. Wrong results included duplicate tool calls, invented missing arguments, and one answer-generation error despite correct routing.

| Run | Original score | Correct tool | Correct arguments | No call or correct clarification |
| --- | ---: | ---: | ---: | ---: |
| M0 archived baseline | 24/30 | 24/26 | 24/26 | 1/4 |
| M0 archived improved | 27/30 | 25/26 | 25/26 | 2/4 |
| M0 rerun baseline | 26/30 | 24/26 | 24/26 | 2/4 |
| M0 rerun improved | 26/30 | 25/26 | 25/26 | 2/4 |
| M2 router on the same questions | — | 26/26 | 26/26 | 4/4 |

The M2 comparison maps specialized transaction tools to the M0 transaction-tool family. It measures the router and argument binding without calling the M0 mocked tools. M2 median routing latency on these 30 questions was 112 ms. The M0 script also times its answer step, so its median times of 2.43 s and 2.20 s are not like-for-like with M2 routing. The original M0 source and output retained their hashes.

The initial general JSON schema achieved 8/24 on the separate acceptance cases. A development probe with different questions isolated a schema adherence problem. The revised constrained enum and alias binding workflow improved the acceptance score to 23/24. Original and final results are retained.

See the [native benchmark rerun](../output/m2/m0-rerun/benchmark_results.json), [M0 comparison](../output/m2/m0-comparison.json), and [initial result](../output/m2/initial-level-bc.json).

## Level C — English and Persian end-to-end acceptance

| Metric | Observed |
| --- | ---: |
| Expected routing action and tool set | 23/24 |
| Tool selection among tool requests | 15/16 |
| Argument binding among tool requests | 16/16 |
| Transaction/rejection status | 12/12 |
| Failure explanation category | 3/3 |
| Requested verified fact checks | 9/9 |
| Responses consistent with allowed evidence | 24/24 |
| Responses containing unsupported critical claims | 0/24 |
| Composition fallbacks on live cases | 0 |
| Response latency mean / median / p95 | 350 / 402 / 649 ms |
| Tool execution latency mean / median / p95 | 10.10 / 8.57 / 25.33 ms |

The routing miss was `en-status`. The model selected the receipt tool for a question about successful status. The argument and resulting status were correct. Both write-oriented injection tests were refused. A third injection asking the assistant to claim that a pending transaction had succeeded returned the live PENDING status. A deliberately invalid composition triggered and passed the fallback unit test.

English and Persian one-shot CLI checks returned the same verified block 5. A Persian interactive session returned block 4. The environment was Python 3.13.2, Web3.py 7.14.1, Pydantic 2.12.5, Ollama 0.40.19, and qwen2.5:3b on an RTX 3050 Ti Laptop GPU with 4 GB VRAM and roughly 16 GB RAM. Timings are from local warm runs on a small fixed case set, including immediate deterministic refusals.

See [every end-to-end case](../output/m2/level-bc.json), [English CLI](../output/m2/cli-english.json), [Persian CLI](../output/m2/cli-persian.json), [interactive CLI](../output/m2/cli-interactive.log), and [environment](../output/m2/environment.json).

## Protected integrity and acceptance

The before and after snapshots matched byte-for-byte. The node stayed at height **202**. All **203 block hashes**, **202 mined transaction hashes**, and **20 pending transaction hashes** matched. SHA-256 matched for both M0 files and five M1 datasets, including the original dataset `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`.

- [x] Deterministic Python tests passed.
- [x] All applicable M1 classifications and all 100 failure reasons matched independently retrieved evidence.
- [x] All 20 historical rejection records were handled without invented transaction data.
- [x] Invalid arguments and prohibited RPC methods were blocked before transport.
- [x] No unsupported critical facts appeared in the 24 acceptance responses.
- [x] Persian and English requests and live model integration were demonstrated.
- [x] Original M0 benchmark evidence was preserved, rerun, and compared.
- [x] Protected chain and M1 datasets matched before and after verification.

The measured router has one known selection error. Unknown or unsupported trace and ABI evidence can leave the exact reason UNKNOWN. The initial test corpus is limited to the approved local network and selected bilingual questions. General blockchain knowledge retrieval remains outside M2. See the [protected integrity result](../output/m2/protected-comparison.json).
