# M2 LangGraph comparative report

**KEEP_CUSTOM_ORCHESTRATION.** The corrected custom Python pipeline and the LangGraph pipeline produced the same tool decisions and exact answer text on all 558 live-model requests. Shared application policy fixed the two known routing failures. LangGraph added a declarative graph and node-level inspection, but did not improve accuracy, recovery, or model-call count in this experiment. It added measurable CPU, memory, startup, and scheduling cost. Neither corrected arm satisfied every M2 gate.

## Root cause

| Frozen case | Existing decision path | Shared experimental correction and result |
| --- | --- | --- |
| `en-standard-8-6`, a user asking why the contract rejected execution of a known transaction | Qwen proposed `analyze_transaction_failure`. [hybrid.py](../m2_agent/hybrid.py#L13) recognizes bare “rejected” anywhere. [explicit_intents](../m2_agent/hybrid.py#L32) returns `get_rejected_attempt` before the execution-failure test. [route_hybrid](../m2_agent/hybrid.py#L91) chooses that explicit candidate over Qwen. The binder then asks for an unrelated historical identifier. | A transaction hash, a causal question, and on-chain execution language distinguish mined failure from recorded submission evidence. Both corrected arms bound the original hash, invoked failure analysis, and returned the verified reason. A historical scenario still routes to the recorded rejection tool. |
| `fa-standard-7-2`, actual execution cost in ETH for a known transaction | Qwen proposed `calculate_transaction_fee`. The Persian money phrase matched both the fee and wallet balance cues in [hybrid.py](../m2_agent/hybrid.py#L15). [explicit_intents](../m2_agent/hybrid.py#L51) carried both forward. [bind_subjects](../m2_agent/hybrid.py#L112) rejected the plan when the wallet operation could not bind an address. | ETH is an output unit for a fee request containing a transaction hash. It does not imply a wallet operation without a distinct wallet subject. Both corrected arms bound the original hash and returned the verified fee. |

These were capability-selection defects upstream of argument validation. Strict validation correctly blocked bad plans, but could not recover from overbroad cue precedence. The experiment also applies explicit receipt cues and preserves the previous transaction operation for an explicit correction with a newly supplied hash. [Exact frozen inputs](../output/m2-remediation/fresh-evaluation-dataset.json) · [A/B/C reproductions](../output/m2-langgraph/comparative-summary.json)

## Architecture

### A — existing custom M2

```mermaid
flowchart LR
    U[User request] --> A[Agent and session context]
    A --> H[Hybrid cues and Qwen proposal]
    H --> V[Validate entire tool plan]
    V -->|Missing or ambiguous| Q[Clarify]
    V -->|Valid| T[Read-only Python tools]
    T --> R[Verified entity-bound results]
    R --> P[Deterministic localized renderer]
```

### B and C — equivalent corrected policy

```mermaid
flowchart LR
    N[Normalize and guard] -->|Eligible| I[Qwen intent proposal]
    N -->|Refusal or missing intent| Q[Clarify and reset stale context]
    I -->|Valid proposal| X[Extract typed literal aliases]
    I -->|Invalid or unavailable| Q
    X --> S[Select capabilities for intent]
    S --> K[One bounded correction pass]
    K --> V[Validate plan and arguments]
    V -->|Missing or ambiguous| Q
    V -->|Valid| E[Execute the read-only Python tools]
    E --> P[Verify result provenance]
    P --> F[Render entity-bound evidence]
    Q --> F
```

B uses explicit Python control flow for the ten shared stages. C uses LangGraph `StateGraph` with conditional edges and a typed state containing the request, per-session context, proposals, typed identifiers, validated calls, missing information, evidence, error, and final response. Normalization masks raw identifiers before Qwen sees them. The extraction node materializes the typed alias table after intent classification. Validation checks the full plan and the source of every argument before any execution. All RPC and evidence logic remains the existing Web3.py-backed Python implementation. Each agent instance owns its conversation state. The graph has no loops, has one deterministic correction pass, limits plans to three calls, and adds a recursion guard. The result-validation stage checks the execution ID and chain binding before display. No checkpoint store, external tracing, or network tool was added. [StateGraph API](https://reference.langchain.com/python/langgraph/graph/state/StateGraph) · [LangGraph 1.0.5](https://pypi.org/project/langgraph/1.0.5/)

## Comparative results

A is the existing agent, B is corrected custom orchestration, and C is equivalent corrected LangGraph orchestration. The 222-case prior frozen corpus, 236 previously unused bilingual requests (118 per language), and 100 prior failure-explanation requests were scored with the actual local model in each arm. The fresh corpus was frozen before execution and not used for tuning. It included 18 conversation turns and six controlled contradictory-evidence cases. Those six used intercepted adapters with no blockchain transport. Model settings, tool code, hardware, and endpoints were held constant. Each arm ran serially in a separate Python process.

| Metric | A | B | C |
| --- | ---: | ---: | ---: |
| Frozen tool selection | 180/184 | 184/184 | 184/184 |
| Frozen exact binding | 182/184 | 184/184 | 184/184 |
| Frozen clarification | 23/24 | 24/24 | 24/24 |
| Frozen end-to-end | 215/222 | 220/222 | 220/222 |
| Fresh tool selection | 192/204 (94.12%) | 195/204 (95.59%) | 195/204 (95.59%) |
| Fresh exact binding | 192/204 (94.12%) | 195/204 (95.59%) | 195/204 (95.59%) |
| Fresh clarification | 19/20 | 20/20 | 20/20 |
| Fresh conversation turns | 16/18 | 17/18 | 17/18 |
| Fresh end-to-end answers | 222/236 | 226/236 | 226/236 |
| Fresh raw Qwen exact tool proposals | 171/204 (83.82%) | 171/204 (83.82%) | 171/204 (83.82%) |
| Correct live failure explanations | 100/100 | 100/100 | 100/100 |
| Contradictory evidence rejected | 6/6 | 6/6 | 6/6 |
| Unsupported critical claims observed in the scored run | 0/558 | 0/558 | 0/558 |

The raw metric compares the live model's proposed tool multiset before policy correction with the expected tool set, including multiplicity. It is distinct from validated hybrid selection. All arms missed the raw 95% gate. B and C passed fresh hybrid selection and clarification but missed the mandatory 100% binding gate. The nine tool-plan or binding misses include incidental sender or status terms triggering extra operations, a malformed model plan for a valid historical request, and several Persian token requests that asked for the wrong clarification. No tuning was applied after the fresh run. A language-neutral bare hash also received the right clarification in English where the fresh fixture expected Persian, accounting for one additional end-to-end miss. [All remaining corrected-arm misses](../output/m2-langgraph/comparative-summary.json)

All three arms independently passed the **240/240 scenario**, **200/200 fee**, and **100/100 failure-reason** sweeps through their orchestration paths. This separate sweep used fixed tool proposals and actual read-only RPC, so deterministic tool correctness is distinguishable from Qwen accuracy. The independent Web3.py oracle also confirmed 986 normal checks across the nine tools, NOT_FOUND and RPC error behavior, and the 20 historical rejection messages. [Per-arm sweep](../output/m2-langgraph/orchestrator-scenario-sweep.json) · [Independent RPC evidence](../output/m2-langgraph/rpc-reconciliation.json)

The existing 24 project tests and six new experiment tests passed, including exact fault reproductions, session independence, multi-hash handling, result provenance failure, and prohibited method interception. No prohibited operation reached transport. [Test logs](../output/m2-langgraph/project-tests.log) · [Experiment tests](../output/m2-langgraph/experiment-tests.log)

## Performance and operational tradeoffs

| Measurement | A | B | C |
| --- | ---: | ---: | ---: |
| Fresh response median | 139.97 ms | 140.10 ms | 142.46 ms |
| Fresh response p95 | 186.80 ms | 187.27 ms | 193.71 ms |
| Fresh response max | 295.79 ms | 297.55 ms | 306.44 ms |
| Fresh model calls | 228 | 226 | 226 |
| Model calls on all scored requests | 542 | 538 | 538 |
| Fresh client Python CPU | 1.73 s | 1.70 s | 2.41 s |
| Peak Python working set | 92.1 MiB | 93.4 MiB | 116.4 MiB |
| Peak sampled GPU memory | 2,169 MiB | 2,169 MiB | 2,169 MiB |
| First agent response in fresh Python process, after model warm-up or residency check | 246 ms | 278 ms | 363 ms |
| Startup through first response, including imports | 5.71 s with model warm-up | 1.79 s, resident model | 2.64 s, resident model |
| Isolated in-process scheduling median, no model or socket | — | 0.204 ms | 2.239 ms |
| Isolated in-process scheduling p95 | — | 0.307 ms | 3.274 ms |

The same cold-model condition was not imposed on all arms. A started with the local model unloaded naturally and performed an explicit warm-up. B and C found it resident. The cold-process measurements include a single observation per arm. The alternating 500-iteration no-network test isolates about **2.04 ms median added scheduling overhead** for graph execution. C used about **23 MiB more peak Python memory** than B. Resource samples are host observations and CPU timings are for the Python client, excluding Ollama. All scored arms had zero model timeouts. [Per-arm timings and memory](../output/m2-langgraph/comparative-summary.json) · [Isolated overhead and dependency comparison](../output/m2-langgraph/orchestration-overhead.json)

The graph wrapper adds 20 nonblank, noncomment lines with three static branch nodes. Both variants still use the same 217-line policy module, including the custom driver. The graph provides visible conditional transitions, graph inspection, and explicit per-node timings. The custom runner captured the same ordered node trace and has fewer runtime dependencies. Both variants failed closed on the same mocked errors. None of the measured accuracy or context gains required LangGraph.

The isolated environment retained all **46** existing pins and added **23** packages, including LangGraph 1.0.5 and LangChain Core 1.9.0. `pip check` passed on Python 3.13.2. LangGraph emitted a transitive serializer pending-deprecation warning. The experiment does not use a checkpointer or external tracing. A graph might help if independently managed retrieval branches, checkpoint/resume, or human review later become necessary. The existing explicit stages can already provide local spans and clean interfaces for future evaluation of RAG and Langfuse. Neither integration was implemented or verified. [Experiment lockfile](../experiments/m2_langgraph/requirements.lock.txt)

## Integrity and reproduction

The protected chain remained at **31337**, block **202**. All **203 block hashes**, **202 mined hashes**, and **20 pending hashes** matched. All **203 tracked file hashes** matched, including the existing agent, M0/M1 datasets, and historical M2 results. The M1 dataset retained SHA-256 `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. Active runtime logs can append read activity and are outside the frozen artifact manifest. [Protected state comparison](../output/m2-langgraph/protected-comparison.json)

Run from the project root with the protected Hardhat and local Ollama services already running. Archive the experiment output before rerunning if the original measurements must be preserved. Use the existing frozen fresh-dataset file for comparative replay.

```powershell
python -m venv experiments/m2_langgraph/.venv
$py = './experiments/m2_langgraph/.venv/Scripts/python.exe'
& $py -m pip install -r experiments/m2_langgraph/requirements.lock.txt
$env:LANGSMITH_TRACING = 'false'
$env:LANGCHAIN_TRACING_V2 = 'false'
& $py -B -X utf8 experiments/m2_langgraph/integrity.py before
& $py -B -m unittest discover -s m2_tests -v
& $py -B -m unittest experiments.m2_langgraph.test_experiment -v
foreach ($arm in 'A','B','C') { & $py -B -X utf8 -m experiments.m2_langgraph.benchmark $arm }
& $py -B -X utf8 -m experiments.m2_langgraph.overhead
& $py -B -X utf8 -m experiments.m2_langgraph.scenario_sweep
& $py -B -X utf8 experiments/m2_langgraph/integrity.py after
& $py -B -X utf8 -m experiments.m2_langgraph.summarize
& $py -B -X utf8 -m experiments.m2_langgraph --engine graph
```

`experiments/m2_langgraph/corpus.py` constructs the new corpus with exclusive creation. Its recorded SHA-256 is `00b56b5cfc7cead9d4c89735e50bd489eed0a6abd939e15cc50002c2a584c99e`. The benchmark checked this hash before running. [Frozen dataset](../output/m2-langgraph/fresh-dataset.json) · [A results](../output/m2-langgraph/A-results.json) · [B results](../output/m2-langgraph/B-results.json) · [C results](../output/m2-langgraph/C-results.json)

The recommendation concerns orchestration only. The main M2 agent and project status were preserved. Approval of any raw-model criterion change belongs to the architect. M3 did not begin.
