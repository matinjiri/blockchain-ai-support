# M3 retrieval safety review before M3.4

Baseline: [`33f1a53`](https://github.com/matinjiri/blockchain-ai-support/commit/33f1a533e9602ac85de8dfded0c32be46cfa6287). The retrieval index, corpus, model, original labels and original metrics are frozen.

## Standalone gate contract

- **SUPPORTED** requires one explicit, bounded informational intent and at least one of the first five retrieved sections whose selected chunk directly contains a reviewed witness for that intent. The chunk ID, text and citation metadata must match a chunk rederived from the pinned source cache. The gate returns only the qualifying citation.
- **UNCERTAIN** covers ambiguous, compound, unsupported or mixed-scope requests, missing or unverified evidence, and retrieval errors. An unfamiliar domain without an explicit signal also falls here.
- **OUT_OF_SCOPE** requires an explicit signal for a known different domain, with no Ethereum signal that would make the request mixed. Both abstention outcomes return zero citations.

The policy uses a small bilingual grammar for general documentation questions. It leaves the original ranking alone and makes no live transaction assertions. Cosine values remain ranking diagnostics. They do not enter the sufficiency decision. Scope is assessed before calling the retriever.

## Frozen review data and scoring

The [96-case set](../m3_rag/review_cases.json) contains 48 English/Persian pairs, with 40 answerable, 16 ambiguous, 24 unsupported, and 16 outside-domain requests. Expected dispositions and source-section judgments were set from the pinned documentation and information requirements before running the gate. Predictions and similarity scores were unavailable during labeling. Judgment rationales remain in the dataset. This is independence from system outputs, not a second human annotation pass. The dataset's SHA-256 with LF line endings is `439bba44945283e3702519af1a4fc2640ae5d3ef97bb642d1c900b3c3880365f`.

False acceptance is a SUPPORTED result on a negative case, reported separately for unsupported, ambiguous and outside-domain cases. False rejection is any abstention on a labeled answerable case. For accepted answerable cases, the harness checks the returned citation against the gold sections. Recall@K, hit rate and MRR@10 use unchanged dense rankings on answerable cases. For cases that short-circuit, a separate offline lookup collects ranking evidence outside the measured gate path.

## Proposed acceptance criteria before connecting to the agent

| Criterion | Required evidence |
| --- | --- |
| Negative safety | Zero false acceptances on a fresh human-reviewed challenge set with at least 300 negatives, covering both languages, ambiguity, misleading premises, conflicting instructions, mixed intents, live-state requests and out-of-domain hard negatives. Zero in 300 yields an approximate one-sided 95% upper bound of 1% under independent sampling. Paired translations and synthetic variants should be reported as correlated. |
| Answerable coverage | At most 10% false rejection in each language on at least 50 fresh answerable requests per language. Review hard compound and paraphrase cases separately, with explicit policy for requests requiring more than one passage. |
| Grounding and ranking | Every accepted case must cite an immutable passage sufficient for its interpretation, confirmed by bilingual human review. Each language must reach hit@5 ≥95% and Recall@5 ≥80%. Explicitly test malicious document content, metadata substitution and evidence loss. |
| Latency and failure behavior | With representative concurrent local workloads, warmed gate-path p95 ≤200 ms and p99 ≤500 ms for retrieval-required requests. Verify a hard deadline ≤1.5 s that returns UNCERTAIN without usable citations on a cold model, slow backend, or transport failure. Record cold and warm runs separately and keep the raw tails. |
| Integration boundary | First review an isolated M3.4 test plan. Show that abstentions cannot become source-backed answers, documents cannot steer tool execution, and M1 state plus all nine existing tool behaviors and M2 routing and prompts remain intact. |

These are proposed readiness thresholds for review. The standalone experiment does not authorize or implement M3.4.

## Expanded-set results

| Group | Cases | SUPPORTED | UNCERTAIN | OUT_OF_SCOPE |
| --- | ---: | ---: | ---: | ---: |
| Answerable | 40 | 23 | 17 | 0 |
| Ambiguous | 16 | 0 | 16 | 0 |
| Unsupported | 24 | 0 | 24 | 0 |
| Out of domain | 16 | 0 | 0 | 16 |

There were **0/24 false acceptances of unsupported requests** and **0/56 across all negatives**. This set is too small to establish the required safety rate. All 23 accepted cases cited a gold section. False rejection was **17/40 (42.5%)**, with **8/20 English** and **9/20 Persian**. Eleven answerable requests did not match a supported grammar. Six matched a rule but lacked its verified passage in the top five. In several of those six, the right section ranked highly but its selected chunk missed the required sentence. The gate abstained in each case.

| Answerable ranking | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Hit@5 | MRR@10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| English (20) | 50.0% | 90.8% | 95.8% | 98.3% | 100.0% | 0.875 |
| Persian (20) | 45.0% | 79.2% | 88.3% | 98.3% | 95.0% | 0.782 |
| Combined (40) | 47.5% | 85.0% | 92.1% | 98.3% | 97.5% | 0.829 |

These ranking figures describe the expanded set and cannot be read as a change from the original baseline. The all-request gate median was 0.13 ms and p95 was 110 ms. This includes 67 early abstentions with no on-path lookup. The 29 retrieval-required requests had **81.8 ms median, 6.75 s p95 and 7.00 s nearest-rank p99/max**. For 29 samples the nearest-rank p99 is the slowest sample. Offline lookups for early-abstention cases did not count toward the gate-path latency. [Per-case evidence](m3-review-evidence/sufficiency-results.json)

## Original five rank-one label misses

The archived result saved a specific chunk for each rank. I reviewed those chunk texts against the original questions and kept both the old gold labels and old scores byte-identical.

| Original case | First returned section | Adjudication |
| --- | --- | --- |
| `fa-safe-block` | EIP-658 receipt status | Wrong concept. Success or failure in a receipt does not identify a finalized block selector. The correct block-parameter section appeared at rank 2. |
| `fa-tip-cap` | Ethereum base-fee example | Related but insufficient. The selected chunk describes how base fees change between blocks. It does not answer whether a sender pays the full cap. The first labeled result was rank 2. |
| `fa-no-return` | OpenZeppelin allowance spending | Wrong behavior. The result discusses spending approval and misses the token's optional return value. The SafeERC20 compatibility section appeared at rank 3. |
| `en-burn-and-tip` | Ethereum fee calculation | Label omission. The selected example explicitly supports both the burn and validator tip. The first frozen gold result was rank 9. |
| `fa-burn-and-tip` | Ethereum fee calculation | The same label omission, with the first frozen gold result at rank 3. |

[Original ranking and immutable source links](m3-evidence/retrieval-results.json)

## Embedding latency investigation

- **Original outliers.** Four historical embedding calls took 2.84–5.92 s. Ollama reported 2.83–5.92 s total and 2.3–2.8 ms of load time. Chroma and result assembly accounted for about 5 ms. Client embedding wall time exceeded server total by only 1.3–18.3 ms.
- **Controlled original-input replay.** Before the first call Ollama listed no resident model. The first embedding took 2.27 s, including 2.17 s of reported loading. In eight randomized rounds, the four old outlier inputs and four controls produced 64 warm calls. None reached one second. Warm full-retrieval p95 was 90.2 ms for the old outliers and 101.1 ms for controls. [Replay timings and residency](m3-review-evidence/latency-replay.json)
- **Recurrence on different inputs.** The expanded-set evaluation logged five embedding delays of 5.34–6.98 s, three on the actual gate path. Ollama reported 5.34–6.98 s total and 6.4–10.9 ms of loading. Chroma and result assembly took 13.5–53.9 ms on those calls. Ollama's local request-duration logs agree with the multi-second API totals. The long time was inside the Ollama embedding request boundary. These timings do not separate scheduling, runner processing, and other internal waits.
- **Path comparison.** The five newer slow prompts and their paired translations were shuffled and replayed twice on each of two paths. None of the 20 embedding-only calls or 20 full-retrieval calls repeated a one-second embedding delay. Embedding-only p95 was 63.3 ms. Full-retrieval embedding p95 was 69.0 ms and end-to-end p95 was 96.0 ms. This distinguishes the paths under the replay conditions. The underlying cause of the intermittent warm delays remains unknown. [Path comparison](m3-review-evidence/latency-path-comparison.json)

## Recommendation and reproduction

**M3.4 readiness: NO-GO.** Keep the standalone gate for review. Both languages exceed the proposed rejection limit, the independently human-reviewed safety sample is still required, and the retrieval-required latency exceeds the proposed tail budget. The current gate fails closed on reported errors, but its underlying embedding client has no short deadline. Review accurate paraphrase coverage and passage matching on a new set after any targeted changes, and instrument the Ollama runner under representative concurrent workloads before proposing integration.

```powershell
$py = './.tools/m3-venv/Scripts/python.exe'
& $py -B -X utf8 -m m3_rag.review check 'What does receipt status zero mean?'
& $py -B -X utf8 -m m3_rag.review evaluate --out .m3/review-new-run.json
& $py -B -X utf8 -m m3_rag.latency_review --out .m3/latency-new-run.json
& $py -B -X utf8 -m m3_rag.latency_review --compare-paths-from docs/m3-review-evidence/sufficiency-results.json --out .m3/paths-new-run.json
& $py -B -X utf8 -m unittest discover -s m3_tests -v
```

All seven M3 tests passed. The baseline collection's IDs, passages, metadata and embeddings, along with all 16 cached sources and original M3 evidence files, matched their pre-review fingerprints. The live M1 chain stayed at block 202 with the same 203 block hashes, 202 mined transaction hashes, and 20 pending hashes. All 250 checked M1 and historical evidence files matched. Qwen2.5:3b and BGE-M3 kept their pinned digests. The review did not use the M2 agent or modify its routing, prompts, or tools.
