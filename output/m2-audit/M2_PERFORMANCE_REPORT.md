# M2 performance and reliability report

## Conditions

Windows, Python 3.13.2, Web3.py 7.14.1, Ollama 0.40.19 and qwen2.5:3b Q4_K_M served on loopback. The model digest was `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`. The protected Hardhat node reported chain ID 31337. The GPU was an RTX 3050 Ti Laptop GPU with 4,096 MiB VRAM and system memory was approximately 16 GiB. The model was exercised serially with temperature 0 and no service restart. A second client queried read-only Hardhat evidence for part of the run.

## Latency

Before the first attempt, Ollama `/api/ps` listed no loaded models. The first routing call took **3,858 ms** at the client. Ollama reported **3,628 ms** loading, **123 ms** prompt evaluation, and **86 ms** generation. The audit captured cold routing latency. It did not capture a separate complete cold end-to-end response duration.

The final scored run was warm. Durations are in milliseconds, rounded. The raw case and model timings retain higher precision.

| Measurement | N | Median | p95 | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Held-out response | 120 | 508 | 945 | 1,213 |
| Failure response | 100 | 495 | 540 | 587 |
| Held-out Ollama request, client wall time | 228 | 165 | 559 | 961 |
| Failure Ollama request, client wall time | 200 | 209 | 379 | 429 |
| Held-out model generation, Ollama server | 228 | 108 | 423 | 712 |
| Failure model generation, Ollama server | 200 | 128 | 229 | 238 |
| Held-out tool execution | 102 | 8.59 | 15.87 | 18.06 |
| Failure tool execution | 100 | 12.13 | 15.00 | 17.02 |

The sampler collected 66 readings during the warm evaluation and stability cases. Peak sampled device VRAM use was **2,173 MiB**. Minimum available system RAM was **1,691 MiB**. The sampled Python evaluator working set peaked at **80,048 KiB**, and the Ollama parent working set at **57,484 KiB**. Process samples do not isolate all Ollama worker memory. Device readings include other GPU activity. No throughput or concurrent-load claim follows from this serial run.

## Reliability

- Timeout and model transport failure count was **0/428** in the primary scored model requests. **0/220** primary requests ended in an unexpected invalid routing output.
- The response validator fell back on **8/95** held-out composed responses and **0/100** failure responses. That measures rejected composition at the application boundary. Raw model plans were not retained, so syntax-only invalidity cannot be separated from a schema or permutation violation for those eight cases.
- Isolated Ollama refusal returned a controlled unavailable response before a tool ran. Both RPC lookup timeout stages returned RPC_ERROR, and malformed or contradictory lookup identities were rejected.
- An unexpected RuntimeError escaped the agent. Some superficially valid malformed evidence passed validators, including gas used above the gas limit, duplicate block transaction hashes, and an uncorrelated RPC response. See F01, F03, F04, and F07 in the [source review](M2_SOURCE_CODE_REVIEW.md).
- The first audit harness attempt halted on an unanticipated nonexistent block selected by the model. The warm run corrected the audit harness only and repeated the frozen dataset. The original failure log remains available.

Evidence includes [cold sample and first attempt performance](first-attempt-performance.json), [warm performance samples](performance-raw.json), [scored model requests](evaluation_results.json), [isolated reliability outcomes](security-and-reliability.json), and [lookup stage timeouts](lookup-stage-timeouts.json).
