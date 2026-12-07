# Project status

## M1 Blockchain Infrastructure

**APPROVED.** Architect approval was provided in the M2 assignment following final acceptance verification. The existing M0 R&D files were preserved.

### Environment

| Item | Verified value |
| --- | --- |
| Node.js and npm | 22.14.0 and 10.9.2 |
| Hardhat and RPC-reported EDR | 3.0.15 and 0.3.8 |
| Installed and locked EDR packages | 0.12.0-next.14 for EDR and its Windows native package |
| Solidity and EVM target | 0.8.30 and Cancun bytecode on a Prague network |
| OpenZeppelin Contracts and ethers | 5.4.0 and 6.15.0 |
| Local RPC | `http://127.0.0.1:8545`, chain ID 31337 |
| Python | 3.13.2 |
| Hardware | RTX 3050 Ti Laptop GPU with 4 GB VRAM and approximately 16 GB RAM |

Ollama 0.40.19 was started and the existing qwen2.5:3b returned READY in a local smoke test. Python 3.13.2 reached Hardhat. Web3.py adapter execution remains a later milestone check.

### Architecture review

The approved written architecture governs M1. The original diagram is absent from the project workspace. State-changing tests, fixture generation, and optional rejection replay use only an owned disposable process on port 8546. Default verification reads the protected node on port 8545 through an RPC allowlist.

### Deployments

| Contract | Address | Deployment transaction |
| --- | --- | --- |
| TestToken | `0x5fbdb2315678afecb367f032d93f642f64180aa3` | `0xbda804d11caa354b0f3cb2173ce1a0a8a7554b766dfc87022001c13ba8f4ed17` |
| TransactionScenarios | `0xe7f1725e7734ce288f8367e1bb143e90bb3f0512` | `0xa6ca0cc425130748499fece8dd5012b2339c0ba587085890dd4860e9792224ab` |

### Evidence

| Outcome | Count | Verification |
| --- | ---: | --- |
| SUCCESS | 100 | Status 1 receipts, 20 each for ETH transfer, token transfer, token approval, approved token transfer, and valid input |
| FAILED | 100 | Status 0 receipts and traces. 15 each for insufficient allowance and token balance, plus 14 each for unauthorized access, invalid input, explicit revert, custom error, and out-of-gas |
| PENDING | 20 | Live pending block membership and null receipts |
| REJECTED | 20 | 10 intrinsic-gas errors and 10 insufficient-funds errors reproduced by RPC. Rejected sender nonce remained unchanged |
| NOT_FOUND and RPC_ERROR | 1 each | Separate lookup observations for an unknown hash and a malformed hash |

Dataset SHA-256 is `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. There are 240 scenario rows, two lookup observations, and two deployments. The live chain contained 202 mined transactions including the deployments. See [dataset](../output/m1-dataset.json).

### Original acceptance evidence

- [x] Hardhat starts on loopback and responds with chain ID 31337.
- [x] Both contracts compiled with Solidity 0.8.30, deployed with status 1, and returned nonempty deployed bytecode.
- [x] Automated tests passed twice with 16 passes and zero failures per run.
- [x] Independent verifier reconciled all four scenario counts against the live chain and RPC, including a scan of mined blocks and the pending block.
- [x] Dataset labels, raw RPC records, receipt status, transaction fees, and failure evidence matched live observations.
- [x] Pending transactions and rejected submissions were independently distinguished.
- [x] A fresh-node run after reinstalling from the lockfile reproduced all 240 scenario IDs, outcomes, transaction hashes, gas and nonce fields, failure evidence, and rejection details.
- [x] Direct versions and the npm dependency graph are pinned.
- [x] Windows setup and reproduction commands are in the [README](../README.md).

The Hardhat chain is ephemeral. Keep the generated node running with automining off to inspect the 20 pending transactions. Timestamps and block hashes can vary across clean runs. Trace interpretation is validated on the pinned Hardhat/EDR version.

### Final remediation verification

All seven findings are resolved. The final isolated suite recorded 34 tests passed with zero failures. Two fresh datasets independently reconciled 100 successful, 100 failed, 20 pending, and 20 rejected records per run, plus both lookup observations. Each run verified all 100 failure reasons and correlated all 20 new rejected requests. The protected node retained the original height, all 202 mined hashes, all 20 pending hashes, and the original dataset checksum.

See the [remediation report](M1_REMEDIATION_REPORT.md), [final audit and acceptance checklist](M1_FINAL_AUDIT.md), and [machine-readable evidence](../output/m1-remediation/acceptance-summary.json).

### Local operational baseline, 2026-12-05

Run `f5711dc9-fa96-47bf-84c8-5f33ca646548` is available on `http://127.0.0.1:8545` through a read-only loopback relay. The existing M1 generator populated the owned Hardhat backend on port 8546. The verifier independently confirmed chain ID 31337, height 202, 202 mined transactions including the two deployments, and 20 live pending transactions. The dataset contains 100 successful, 100 failed, 20 pending, and 20 correlated rejected scenarios, plus two lookup observations. Both contracts have deployed bytecode and successful deployment receipts.

