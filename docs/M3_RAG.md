# M3.1–M3.3: Local multilingual retrieval

M3.1 checks the host and benchmarks the embedding model. M3.2 produces a reproducible corpus and a persistent Chroma index. M3.3 implements standalone retrieval and measures it on fixed English and Persian queries. Agent integration and answer generation are outside these three stages.

## Architecture

```mermaid
flowchart LR
  A[Official source commits] --> B[SHA-256 verified source cache]
  B --> C[Section line spans and deterministic chunks]
  C --> D[BGE-M3 FP16 via loopback Ollama]
  D --> E[Local ChromaDB PersistentClient]
  Q[English or Persian query] --> D
  E --> R[Ranked cited source sections]
  R --> V[Offline retrieval evaluation]
```

- **Sources.** The [manifest](../m3_rag/sources.json) pins official Ethereum developer docs, EIP and ERC specifications, Solidity v0.8.30 docs, and OpenZeppelin Contracts v5.4.0 NatSpec. Each entry contains the public URL, upstream repository and repository-relative path, immutable commit, version, SHA-256, and selected section line ranges. The fetcher verifies every file before use. Source contents and the downloaded model stay local.
- **Chunking.** Inspect the specified source ranges in order. Normalize lightweight markup, divide each section into 160-word windows with 24 words of overlap, and prepend the document and section titles only for embedding. Chunk IDs are derived from the section, revision, within-section offset and text. Returned metadata includes the section ID, title, version, content hash, public source URL and pinned line permalink. The manifest assigns topics for inspection.
- **Embeddings.** [BAAI BGE-M3](https://huggingface.co/BAAI/bge-m3) is served by the existing loopback Ollama runtime using [`bge-m3:567m-fp16`](https://ollama.com/library/bge-m3:567m-fp16). The client checks the installed manifest digest and requires finite, unit-norm 1,024-dimensional vectors. It sends full input with truncation disabled. This baseline uses BGE-M3 dense embeddings.
- **Storage.** ChromaDB 1.5.9 uses its local persistent client, explicit vectors and cosine distance. The collection name is derived from the manifest, chunk policy and model digest. Build resumes missing chunks and only serves the collection once the expected IDs are present. Repeated builds reuse existing chunks. Source cache and vector database default to the ignored `.m3/` directory.
- **Retrieval.** Embed an NFC-normalized query, query the small Chroma collection and return the highest-scoring chunk per section with citations. The same index serves English and Persian. Source content is English, so Persian exercises cross-language retrieval. Scores express cosine similarity.

## Run locally

From the repository root in PowerShell, with the existing Ollama service on loopback:

```powershell
uv venv --python 3.13.2 .tools/m3-venv
uv pip sync --python .tools/m3-venv/Scripts/python.exe requirements-m3-win.lock
ollama pull bge-m3:567m-fp16
$py = './.tools/m3-venv/Scripts/python.exe'
& $py -B -X utf8 -m m3_rag fetch
& $py -B -X utf8 -m m3_rag.evaluate benchmark --out .m3/benchmark-run.json
& $py -B -X utf8 -m m3_rag build
& $py -B -X utf8 -m m3_rag query 'What does receipt status zero mean?' --k 3
& $py -B -X utf8 -m m3_rag query 'وضعیت صفر در رسید تراکنش یعنی چه؟' --k 3
& $py -B -X utf8 -m m3_rag.evaluate evaluate --out .m3/evaluation-run.json
& $py -B -X utf8 -m unittest discover -s m3_tests -v
```

Use a new report path for each measurement. Querying the persisted index uses the local embedding API and does not fetch documents or call the blockchain. For a fresh corpus, revise the pinned manifest deliberately. A changed manifest creates a new collection and keeps the previous collection intact.

## Evaluation design

[Evaluation dataset](../m3_rag/evaluation.json) contains 22 answerable questions per language and three out-of-scope probes per language. The two language sets are paired by topic. The set was frozen before running retrieval. Gold labels identify relevant source sections for each question. SHA-256 with LF line endings is `b1de838eddc56cc02cc205eb823a6778a7f3621b160e164f34fb33c107027e96`.

Recall@K is the fraction of all labeled sections returned in the first K distinct sections, macro-averaged over answerable queries. Hit rate counts queries with at least one labeled result. MRR@10 is the average reciprocal rank of the first labeled result, with a zero for misses through rank 10. The six out-of-scope cases are reported separately. An unlabeled section can still be useful, so top misses need qualitative review.

Warm retrieval latency measures local embedding, Chroma query and distinct-section result assembly after an unscored warm-up. The separate BGE-M3 benchmark records the first request and warm batches of 1, 8 and 16 passages. Resource evidence includes Python and Ollama process-tree RSS, host available RAM, model residency and sampled device VRAM. Device and process-tree measurements can include other workloads.

## Measured results

**M3.1.** Windows 11 Pro x64, Core i7-14700HX (20 cores, 28 threads), 23.7 GiB usable RAM, and RTX 5060 Laptop GPU with 8,151 MiB VRAM. Python 3.13.2, ChromaDB 1.5.9, and psutil 7.2.2 ran in a separate environment. All 85 locked packages passed `uv pip check`. Ollama 0.40.13 reported BGE-M3 FP16 resident entirely on the GPU at a 4,096-token runtime context, using 657 MiB of model VRAM. The model was absent from the runner list before the benchmark. The first request took 21.14 s, including 14.33 s of reported loading. Sampled device VRAM rose from 278 to a peak of 1,087 MiB. Peak Python RSS was 81 MiB, peak Ollama tree RSS was 1.31 GiB, and the minimum available host RAM was 11.09 GiB. [Benchmark and samples](m3-evidence/bge-m3-benchmark.json)

| Warm batch | Median wall time | Median passages/s |
| ---: | ---: | ---: |
| 1 | 32.6 ms | 30.7 |
| 8 | 152.4 ms | 52.5 |
| 16 | 279.3 ms | 57.3 |

**M3.2.** All 16 source files verified by SHA-256. The first build indexed 86 chunks across 54 distinct sections in 4.32 s with the model warm. It used 1.75 MiB of Chroma disk space. A second process reopened the index and embedded zero chunks on a repeated build. Independent CLI processes retrieved cited results in both languages. [Index build record](m3-evidence/index-build.json)

**M3.3.** All 44 answerable questions had at least one labeled section in the first 10 results, and 39 had a labeled result at rank one. The fractional Recall@K values below measure coverage of every gold section. The results are from one run of the frozen set. [Per-query results and samples](m3-evidence/retrieval-results.json)

| Queries | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | Retrieval p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All answerable (44) | 48.5% | 81.4% | 86.4% | 90.5% | 0.927 | 40.4 / 74.3 ms |
| English (22) | 53.8% | 80.3% | 85.6% | 88.6% | 0.960 | 38.2 / 74.7 ms |
| Persian (22) | 43.2% | 82.6% | 87.1% | 92.4% | 0.894 | 41.3 / 71.2 ms |

For answerable cases, median embedding latency was 35.6 ms and median Chroma query plus result assembly was 4.8 ms. The slowest answerable case took 4.10 s. Three out-of-scope probes also took 2.85–5.93 s. Ollama attributed those delays to the embedding requests, with reported loads below 3 ms. This run does not establish a cause for the tails. Evaluation peaked at about 101 MiB Python RSS, 1.30 GiB Ollama process-tree RSS and 1,087 MiB device VRAM. The benchmark did not measure simultaneous M2 generation.

### Incorrect and irrelevant results

| Frozen case | Rank-one result and observed issue |
| --- | --- |
| `fa-safe-block` | EIP-658 receipt status addresses execution outcome. The finalized block tag was rank two. |
| `fa-tip-cap` | The selected base-fee example explains block-to-block changes, with little help for the user's fee-cap question. A labeled fee-calculation section was rank two. |
| `fa-no-return` | The first result explains allowance spending. The second covers approval compatibility. The relevant SafeERC20 transfer-wrapper section was rank three. |
| `en-burn-and-tip`, `fa-burn-and-tip` | The top-ranked fee-calculation example explains both the tip and the burn, but that example was absent from the frozen labels. The first labeled result was rank nine in English and rank three in Persian. The reported metrics retain the original labels. |

All six out-of-scope probes returned nearest sections. Weather and PostgreSQL produced unrelated ERC-20, gas or Solidity matches. The Bitcoin mining-difficulty queries produced Ethereum consensus or gas sections that could not answer the question. These cases are recorded separately and excluded from Recall and MRR.

The three M3 tests passed, including reopening a persistent index in a fresh process. The 24 existing M2 tests and 19 Node RPC/evidence tests also passed. Read-only snapshots matched all 203 M1 block hashes, 202 mined hashes and 20 pending hashes before and after the run. The checksum comparison covered 250 historical and active baseline evidence files. Qwen2.5:3b retained its original model digest, and the M2 prompts, routing, and tools were untouched.

## Limitations for review

- This initial set is small and paired. It does not estimate open-world accuracy or independently validate Persian translations. It measures retrieval rather than generated answer quality.
- The corpus is a curated set of official English sources. It does not cover every network, wallet, protocol, contract deployment or application. Pinned upstream revisions require a deliberate refresh.
- The current ranking uses dense cosine similarity alone. Similarity is not a calibrated confidence or abstention score. The top-K mode returns nearest sections even for unsupported topics.
- The current implementation retrieves candidates from the entire small collection to deduplicate sections deterministically. A much larger corpus would need a bounded candidate pool, profiling and regression checks.
- Neither chain state nor M2 behavior is involved in ingestion, retrieval, or evaluation. No routing, prompt, LLM or blockchain-tool integration is part of this milestone.
