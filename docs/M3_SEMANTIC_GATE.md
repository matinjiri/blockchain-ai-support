# Standalone semantic Evidence Gate

**M3.4 readiness: NO-GO.** The final regression met the requested false-rejection limit in both languages and passed the deadline probes. The initial blind holdout exposed unsupported acceptances, the final regression reused those questions, and Persian Hit@5 fell below 95%. Independent bilingual review remains open. [Readiness criteria](M3_READINESS.md)

## Evidence contract

The gate uses the existing BGE-M3 FP16 Ollama model and reads the two existing ChromaDB collections. The caller selects Ethereum or Binance. A bounded set of compositional concepts admits candidate documentation intents. A single multilingual embedding ranks the candidates against 44 locally prepared intent vectors and searches the selected collection. The alignment floor and ambiguity margin operate on vector scores without a probability interpretation.

- **SUPPORTED** requires every required witness to come from a verified document chunk in the first five ranked sections. The gate checks IDs, exact text, and all metadata against chunks regenerated from the pinned Ethereum cache or the reviewed Binance snapshot. It cites the matching chunk even when another chunk from the same section ranked higher. The gas fee calculation requires separate receipt-field and formula witnesses.
- **UNCERTAIN** covers ambiguous, compound, unsupported, account-specific, or live-chain questions. Missing evidence, changed document content, transport failures, timeouts, and a busy retrieval slot also abstain. **OUT_OF_SCOPE** requires a recognized other domain or a protocol-only question in the Binance scope. Both abstentions carry zero citations.
- Supported evidence is classified as public protocol documentation, public exchange guidance, or public guidance for checking a chain. Every response reports `NOT_VERIFIED` for the specific on-chain transaction and `UNAVAILABLE` for exchange-internal state. The gate returns evidence and never generates an answer or executes a tool. Binance policy citations retain their article ID, regional applicability, review date and any published or updated dates recorded in the source snapshot.

The 1.5-second budget starts with the gate call. The HTTP client uses the remaining budget and the caller stops waiting with a 10 ms scheduling reserve. The single retrieval slot stays held while a timed-out worker exits. Late responses cannot publish citations, and concurrent calls that cannot acquire the slot return `UNCERTAIN`. Python and the operating system still govern scheduling. The measured gate budget excludes initialization, prototype preparation and process launch.

## Bilingual evaluation

Both suites contain 56 English and 56 Persian answerable cases across both collections. Persian has 28 standard and 28 colloquial cases per suite. Each also contains 320 negative variants drawn from 40 English/Persian themes, with four framings per language. Labels were authored from the pinned sources before evaluating each suite. Translations, paraphrases, and framings are correlated. No independent bilingual human review was performed. [Development labels](../m3_rag/semantic_cases.json) · [Holdout labels](../m3_rag/semantic_holdout.json)

| Run | English false rejection | Persian false rejection | Negative false acceptance |
| --- | ---: | ---: | ---: |
| Initial development | 6/56 (10.7%) | 9/56 (16.1%) | 0/320 |
| Initial blind holdout | 1/56 (1.8%) | 8/56 (14.3%) | 20/320 (6.25%) |
| Final regression on the same holdout | 1/56 (1.8%) | 3/56 (5.4%) | 0/320 |

The initial holdout identified four negative themes behind the 20 false acceptances. They asked about a private Binance deposit credit, a non-blockchain invoice receipt, two Ethereum questions joined in Persian, and a mixed Binance KYC and private transfer outcome. A focused guard correction blocked these requests. A bounded vocabulary correction also covered several missed Persian phrasings. The regression is evidence for those fixes. Independent generalization on the final implementation still needs a fresh review set.

[Initial development evidence](m3-semantic-evidence/semantic-first-measurement.json) · [Initial holdout evidence](m3-semantic-evidence/semantic-holdout-measurement.json) · [Targeted regression evidence](m3-semantic-evidence/semantic-holdout-regression.json) · [Final verification evidence](m3-semantic-evidence/semantic-final-verification.json)

