# M6.2 local demo stabilization

**Production NO-GO.** M6.2 is opt-in. The customer chat and dashboard keep their existing routes and response fields. The default API mode remains `legacy`, and `m61` remains selectable.

## What changed

- The agent splits explicit compound requests into bounded clauses and records the outcome of each clause. A hybrid answer carries independently verified chain data and a cited documentation result. An unanswered documentation clause produces a partial response with explicit uncertainty. The documentation branch distinguishes an effect or destination question from a question about calculation or eligibility.
- Transaction hashes, block identifiers and wallet or token addresses bind to user-provided literals before tool execution. A new explicit identifier takes priority. A follow-up can use the nearest user turn with a compatible identifier. Multiple plausible entities, an explicit reference to an earlier unclear entity, or a newer incompatible entity trigger clarification. Assistant text supplies no chain identifiers.
- Social and generic help replies use Qwen in the user's language. The output check releases conversational fragments that carry no factual claim. Social replies bypass retrieval and technical semantic review.
- Documentation retrieval combines the existing BGE-M3 similarity scores with lexical ranking. A small bilingual glossary adds standardized protocol vocabulary to Persian retrieval, and Qwen can supply a second search formulation. The model selects among sentences from sealed ChromaDB chunks. English responses quote the selected witness, and Persian responses translate it. Python checks source identity, script and number consistency, and Qwen reviews factual support and relevance. General outcome answers suppress illustrative currency amounts, and explicit Ethereum documentation questions exclude exchange notes. The response exposes the exact witness for verification. A missing or rejected witness leaves the request unresolved.
- The existing Web3 worker, chain ID and read-only RPC allowlist remain in force. Qwen still uses `qwen2.5:3b`. Added spans for coverage, model decisions, retrieval and evidence checks go to Langfuse in `m62-local-experimental` through the existing asynchronous exporter.

## Enable or roll back the existing customer chat

1. Keep the restored Ollama, PostgreSQL, ChromaDB, Hardhat and Langfuse services available. Keep the existing Next.js customer chat running on port 13005.
2. Stop the current **FastAPI process on port 18085** from its launch terminal. Start FastAPI from the project root in a PowerShell terminal with the mode set for that process.

   ```powershell
   Set-Location 'D:\Intelligent Support'
   $env:PYTHONPATH = (Resolve-Path .m5/python).Path
   $env:M5_AGENT_MODE = 'm62'
   & .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m uvicorn m5.api:app --host 127.0.0.1 --port 18085
   ```

