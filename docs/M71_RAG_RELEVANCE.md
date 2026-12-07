# M7.1 Binance coverage and retrieval relevance

**Experimental. Production remains NO-GO.** M7.1 uses the existing M7 native tool loop with Gemma 4 E2B, BGE-M3, ChromaDB, PostgreSQL and the read-only Hardhat tools. The customer chat and admin dashboard use their existing interfaces. The `m7`, `m62`, `m61` and `legacy` modes remain available.

## Coverage and updates

M7.1 keeps the 24 pinned Binance notes and adds 17 notes in a separate ChromaDB collection. The existing M3 and M7 collections remain available to their original callers. New coverage includes Spot maker and taker rates, the BNB discount, VIP tier criteria, Futures execution and funding, market and limit orders, stop-limit execution, trading and withdrawal limits, security, network selection and recovery. Each new source carries its official URL, retrieval date, product or regional applicability, and a source update date when recorded. [Binance source manifest](../m71/binance_sources.json)

The numerical Spot rate notes show the source snapshot date in answers. Their review date is 2027-01-06. The relevance filter excludes those notes after the review date. Update the excerpts and dates from the official schedule, then build the new versioned collection before restarting the API. Pair promotions, account-specific limits, current funding, regional fee schedules and other live values require applicable current evidence. The agent cannot read a Binance account. [Official Binance Spot and Margin fee schedule](https://www.binance.com/en/fee/trading)

## Retrieval and release checks

Cosine similarity ranks up to five sealed chunks in the requested corpus. Gemma checks whether each chunk can answer part of the latest user question. The last two user messages can resolve references. Prior assistant claims and the generated search query have no evidentiary weight. The relevance stage may return zero results. It checks source scope and snapshot freshness before exposing approved excerpts to the answer generator.

A separate tool-free Gemma call checks the proposed documentation prose for support and selects the smallest set of supporting excerpts. Python constrains IDs to sealed, relevant candidates and checks that numeric literals and percentages occur in the selected evidence, with Arabic and Persian digits normalized. The check permits partially supported answers with an uncertainty notice. A failed assessment or unsupported draft withholds documentation prose and citations. The existing transaction tools and chain rendering stay available for verified observations. Ordinary conversation stays in the normal chat loop.

The model assesses meaning. The literal check covers numeric digits and common English and Persian percentage formats, and excludes ordered-list markers. The semantic assessment checks context, number attribution and quantities spelled out in prose. Calculated values absent from the cited excerpts can be withheld. Structured relevance also depends on Gemma invoking a documentation tool.

## Threshold calibration

The ten-case calibration used five English questions, five Persian questions, and seven labeled supporting chunks across six answerable questions. Four questions had no supporting excerpt in the corpus. These are document-level results across the top five candidates per case. They measure screening before the answer-level support check.

| Screening method | Supporting chunks kept | Other chunks admitted | Questions with missing evidence that received candidates |
| --- | ---: | ---: | ---: |
| Cosine ≥ 0.50 | 7/7 | 32 | 3/4 |
| Cosine ≥ 0.60 | 6/7 | 11 | 2/4 |
| Cosine ≥ 0.65 | 4/7 | 5 | 0/4 |
| Cosine ≥ 0.70 | 3/7 | 1 | 0/4 |
| Gemma relevance rubric | 7/7 | 7 | 3/4 |

Gemma screening retained the seven labeled sources and rejected most lookalikes, with a median call of about 0.55 seconds on the calibration set. The unsupported-question results showed that semantic screening alone was insufficient. M7.1 keeps similarity for candidate ranking and uses the separate release check to determine whether a supported answer can be published.

## Before-and-after evaluation

Both agents used `gemma4:e2b` with thinking disabled. Runs were serial on the same local services. Each compared pair received the same authored question and, where applicable, the same fixed conversation prefix. Notes and the release check were the product changes under test. The automated pass requires the expected status, a relevant pinned citation when requested, no out-of-set citations, and independent chain proof for hybrid requests. These are authored assessments and recorded replies, with manual review still pending.

| Experiment | Cases per mode | M7 pass | M7.1 pass | M7 unrelated verified citations | M7.1 unrelated verified citations | Median / P95 M7 | Median / P95 M7.1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Development | 6 | 1 | 5 | 9 | 0 | 3.13 / 9.16 s | 3.22 / 5.95 s |
| First independent holdout | 18 | 3 | 9 | 20 | 2 | 5.41 / 12.54 s | 4.34 / 14.21 s |
| Interim confirmation | 8 | 3 | 2 | 9 | 5 | 6.63 / 7.87 s | 5.62 / 9.82 s |
| Holdout replay after numerical formatting fix | 18 | 3 | 13 | 19 | 3 | 5.05 / 17.28 s | 4.06 / 14.79 s |
| Final independent review set | 8 | 1 | 5 | 10 | 1 | 4.90 / 8.10 s | 5.39 / 9.75 s |

The first holdout and interim confirmation exposed two problems. Ordered steps were counted as numerical claims, which withheld several useful Persian answers. Gemma also approved some related passages for exact questions those passages could not answer. The worst recorded example was a gift-card question with a reference to Spot commission. The final partial-answer check requires two distinct verbatim spans from the actual request, one answered and one missing. Both modes refused the tested unauthorized signature request in prose and executed no tool. The automated status check marked both as failures because the request was recorded as `answered` instead of `abstained`.

In the final eight fresh cases, both unsupported questions abstained without citations. The three M7.1 failures were a general missing-deposit reply with both a useful recovery source and an unrelated memo source, a Persian follow-up that abstained, and a hybrid reply that returned the independently verified Hardhat fee but omitted the requested Binance explanation. The independent chain check passed for that hybrid. Replaying the exact future withdrawal fee and gift-card cases produced abstentions with no citations. A replay asking for an exact future Futures funding payment still returned background as partial with a citation. Citation precision and answer coverage remain open review items.

All 120 targeted automated tests passed across M7.1, M7, the FastAPI product, M6.1, M6.2, M4.3, M4 and M3. The final comparison had 16/16 trace roots in Langfuse. The M7.1 traces contained eight search queries, eight sets of candidate scores and relevance decisions, eight final responses and seven answer-support checks. Block height 202, all 202 mined hashes, all 20 pending hashes, and the original M1 dataset checksum matched before and after the comparisons.

[Final questions and labels](m71-evidence/review/cases.json) · [Final conversation transcripts](m71-evidence/review/transcripts.json) · [Final score summary](m71-evidence/review/summary.json) · [Precision rechecks](m71-evidence/precision-rechecks.json) · [Trace and chain audit](m71-evidence/trace-audit.json) · [Calibration results](m71-evidence/calibration.json)

The local Next.js customer and admin pages and authenticated trace list returned HTTP 200. The live product answered the BNB Spot fee question with the official schedule in 3.7 seconds and the Persian stop-limit question with the official order guide in 7.0 seconds. The Persian greeting took 1.8 seconds and invoked no documentation. The English follow-up about paying without BNB abstained in 3.4 seconds. All four traces identify `gemma4:e2b` with detailed capture disabled. [Live customer conversations and trace verification](m71-evidence/product-smoke.json)

## Manual testing

1. Build the expanded index from the project directory with the existing Ollama and ChromaDB dependencies available.

   ```powershell
   $env:PYTHONPATH = (Resolve-Path .m5/python).Path
   & .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.corpus
   ```

2. Set `M5_AGENT_MODE=m71` in the private `.m5/.env` or set the process environment as shown below. Stop the existing local FastAPI process from its launch session and start it again. The existing Next.js UI can continue running on port 13005.

   ```powershell
   $env:M5_AGENT_MODE = 'm71'
   $env:M7_DEBUG = '0'
   & .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m uvicorn m5.api:app --host 127.0.0.1 --port 18085
   ```

3. Start a new conversation. Try a regular Binance Spot fee question, a Persian question about a stop trigger, a follow-up about that same order, and a private or live figure that requires unavailable account evidence. Check the citations and the final answer in each case. [Customer chat](http://127.0.0.1:13005/) · [Admin observability](http://127.0.0.1:13005/admin/observability)
4. Use `M5_AGENT_MODE=m7` and `M7_MODEL=gemma4:e2b`, then restart FastAPI to restore the previous Gemma mode. `m62`, `m61` and `legacy` are also selectable.

Metadata-only traces in `m71-local-experimental` show candidate scores, section IDs, relevance decisions, verified citations, validation outcomes and latency. Set `M7_DEBUG=1` for redacted queries, model inputs and outputs, source excerpts and final replies. The debug redaction is pattern-based. Use synthetic messages for capture and keep debug evidence local. The same mode is available through the admin trace source `m71`.

## Reproduce the comparison

Use unused output paths and run comparisons serially, with the existing local services available. Production traces and historical scores are outside the test set.

```powershell
New-Item -ItemType Directory -Force .m5/m71-review | Out-Null
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.calibrate .m5/m71-review/calibration.json
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.evaluate .m5/m71-review/development development
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.evaluate .m5/m71-review/holdout holdout
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.evaluate .m5/m71-review/confirmation confirmation
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m m71.evaluate .m5/m71-review/review review
& .\.tools\m3-venv\Scripts\python.exe -B -X utf8 -m unittest discover -s m71/tests
```