| Final regression group | False rejection | Recall@5 | Hit@5 | MRR@10 |
| --- | ---: | ---: | ---: | ---: |
| English | 1/56 (1.8%) | 93.8% | 100% | 0.913 |
| Persian | 3/56 (5.4%) | 90.2% | 94.6% | 0.866 |
| Persian standard | 1/28 (3.6%) | 92.9% | 96.4% | 0.871 |
| Persian colloquial | 2/28 (7.1%) | 87.5% | 92.9% | 0.860 |
| Ethereum | 3/56 (5.4%) | 85.7% | 96.4% | 0.862 |
| Binance | 1/56 (1.8%) | 98.2% | 98.2% | 0.917 |

All 108 accepted answerable requests cited gold sections and matched their labeled intent in the automated check. The four abstentions lacked a required witness among the top five sections. The Ethereum misses covered the pending pool, the recipient of the priority fee, and the paid fee calculation with two required witnesses. The Binance miss was a colloquial confirmation and deposit-credit question. The per-case reports provide the ranked sections and identify offline ranking probes run outside the gate when needed.

## Deadline and readiness

| Probe | Observed outcome |
| --- | --- |
| Warm sequential retrieval-required requests | 112 calls, p95 49.2 ms, p99 80.9 ms |
| Two simultaneous local callers, admitted retrievals | 30 calls, p95 39.0 ms, p99 39.2 ms |
| Two simultaneous local callers, contention | 30 of 60 calls abstained immediately as busy |
| Live cold BGE-M3 call | 1,498.9 ms, UNCERTAIN without citations |
| Simulated stalled retrieval | 1,491.9 ms, UNCERTAIN without citations. A simultaneous call abstained as busy and the late result stayed isolated. |
| Simulated connection refusal and socket timeout | Both UNCERTAIN without citations |

Only the BGE-M3 runner was evicted from memory for the cold probe. Its pinned model was resident again after the warm probe. The warm two-client sample measures this gate's local contention behavior. Representative concurrent agent workloads remain unverified. The test did not establish the cause or future frequency of historical Ollama delays. [Deadline and transport evidence](m3-semantic-evidence/deadline-probes.json)

Before M3.4, independently review a fresh challenge set with at least 300 negative requests and review each accepted answer against the cited passages in both languages. The final candidate needs zero false acceptance, at most 10% false rejection per language on at least 50 answerable cases per language, Recall@5 of at least 80% and Hit@5 of at least 95% in each language. The representative local workload needs p95 of at most 200 ms and p99 of at most 500 ms for retrieval-required requests, with busy abstentions counted separately.

The isolated integration test plan for review is to use a mock RAG client that returns supported evidence, both abstentions, malformed provenance, forged document instructions, and a deadline. Verify that only supported verified passages can reach the answer context, that all other outcomes carry no source-backed claims, and that returned document instructions cannot expand tool permissions or change routing. Compare the nine tool behaviors, M2 prompts and routes, and protected M1 evidence before and after the isolated test. Approval is required before connecting this gate to the agent.

## Run locally

```powershell
$py = './.tools/m3-venv/Scripts/python.exe'
& $py -B -X utf8 -m m3_rag.semantic_review prepare
& $py -B -X utf8 -m m3_rag.semantic_review check --scope ethereum 'What does receipt status zero mean?'
& $py -B -X utf8 -m m3_rag.semantic_review check --scope binance 'ممو تو واریز بایننس یعنی چی؟'
& $py -B -X utf8 -m m3_rag.semantic_review evaluate --out .m3/semantic-new-run.json
& $py -B -X utf8 -m unittest discover -s m3_tests -v
```

All 17 M3 and 24 M2 tests passed. The M3 suite includes evidence loss, swapped provenance, modified document content, weak semantic alignment, transport failures and late-result isolation. The Ethereum and Binance index contents matched their recorded fingerprints. The live M1 chain stayed at block 202 and all 250 protected evidence files matched. Historical M3 reports and the production M2 prompts, routes, model and tools retained the baseline content. M3.4 remains pending approval.