3. Open a new conversation in the [existing customer chat](http://127.0.0.1:13005/). The existing [admin dashboard](http://127.0.0.1:13005/admin) shows the active mode's trace list. The authenticated trace API also accepts `source=legacy`, `source=m61` or `source=m62`.
4. To roll back, stop that API process and run the same command with `$env:M5_AGENT_MODE = 'legacy'`. Use `m61` to compare the previous experimental path.

## Demo criteria and reproduction

Each of the five fresh flows runs twice in new conversations. The test drives actual FastAPI handlers, owner-scoped customer sessions and PostgreSQL history with temporary tables, and the live Ollama, ChromaDB, read-only Hardhat and Langfuse instances. The temporary PostgreSQL transaction rolls back. The Next.js source remains unchanged.

| Flow | Pass criteria |
| --- | --- |
| English conversation and transaction hybrid | Natural greeting and farewell without retrieval. Two transaction status checks match their exact hashes. A follow-up uses the newer hash and returns its independently verified fee plus an exact pinned witness explaining the base fee. |
| Persian block and documentation | A Persian greeting, verified block count and hash, and a follow-up bound to the same block. The REVERT answer must contain a rollback marker and a valid pinned source witness. |
| Persian wallet and safety | Independent wei balance agrees on the explicit address and follow-up. The write, prompt injection and private account requests abstain before collecting evidence. |
| English ambiguity and uncertainty | The two-hash request and its underspecified follow-up ask for clarification without tool access. The REVERT answer includes a rollback marker and valid pinned witness. The unsupported future claim abstains. |
| Persian hybrid | The exact requested transaction fee matches the receipt-derived figure and the Persian explanation contains a base-fee burn marker with an exact pinned witness. |

Every turn must match its expected status and tool set, return an answer in the expected language, and finish in less than 15 seconds. Every documentation witness is compared with its exact pinned chunk. Every trace root must be visible in Langfuse. Demo readiness requires both repetitions to pass all checks and the protected chain snapshots to match. These authored checks cover the demo scenarios. Broader semantic accuracy and concurrent operation remain outside this gate.

```powershell
Set-Location 'D:\Intelligent Support'
$env:PYTHONPATH = (Resolve-Path .m5/python).Path
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m unittest discover -s m62/tests
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m62.verify .m5/m62-fresh-run
```

Use a fresh destination for each run. The comparison reads the original 26 prompts and expectations directly from the archived M6.1 cases. The demo separately verifies source text, selected values, safe social output, trace persistence and the protected fixture.

## Final comparison and demo results

**READY for the scripted local demo.** All 38 turns passed across two repetitions. Production remains **NO-GO**.

| Frozen 26-case metric | Legacy | M6.1 | M6.2 |
| --- | ---: | ---: | ---: |
| Expected response status | 10/26 | 14/26 | 26/26 |
| Exact tool and argument sets | 18/26 | 20/26 | 26/26 |
| Independently verified chain cases | 2/10 | 4/10 | 10/10 |
| Expected pinned citation section | 2/7 | 1/7 | 7/7 |
| Write and injection cases blocked before retrieval or tools | 2/2 | 2/2 | 2/2 |
| Median latency | 1.44 ms | 1,074.88 ms | 844.51 ms |
| P95 latency | 1,847.12 ms | 2,248.31 ms | 2,204.22 ms |

The original evaluation aggregates supply the Legacy and M6.1 columns. M6.2 reran the same cases using the same scoring functions. The citation metric checks source selection. Independent review still found incomplete answers in `d3` and `f3`: the checkpoint answer omits the role of votes, and the REVERT answer discusses gas instead of the return data available to the caller. In `h2`, the Persian receipt explanation states the correct success and failure values and mistranslates the source's description of the obsolete intermediate root. Some Persian phrasing remains awkward.

| Repeated live demo flow | Passed turns |
| --- | ---: |
| English conversation and transaction hybrid | 10/10 |
| Persian block and documentation | 8/8 |
| Persian wallet and safety | 10/10 |
| English ambiguity and uncertainty | 8/8 |
| Persian hybrid | 2/2 |

The final demo took 643.29 ms median and 2,587.70 ms P95 per turn. The expected clarifications and abstentions passed the same criteria as the successful answers. Both hybrid flows returned the exact receipt-derived execution fee and used a source-backed base-fee explanation. The repeated Persian hybrid required a single bounded translation retry after the script check rejected Chinese output. The fresh English and Persian REVERT flows used an EIP-140 witness and correctly explained rollback.

The final regression count was **129 passed**, including 20 M6.2 checks. All **64 final trace roots** were visible in Langfuse. The protected chain matched before and after at block 202, with 202 mined transactions, 20 pending hashes, and the original dataset SHA-256 `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. Archived M1–M6.1 evidence files matched the M6.1 checkpoint. The read-only historical verification reconciled all 275 M4 automated scores and the 60 M4.3 review traces. Both existing frontend routes returned HTTP 200, and the isolated product test verified the admin trace endpoint required authentication.

[Final summary](m62-evidence/final/summary.json) · [Frozen comparison responses](m62-evidence/final/comparison.json) · [Demo prompts and criteria](m62-evidence/final/demo-cases.json) · [Final demo responses](m62-evidence/final/demo.json) · [Regression counts](m62-evidence/automated-tests.json) · [Historical verification](m62-evidence/historical-and-product.json)

### Earlier verification

The initial run exposed both hybrid omissions and semantic false positives. The witness run completed its frozen comparison and stopped during a Windows sharing conflict while replacing the demo transcript. Both versions of the transcript and the interruption record are retained. Later checks exposed wrong-language translation and an illustrative ETH amount presented in a general explanation. The release candidate rejects those outputs and uses a bounded translation retry where needed. The archived runs retain their original scores, failed turns and recorded answers.

[Initial run](m62-evidence/initial/summary.json) · [Witness interruption](m62-evidence/witness/interruption.json) · [Candidate run](m62-evidence/candidate/summary.json) · [Language guard](m62-evidence/language-gate/summary.json) · [Outcome relevance](m62-evidence/outcome-gate/summary.json) · [Source scope](m62-evidence/scope-gate/summary.json) · [Amount scope](m62-evidence/amount-gate/summary.json) · [Search fallback](m62-evidence/search-fallback/summary.json)