All nine Python tools passed 984 checks against the new baseline, including 200 fee calculations, 100 trace-derived reasons, and 20 new rejection records looked up by run and request ID. The main agent passed four English and Persian smoke cases with the same Qwen2.5:3b digest. The Node and Python suites passed 34 and 24 tests respectively. The historical datasets and reports were preserved. M2 approval remains pending before M3.

[New dataset](../output/m1-local-baseline-2026-12-05/dataset.json) · [Deployment metadata](../output/m1-local-baseline-2026-12-05/deployments.json) · [Independent verification](../output/m1-local-baseline-2026-12-05/independent-verification-8545.json) · [Python tool results](../output/m1-local-baseline-2026-12-05/python-tool-verification.json) · [Agent smoke results](../output/m1-local-baseline-2026-12-05/agent-smoke.json)

## M2 AI agent core

**PAUSED WITH KNOWN LIMITATIONS.** Formal architect approval is pending. M2 delivers the English/Persian CLI, the bounded qwen2.5:3b coordinator, and nine read-only Python tools through Web3.py. The intent-driven experiment retains V3 as the measured fallback and records V4 as a limited checkpoint candidate. [M2 checkpoint](M2_CHECKPOINT.md)

- At initial implementation, 12 deterministic Python tests passed. All 240 M1 scenarios, 100 known failure reasons, 220 transaction/receipt pairs, 200 fees, and both lookup observations were verified. The Python lookup also recovered 40 correlated rejection records from the two M1 schema v2 runs.
- The initial 24 held-out cases achieved 23 correct routes, with 16/16 correct argument sets for tool requests, 12/12 correct status checks, 3/3 correct failure explanations, and zero unsupported critical claims. Median response latency was 402 ms. One status question selected the receipt tool and returned the correct status.
- The original M0 benchmark was rerun from a byte-identical copy. The protected chain and every checked M0 and M1 data file matched the baseline. Ollama and Web3.py responded locally.

See the [implementation report](M2_IMPLEMENTATION_REPORT.md), [test evidence and acceptance checklist](M2_TEST_REPORT.md), and [agent architecture](M2_AGENT_ARCHITECTURE.md). Work stopped at M2.

### Remediation verification

The original two HIGH defects passed their controlled regressions. The remediated suite passed 24 project tests, 86 isolated checks, 240 original M1 scenarios, 200 fees, and 100 live failure explanations. The 222-request fresh evaluation measured 180/184 hybrid selection, 182/184 exact binding, and 23/24 clarification. The raw-model selection rate and exact binding remain below their gates. The protected chain, original datasets, and original audit evidence were preserved. No work began on M3.

See the [remediation report](M2_REMEDIATION_REPORT.md), [final audit](M2_FINAL_AUDIT.md), and [revised architecture](M2_REVISED_ARCHITECTURE.md).

## M3 RAG knowledge base

**M3.1–M3.3 complete and awaiting review.** The standalone local BGE-M3 and ChromaDB index covers 54 sections from 16 official documents. The frozen bilingual evaluation measured 86.4% Recall@5 and 0.927 MRR@10, with 40.4 ms median and 74.3 ms p95 retrieval latency on 44 answerable queries. The [architecture, runbook, and results](M3_RAG.md) include model resource measurements, per-query evidence, incorrect retrievals, and limitations. M3.4 and agent integration remain pending review.

**M3.4 readiness review: no-go.** The standalone sufficiency gate recorded 0/56 false acceptances and 17/40 false rejections on a new bilingual set. The 29 retrieval-required requests had a 6.75 s p95, including three intermittent Ollama embedding delays. The original M3 evidence and index remain intact. See the [safety review and acceptance criteria](M3_READINESS.md).

**Binance Support corpus added.** The separate exchange collection contains 24 notes from 13 official Binance Support articles. The 80-case bilingual evaluation measured 100% Recall@5 and 0.965 MRR@10 on answerable cases. The gate accepted 0/40 negatives and abstained on 12/40 answerable cases. The [coverage, boundary, and evaluation](M3_BINANCE_SUPPORT.md) apply to public documentation only. M3.4 remains no-go.

