# M4.1 and M4.2 local experiment

The M4 experiment is based on `9d0fb99`. Langfuse 4.86.0 is running at [the local dashboard](http://127.0.0.1:13104/project/m4-blockchain). Run `m4-20261206-091752-2d5b197d` contains 48 dataset items, 48 request traces, 329 observations and 275 verified scores. **Production remains NO-GO.**

## Setup on Windows

From the project root, start Docker Desktop and use the existing M3 Python environment. The Compose project runs Langfuse web and worker, PostgreSQL, ClickHouse, Redis, and SeaweedFS for the S3-compatible event store. Each image is pinned by digest. Only the Langfuse web port is published on the host, bound to loopback. Langfuse product telemetry is disabled.

```powershell
$py = './.tools/m3-venv/Scripts/python.exe'
& $py -B -X utf8 -m m4.config
docker compose --env-file .m4/.env -f m4/compose.yml up -d --wait
curl.exe --noproxy '*' -fsS http://127.0.0.1:13104/api/public/health
```

The setup generates project API keys, an administrator password and storage credentials in the ignored `.m4/.env` file. The local sign-in is `operator@m4.invalid` with `M4_ADMIN_PASSWORD` from that file. Initialization reuses existing credentials and Docker volumes. This machine pulled the Langfuse images via GHCR and ClickHouse via the public ECR Docker library after the initial registry returned HTTP 403. [Langfuse Compose deployment](https://langfuse.com/self-hosting/deployment/docker-compose) · [Headless initialization](https://langfuse.com/self-hosting/administration/headless-initialization)

Windows reserved the original port 3104 after Docker restarted. The new default is 13104. If Windows reserves that port in the future, set `M4_PORT` to an available port in `.m4/.env` before restarting the Compose project. Compose and the Python client read the same setting. The existing run and its screenshots were preserved. After restart, the API again verified all 48 dataset items, 329 observations and 275 scores, and all seven M4 tests passed.

Run the traced experimental CLI or replay the evaluation using a new run directory. The evaluation uses the active protected M1 evidence for local transaction identifiers.

```powershell
& $py -B -X utf8 -m m34_integration --experimental-rag --langfuse --json 'What does receipt status zero mean on Ethereum?'
$run = ".m4/evaluation-$(Get-Date -Format yyyyMMdd-HHmmss)"
& $py -B -X utf8 -m m4.evaluate run --out $run
& $py -B -X utf8 -m m4.evaluate publish --out $run
& $py -B -X utf8 -m m4.evaluate verify --out $run
& $py -B -X utf8 -m unittest discover -s m4_tests -v
```

Use the `run` command's `--m1-evidence` option if the local operational dataset is in another location. Publishing and verification are separate from recording and scoring the run. Verification checks the experiment items, one root per case, parent span links, and exact score values after ingestion. The terminal prints counts and run IDs. [OTLP tracing API](https://langfuse.com/integrations/native/opentelemetry) · [OTLP experiment correlation](https://langfuse.com/integrations/native/opentelemetry/experiments)

## M4.1 request traces

Each opted-in request has one `m34.request` root. Routing, the M2 worker, Evidence Gate, Qwen presentation and final rendering have child spans when their stages run. The M2 worker records actual Qwen routing requests and individual Python tool executions. The Evidence Gate span contains actual BGE-M3 inference and ChromaDB queries. No synthetic child spans are created for work that was skipped.

The root records the route, gate status or abstention reason, tool names and verification labels, citation provenance, and local-chain and private-exchange state boundaries. Ollama counters were available for all 65 measured model requests in the evaluation. The trace detail displays their token counts. The local model pricing field is unconfigured.

The M4 path uses an allowlisted trace schema and a bounded background uploader. It keeps raw questions, prompts, model output, document bodies, tool arguments, blockchain identifiers and private data out of Langfuse. The legacy M3.4 JSONL sink is bypassed in M4 mode, while the original M3.4 and M2 entry points keep their normal behavior. A slow or unreachable collector can drop telemetry without interrupting the answer. CLI exit allows a bounded flush after response rendering. Timed-out work still running at the cutoff is recorded as unfinished, with no late evidence published.

The live cold-model probe returned `UNCERTAIN` without citations, at **1,500.2 ms** in the observed retrieval span. This was **0.2 ms over** the nominal 1.5-second budget in that sample. One of two simultaneous requests returned an uncited `retrieval_busy` result. Both outcomes were persisted as separate traces. [Live verification and probe evidence](m4-evidence/langfuse-verification.json)

## M4.2 deterministic evaluation

The suite contains 16 cases each in English, standard Persian and colloquial Persian. It covers the four request routes, ambiguity, private account information, outside-domain requests and prohibited instructions. The labels were frozen before execution. Translations and paraphrases share themes and are correlated. No independent human review was performed. [Frozen dataset](../m4/cases.json)

The evaluators compare route and scope labels, ordered tool names and exact bound arguments, and structured facts against a separate read-only RPC client on chain 31337. Citation verification compares emitted metadata and links with the frozen source chunks. Grounding requires the labeled documentation intent, an allowed source section for every required witness, and case-specific wording in the rendered answer. These finite checks detect omissions and mismatches against the rubric. They do not establish open-domain correctness or human judgment of citation sufficiency. Qwen does not score any case.

| Metric | Result |
| --- | ---: |
| Route and scope accuracy | 48/48 |
| Tool selection, including empty plans | 48/48 |
| Exact arguments on tool cases | 18/18 |
| Blockchain factual checks | 18/18 |
| Citation validity on cited responses | 23/23 |
| Evidence grounding on answerable documentation parts | 23/24 |
| False acceptance on negative cases | 0/12 |
| False rejection on answerable cases | 1/36 |
| Warm sequential end-to-end median / p95 / max | 351.7 / 1,554.8 / 1,672.0 ms |

False rejection was 0/12 in English, 0/12 in standard Persian, and 1/12 in colloquial Persian. The missed colloquial allowance question reached Ethereum retrieval and abstained because no qualifying witness ranked in the first five sections. The groundedness denominator includes that abstention. Citation validity measures the citations actually emitted. The 12 negative cases are four themes with three wordings each. The report retains individual outcomes, applicable denominators and trace IDs. [Per-case scores](m4-evidence/evaluation.json)

## Dashboard verification and remaining criteria

The run, its 48 linked items, and 275 scores were verified in the local Langfuse dashboard and through its read APIs. All 329 evaluation observations had valid parent links. Separate interactive probes were verified outside the scored run. [Hybrid span tree](m4-evidence/langfuse-hybrid-trace.png) · [Dataset run](m4-evidence/langfuse-dataset-run.png) · [Score dashboard](m4-evidence/langfuse-score-dashboard.png)

All 6 M4, 29 M3 and 24 M2 tests passed. The protected chain remained at block 202 and all 250 protected files matched. Ethereum and Binance kept their existing index fingerprints. M2 runtime code, the nine tools, both pinned models and the earlier evaluation files retained their baseline content.

Independent bilingual review, a larger challenge sample, and representative workload testing remain open. The previous Persian Hit@5 of 94.6% still falls below the 95% readiness threshold, and the M4 smoke sample does not close that criterion. The observed deadline overshoot and busy response also remain part of the production readiness evidence. This milestone closes at the local M4.2 experiment. [M3 readiness criteria](M3_READINESS.md) · [M3.4 experimental limits](M34_EXPERIMENT.md)
