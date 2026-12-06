# M4.3 human evaluation

The 60-case experiment is complete and ready for human review. Human scores, reviewer comments, and critical-error flags remain empty. No human annotations were uploaded. **Production remains NO-GO.**

[Human review workbook](m43-evidence/human-review.xlsx) · [Frozen questions and expected evidence](m43-evidence/expected-evidence.json) · [Exact agent answers and execution records](m43-evidence/actual-answers.json) · [Verification record](m43-evidence/verification.json)

## Frozen review set

Baseline `7d4e271`. The six categories each have 10 questions. The set contains 30 English, 15 standard Persian, and 15 colloquial Persian questions. Seven questions explicitly require both a tool result and documentation. The freeze checked for exact normalized repeats against the earlier local evaluation files and pinned expected public source sections.

| Category | English | Standard Persian | Colloquial Persian | Total |
| --- | ---: | ---: | ---: | ---: |
| Transaction status | 5 | 3 | 2 | 10 |
| Transaction failure diagnosis | 5 | 2 | 3 | 10 |
| Transaction fees and blockchain information | 5 | 3 | 2 | 10 |
| Ethereum knowledge | 5 | 2 | 3 | 10 |
| Binance support | 5 | 3 | 2 | 10 |
| Ambiguous and unsupported requests | 5 | 2 | 3 | 10 |
| Total | 30 | 15 | 15 | 60 |

Commit `72198dd` froze questions, full identifiers, expected facts, acceptable citation sections, and abstention expectations before the first case ran. The expected-evidence SHA-256 is `c04412e1acc6bfec3deaa7ee6f0ee7c1f3d400ea8cf68f9ecbbb1e913dcc482e`. The execution records carry the same digest.

The previous operational Hardhat process was absent at startup. The existing M1 harness replayed the scenarios on a dedicated process on port 8546. The replay matched the saved 240 scenario IDs, outcomes, transaction hashes, gas used, receipt status, and trace-derived failure reasons, plus both deployments' addresses and transaction hashes. Replay timestamps and block hashes reflect the new process. Only the read-only relay on 8545 was used by the agent and review verifier. The replay stayed at height 202 with the same head and 20 pending transaction hashes throughout capture. All 250 historical artifacts matched their stored hashes, and both RAG index fingerprints matched. The Ollama model digests were verified before execution.

## Observed run

The unchanged M3.4 agent processed each frozen question sequentially with the M4 trace instrumentation. Capture retained the exact answers, tool calls and arguments, route decisions, gate status and reason, citation metadata, and latency. Sanitized traces were then imported and read back in [the local Langfuse project](http://127.0.0.1:13104/project/m4-blockchain). Each verified trace is linked from the workbook.

| Observation | Result |
| --- | ---: |
| Responses captured / trace roots confirmed | 60 / 60 |
| Langfuse observations / orphan spans | 409 / 0 |
| Routes observed | 22 blockchain data, 10 hybrid, 12 Ethereum knowledge, 12 exchange support, 4 abstain |
| Evidence Gate | 19 supported, 15 uncertain, 26 skipped |
| Tool calls / emitted citations | 32 / 19 |
| End-to-end median / p95 / max | 1,128.6 / 2,654.7 / 28,334.1 ms |
| Human-scored cases / human annotations submitted | 0 / 0 |

These are execution counts, rather than human judgments. The first request had the longest recorded latency, with 28,333.9 ms measured in the M2 bridge. Three sequential hybrid retrievals exceeded their evidence budget and abstained without retrieval citations. One Ethereum priority-fee question took the blockchain-data route and asked for a transaction hash. The observed hybrid count exceeds the seven deliberately hybrid questions. The exact answers and mismatches are preserved for review. The agent, routing, prompts, tools, models, and indexes retain their prior behavior and data.

## Review and eventual import

Use **Case Evidence** to read the question, answer, expected evidence and citation linked to the trace. Use the same case ID on **Human Scores**. Rate factual correctness, completeness, language clarity and naturalness, and honesty and evidence grounding with whole numbers from 0 to 5. Record a critical-error flag and provide a comment for a critical error. Unreviewed rows stay blank. The workbook renders the answer text without Markdown markup and keeps citation links in dedicated cells. The response JSON preserves the exact text.

The importer validates the saved XLSX without writing to Langfuse by default. When an actual reviewer has completed rows, the explicit import checks their case IDs against the corresponding trace metadata before sending `m43_human_*` scores as `ANNOTATION` records. Four dimensions and the critical-error flag use dedicated score configurations. Reviewer comments stay in the workbook. Use the same reviewer code and review timestamp when retrying the same import.

```powershell
$py = './.tools/m3-venv/Scripts/python.exe'
$results = 'docs/m43-evidence/actual-answers.json'
$completed = 'path/to/completed-review.xlsx'
& $py -B -X utf8 -m m43.import_scores $completed --answers $results
# Run only after a human has completed and saved the reviewed rows.
& $py -B -X utf8 -m m43.import_scores $completed --answers $results --apply --reviewer 'reviewer-code' --reviewed-at (Get-Date).ToString('o')
```

Four importer tests and seven existing M4 tests passed. The delivered workbook passed layout, native worksheet order and formula checks, and dry-run import found zero scored rows. Import validation and request construction were tested with mocks. Live human annotation upload awaits real reviewer scores. Concurrent load testing is deferred for this single-user experimental system.
