# M5 local product interface

Ledger Desk connects a bilingual customer chat and an authenticated admin dashboard to the existing experimental agent. The implementation is based on `26c84ab`. Both panels are ready for local product testing. **Production remains NO-GO.**

- [Customer chat](http://127.0.0.1:13005/)
- [Admin dashboard](http://127.0.0.1:13005/admin)
- [Existing Langfuse project](http://127.0.0.1:13104/project/m4-blockchain)

## Start the application on Windows

The verified environment uses Python 3.13.2 in the existing M3 virtual environment, Node.js 24.19.0, npm 12.0.2, `uv`, and Docker Desktop. The app expects the pinned Ollama models, the existing Ethereum and Binance ChromaDB indexes, and the protected read-only Hardhat endpoint on port 8545. The commands below describe the original M5 setup. Follow the [M7.1 startup](../README.md#restore-and-run-m71-on-windows) and [fixture and archive restore](MIGRATION.md#recreate-the-m1-live-fixture-safely) for the current agent. Start the existing [M4 Langfuse stack](M4_EVALUATION_OBSERVABILITY.md) on port 13104 if it is stopped.

From the project root, create the M5 settings, start the dedicated product database, and launch the API. The Python overlay keeps the FastAPI and PostgreSQL packages out of the frozen agent environment.

```powershell
$m5Python = './.tools/m3-venv/Scripts/python.exe'
& $m5Python -B -X utf8 -m m5.config
docker compose --env-file .m5/.env -f m5/compose.yml up -d --wait
uv pip install --target .m5/python --no-deps -r m5/requirements.txt
$env:PYTHONPATH = (Resolve-Path .m5/python).Path
& $m5Python -B -X utf8 -m m5.knowledge
& $m5Python -B -X utf8 -m uvicorn m5.api:app --host 127.0.0.1 --port 18085
```

`m5.knowledge` prepares the pinned ERC-721 and wallet-transfer sources and seals a separate product index under `.m5/ethereum-knowledge`. The source fetch is a setup step. If these artifacts are missing or invalid at runtime, M5 can still use the original Ethereum and Binance knowledge. [Product-testing investigation and verification](M5_PRODUCT_TESTING.md)

In a second terminal at the repository root, build and start the frontend.

```powershell
Set-Location m5/web
$env:NEXT_TELEMETRY_DISABLED = '1'
npm.cmd ci --no-audit --no-fund --registry https://registry.npmjs.org
npm.cmd run build
npm.cmd run start
```

Sign in at `/admin` with `M5_ADMIN_USERNAME` and `M5_ADMIN_PASSWORD` from the generated `.m5/.env` file. Fresh setups use the username `admin` and a generated password. Keep the settings file with the local PostgreSQL volume across restarts. The same-origin web proxy serves `/api` from FastAPI. PostgreSQL listens on `127.0.0.1:15435` in its own Compose project and volume. The existing CLI remains available from the project root.

```powershell
& ./.tools/m3-venv/Scripts/python.exe -B -X utf8 -m m34_integration --experimental-rag --json 'Show information for block 5 on the local Hardhat chain.'
```

## Customer and admin workflows

Customer chat supports English, Persian, RTL, and light and dark modes. PostgreSQL retains the question, actual answer, typed evidence, citations, response status, latency, and trace ID. The browser cookie selects the customer's conversation history. Each message reaches the agent independently. Include the relevant block, transaction, or account context in each question.

Both panels serve the Vazirmatn variable font locally from the pinned frontend package. [Vazirmatn upstream](https://github.com/rastikerdar/vazirmatn/tree/v33.003)

The chat labels verified local-chain observations separately from public Ethereum or Binance documentation. The Evidence Gate supplies documentation citations when the underlying agent returns supported passages. The agent has no access to private Binance accounts, ticket status, or exchange-internal transfer records. The API processes one request at a time and persists explicit busy, timeout, clarification, and error states. The product deadline is 60 seconds. The existing retrieval deadline applies inside the agent, and a late answer cannot replace a product timeout.

| Admin section | Data and actions |
| --- | --- |
| Overview | PostgreSQL request totals, UTC daily volume, median and p95 latency, errors and abstentions. Frozen M4 metrics show their individual denominators. |
| Conversations | Search text or filter by status. Inspect the complete saved messages, routing, tool names, citations, and trace links. |
| Observability | Read native Langfuse API results and open their parent-child execution tree. Inspect routing, Python tools, Qwen, embeddings, ChromaDB, Evidence Gate, rendering, errors, and token counts when reported. Link to the original trace. |
| Evaluation | Read the frozen M4 results and 60 M4.3 cases alongside expected evidence and recorded answers. Reviewers enter four scores from 0 to 5, a critical-error flag, and optional comments. A flagged critical error requires an explanation. |
| System Health | Probe FastAPI, PostgreSQL, Ollama model digests, both ChromaDB collections, the protected Hardhat RPC, and Langfuse. |

The admin session uses a signed HTTP-only cookie and protects the data endpoints. The API uses the existing M4 trace sanitizer and background exporter. Raw customer transcripts are stored in the dedicated product database. Langfuse credentials and annotation transport stay in the Python backend.

Review scores start empty, and submission saves them in the product database before sending five `m43_human_*` annotations to the matching Langfuse trace. Comments stay in PostgreSQL. If synchronization fails, the saved review stays pending for the operator to retry. Repeat submissions reuse the original annotation IDs for that case. The interface supports one local reviewer record per case.

## Verification

| Check | Observed result |
| --- | --- |
| Browser chat | English Ethereum answer, English hybrid block 5 and Ethereum documentation, colloquial Persian Binance memo guidance in mobile RTL dark mode, conversation persistence after reload, and a real request for a missing transaction hash. |
| Browser admin | Authentication, Overview, conversation search and filter, nested hybrid trace, frozen evaluation data, blank review scores, and service health. Persian mode mirrors dashboard layout and preserves the direction of recorded text and technical fields. |
| Product data | Ten saved smoke requests and ten conversations at final readback. Ten measured responses produced a median of 672 ms and a p95 of 1,664 ms. These are local integration samples. |
| Isolated annotation | Five unique `ANNOTATION` scores verified in Langfuse on one synthetic trace. Retrying the same submission kept the count at five. The test uses database `product_verification`, environment `m5-isolated-test`, and `m5_test_human_*` names. All 60 genuine cases still have empty human scores. |
| Service outage | Stopping the dedicated M5 PostgreSQL service produced HTTP 503 and visible outage states in both panels. Restart restored access to all nine requests present at the time. A deterministic test verified that a product timeout discards late answers. |
| Preserved evidence | All 250 checked historical artifacts matched their hashes. The Hardhat head matched the frozen M4.3 anchor at block 202 with 20 pending transactions. Langfuse readback confirmed 48 M4 case traces and 275 scores, plus 60 M4.3 trace roots and 409 observations. |
| Automated checks | Frontend type check and production build succeeded. All 68 Python tests passed across the M2, M3, M4, M4.3, and M5 suites. |

The existing CLI returned verified block 5 evidence through `get_block`. Two standalone CLI documentation probes reached the existing retrieval deadline and returned `UNCERTAIN` with zero citations. The persistent product agent supplied verified documentation on the browser probes listed above.

The [verification record](m5-evidence/verification.json) includes the observed service probes, trace identifiers, latency samples, and score readback. The screenshots use local smoke traffic.

- [English hybrid chat](m5-evidence/chat-hybrid.png)
- [Persian mobile chat](m5-evidence/chat-persian-mobile.png)
- [Admin overview](m5-evidence/admin-overview.png)
- [Admin trace tree](m5-evidence/admin-observability.png)
- [Human review form](m5-evidence/admin-human-review.png)
- [Persian admin dashboard](m5-evidence/admin-persian.png)

With the M5 environment active, rerun the deterministic product tests and synthetic annotation probe as needed.

```powershell
& ./.tools/m3-venv/Scripts/python.exe -B -X utf8 -m unittest discover -s m5/tests -q
& ./.tools/m3-venv/Scripts/python.exe -B -X utf8 -m m5.verify_annotation
```

Human review begins with product testing. Concurrent load testing is deferred. M5 inherits the experimental agent's single-turn behavior and the open readiness criteria in the [M3.4 experiment report](M34_EXPERIMENT.md).