**Standalone semantic Evidence Gate evaluated.** The final regression recorded 1/56 English and 3/56 Persian false rejections, with 0/320 false acceptances after correcting four failure themes from the initial blind holdout. The live cold-model deadline returned UNCERTAIN without citations in 1,498.9 ms. Persian Hit@5 was 94.6%. M3.4 remains no-go pending independent bilingual review, fresh final-candidate evaluation, and representative workload testing. [Acceptance evidence and review plan](M3_SEMANTIC_GATE.md)

**M3.4 experimental integration complete. Production remains no-go.** The opt-in wrapper routed all four request types in the ten-case live smoke run. The verified local failed-transaction hybrid carried a separate pinned Ethereum citation. A cold retrieval abstained without citations at 1,495.4 ms and four of eight concurrent requests abstained as busy. All 29 M3 and 24 M2 tests passed. The integration used the pinned collections, models, and unchanged M2 implementation while the protected M1 evidence matched before and after the run. [Experiment runbook, transcripts, and readiness gaps](M34_EXPERIMENT.md)

## M4 local evaluation and observability

**M4.1 and M4.2 complete for the local experiment. Production remains no-go.** The opt-in integration exported privacy-filtered traces to the loopback Langfuse deployment. The verified run contains 48 dataset items, 329 observations and 275 scores. Automated scoring recorded 48/48 correct routes, 18/18 exact tool argument sets and blockchain fact checks, 23/24 grounded documentation parts, 0/12 false acceptances and 1/36 false rejections. Six M4, 29 M3 and 24 M2 tests passed. Independent human review and representative workload verification remain open. [Runbook, results and dashboard screenshots](M4_EVALUATION_OBSERVABILITY.md)

**M4.3 captured and awaiting human review. Production remains no-go.** All 60 frozen questions ran sequentially and all 60 trace roots were verified in Langfuse. The workbook includes the question, answer, expected evidence, citations and four blank human scoring fields per case. The separate human-score importer passed its dry run and unit tests. Concurrent load testing is deferred. [Workbook and review instructions](M43_HUMAN_EVALUATION.md)

## M5 product interface

**M5.1–M5.3 complete and awaiting local product testing. Production remains NO-GO.** The bilingual customer chat and authenticated admin dashboard use the existing single-turn experimental agent, a dedicated PostgreSQL database, and live Langfuse reads. Browser verification covered English and Persian chat, hybrid evidence, persistence, the trace tree, and database outage recovery. The isolated review test verified five Langfuse annotations with deduplication. All 60 genuine M4.3 cases remain unscored. The protected M1 chain matched its frozen anchor, and the 250 checked historical artifacts matched their recorded hashes. [Runbook, screenshots, and verification](M5_PRODUCT_INTERFACE.md)

**M5 product testing follow-up verified locally. Production remains NO-GO.** The greeting route uses no model or retrieval. ERC-721 definitions and native ETH wallet guidance now require verified pinned citations. All 17 serial product checks matched PostgreSQL and Langfuse, including five abstentions and the three original Persian requests. [Root causes, behavior, and acceptance evidence](M5_PRODUCT_TESTING.md)

## Migration checkpoint

The December 6, 2026 checkpoint archives the M1 operational and M4.3 replay fixtures, the existing relay launcher, the evaluation trace exports, and the product-testing findings. The live chain and the two original logical index fingerprints matched their recorded evidence. PostgreSQL and Langfuse require private volume backups for full state restoration. The proposed Agent redesign is documented for review after migration. The checkpoint predates implementation. **Production remains NO-GO.** [Migration guide](MIGRATION.md) · [Checkpoint evidence](migration-evidence/checkpoint.json) · [Proposed redesign](AGENT_REDESIGN_PLAN.md)

## M6.1 experimental LLM agent

Implemented alongside the legacy agent with a reversible environment switch. The legacy implementation remains the default. The candidate uses structured Qwen tool selection, owner-bound PostgreSQL history, sealed-corpus retrieval, claim-level evidence checks, and separate Langfuse traces. **Production remains NO-GO.** Awaiting local product testing and independent human review. [Architecture, comparison, and runbook](M61_AGENT_EXPERIMENT.md)

The final serial comparison measured 4/10 exact chain cases and 1/7 expected citation targets. Both tested write and injection requests abstained before tool access. All 109 automated checks passed, both agents exported 26/26 trace roots, and the protected M1 chain and dataset matched their pre-run snapshots.

## M6.2 local demo stabilization

**Ready for the scripted local demo. Production remains NO-GO.** The opt-in mode is `M5_AGENT_MODE=m62`. The legacy agent remains the default. M6.2 matched 26/26 response statuses and tool sets, independently verified 10/10 chain cases, and matched 7/7 expected pinned citation sections on the frozen comparison. Both repetitions of all five demo flows passed, totaling 38/38 turns. All 129 regressions passed, 64/64 final traces were visible in Langfuse, and the protected Hardhat chain and M1 dataset matched their pre-run snapshots. The report records broader documentation and Persian fluency gaps. [Enablement, comparison and proof](M62_LOCAL_DEMO.md)

## M7 simplified conversational agent

**Available as a local fallback. Production remains NO-GO.** The opt-in `m7` mode uses a single native Ollama chat loop and bounded read-only tools. Metadata-only tracing is the default, and the previous modes remain selectable. M7 addressed greetings suppressed during the M6.2 manual session, with Persian fluency and technical gaps remaining. In the 20-turn comparison it independently verified 3/6 expected chain cases and returned relevant-corpus context in 2/6 documentation cases. The model selected no valid citation in those six turns. All 147 regressions passed, all 34 evaluation trace roots were visible, and the protected chain and M1 dataset matched before and after. [Runbook, transcripts and review](M7_SIMPLIFIED_AGENT.md)

The M7 Gemma checkpoint passed 28 targeted M7 and M5 tests. Through the customer interface, Gemma answered a Persian greeting in 1.1 seconds and the English Binance memo question in 8.1 seconds with a selected citation for the memo recovery guidance. Both model identities were confirmed in Langfuse with raw debugging disabled.

## M7.1 Binance RAG coverage and relevance

**Running locally for manual review. Production remains NO-GO.** `M5_AGENT_MODE=m71` selects Gemma 4 E2B with the existing M7 loop, a separate 41-note Binance index, bilingual relevance screening and answer support checks. The final independent set improved from 1/8 to 5/8 passes, with unrelated verified citations falling from 10 to 1. Coverage and citation precision remain open review items. The live BNB fee and Persian stop-limit answers were sourced, and the BNB follow-up abstained. All 120 targeted automated tests passed. All final evaluation trace roots were visible in Langfuse. The protected chain and original dataset matched before and after. [Evaluation and manual review runbook](M71_RAG_RELEVANCE.md)

The shared chat and admin answer renderer now formats inline emphasis and lists, and citations appear on separate rows. The frontend type check and production build passed. A browser replay of the Binance trading-fee question confirmed formatted figures, three list items, two separate citation rows and no literal bold markers. The original reply's trace was also available in the local Langfuse project with detailed capture disabled.

The admin Transactions page shows the 240 recorded Hardhat fixture scenarios and both deployment receipts. The 222 listed transaction hashes matched all mined and pending hashes on the protected chain. The 20 rejected attempts have their recorded RPC messages and no transaction hash. The authenticated browser check verified filtering, hash search, failure details, copying and the editable support-chat draft. All 33 targeted tests, the frontend type check and the production build passed. The protected chain and original dataset matched before and after. [Admin Transactions](http://127.0.0.1:13005/admin/transactions)

The Transactions page also supports Smart contracts and Transfers filters alongside status and search. The live fixture contains 182 smart-contract records and 130 transfer records, including 70 token transfers that appear in both views. Browser checks confirmed 20 pending ETH transfers and both contract deployments. The nine M5 tests, frontend type check and production build passed, and the protected chain and dataset matched the prior snapshot.

An additional 1,000 mined scenarios are available under **Dataset → Additional test archive** in Admin Transactions. A temporary offline container used its own loopback port 8546 because the host port serves the protected relay. The verifier independently reconciled all 800 successful and 200 failed receipts, including all 200 failure traces. The archive hashes are distinct from the protected fixture, whose 202 mined hashes, 20 pending hashes, head and original dataset checksum matched before and after. The 34 isolated M1 tests, nine M5 tests, 24 M2 tests, frontend type check and production build passed. The browser showed all 1,000 archive records and the failure reason for a sampled receipt. The original verified archive is retained for migration. [Archive verification](../output/m71-transaction-archive/verification.json)

Admin Transactions and the active M7.1 agent now read the same PostgreSQL transaction index. The index imports verified fixture evidence at API startup and retains both datasets, with 1,242 records after repeated imports. Hash lookups use recorded status, receipt, fee and failure evidence, with the originating fixture or isolated test archive identified in each answer. Balance and block tools continue to use the read-only live worker. The exact previously missing hash returned `ERC20InsufficientBalance` from PostgreSQL through the customer chat. A fee follow-up, a protected fixture transaction and an unknown hash also returned their expected database results. The 68 targeted tests, frontend type check and production build passed. Protected Hardhat state and the original dataset matched the saved comparison snapshot.

The customer chat opens with an empty composer. The Windows restoration guide covers the current agent, private data, and the archive import. [Migration guide](MIGRATION.md) · [Sanitized transaction checks](m71-evidence/transaction-product-smoke.json) · [Architecture SVG](../output/m71-architecture/M71-architecture.svg) · [Architecture PNG](../output/m71-architecture/M71-architecture.png)
