# M3.4 experimental integration

The opt-in local experiment is built on `8f5ede2`. It connects the frozen M2 agent and M3 Evidence Gate without changing either implementation. Production readiness remains **NO-GO**.

## Run on Windows

From the project root, use the existing M3 environment, cached source corpus, two sealed Chroma collections, and intent vectors. Keep Ollama serving the pinned BGE-M3 FP16 and Qwen2.5:3b models. The unchanged M2 worker uses its existing environment and only the loopback Hardhat chain on port 8545.

```powershell
$m3 = './.tools/m3-venv/Scripts/python.exe'
& $m3 -B -X utf8 -m m34_integration --experimental-rag --json 'What does receipt status zero mean on Ethereum?'
& $m3 -B -X utf8 -m m34_integration --experimental-rag 'تو واریز بایننس ممو یعنی چی؟'
& $m3 -B -X utf8 -m m34_integration --experimental-rag 'Show information for block 5 on the local Hardhat chain; what does receipt status zero mean on Ethereum?'
& $m3 -B -X utf8 -m m34_integration --experimental-rag
& $m3 -B -X utf8 -m unittest discover -s m3_tests -v
& ./.venv/Scripts/python.exe -B -X utf8 -m unittest discover -s m2_tests -v
```

Omit `--experimental-rag` to delegate directly to the original M2 CLI, including its interactive context. If the experiment cannot open its RAG dependencies, eligible M2 data requests still follow the existing tool path and the public documentation part abstains. [M3 data setup and historical results](M3_RAG.md) · [Intent vector preparation](M3_SEMANTIC_GATE.md)

## Routing and evidence

| Route | Behavior |
| --- | --- |
| Blockchain data | The original M2 agent validates the complete tool plan and its literal arguments, then calls the unchanged read-only Python tools. Results preserve M2's separate verification and recorded-evidence labels. |
| General blockchain knowledge | The existing semantic gate searches the Ethereum collection. |
| Exchange support knowledge | The existing gate searches the official public Binance Support collection. Private Binance account, credit, restriction, and recovery status remain unavailable. |
| Hybrid | The router separates one independent data clause from one documentation clause before any evidence is loaded. It sends only the data clause to M2 and labels the returned Hardhat facts separately. A Binance hybrid requires the data clause to identify the local chain explicitly. |

Use a semicolon for an unambiguous hybrid. Some natural conjunctions work in English and Persian. Ambiguous compound requests can abstain. The experimental mode evaluates each turn independently, so each data clause needs its own identifier. A fresh M2 worker process per tool request keeps the two pinned dependency sets isolated.

The integration checks the gate's returned scope, intent, required witnesses, top-five traced sections, and citation metadata against the pinned source chunks. Only revalidated `SUPPORTED` passages can enter the new Qwen call. Qwen receives the requested output language and public passages as JSON data, with no tool interface. It chooses one of two presentation formats. The application renders a bounded bilingual explanation for the verified intent and constructs citations from verified metadata. Invalid model output falls back to the same grounded explanation. Raw model prose, links, and tool requests have no path to the response or tool executor.

Retrieval `UNCERTAIN`, `OUT_OF_SCOPE`, busy results, timeouts, and forged evidence produce uncited responses for the documentation part. Hybrid requests can still display valid M2 facts. Public documentation never verifies a specific on-chain event or a Binance ledger entry. The 1.5-second budget applies to retrieval and its boundary validation. M2 routing and execution, Qwen presentation, startup, and trace writes have separate timing.

The trace appends local JSONL records under `.m3/m34/trace.jsonl`. It includes routing and gate decisions, tool names and literal arguments, verification status, ranked sections, citations, presentation status, and request timings from routing through rendering. It omits question text, document bodies, and rendered answers. Tool arguments can contain identifiers such as transaction hashes. Use `--json` for the full interactive evidence response.

## Observed conversations

- **English Ethereum**. “What does receipt status zero mean on Ethereum?” The answer explained success and failure statuses with a pinned Ethereum JSON-RPC section. [Pinned section](https://github.com/ethereum/ethereum-org-website/blob/ad0a5c84035070c5c150af9ecf4f3d250ccb9cb4/public/content/developers/docs/apis/json-rpc/index.md#L1386-L1397)
- **Standard Persian Ethereum**. «مقدار صفر در وضعیت رسید اتریوم چه معنایی دارد؟» The answer included «وضعیت ۰ یعنی اجرا ناموفق بوده است.» [Pinned EIP-658 passage](https://github.com/ethereum/EIPs/blob/2349232722d54d6f82db4ac339e05afa93b9aaff/EIPS/eip-658.md#L16-L23)
- **Colloquial Persian Binance**. «تو واریز بایننس ممو یعنی چی؟» The answer explained how a required memo assigns a deposit at a shared address to the correct account. It stated that private account status was unavailable. [Binance Support](https://www.binance.com/en/support/faq/detail/115003764971)
- **Hybrid**. A request to check a local failed transaction and explain receipt status zero produced `FAILED` from the unchanged M2 tool on chain 31337 and a separate cited Ethereum explanation. A Binance hybrid combined verified local block 5 data with public deposit-network guidance. [Hybrid and probe records](m34-evidence/integration-probes.json) · [Full smoke transcripts](m34-evidence/experimental-conversations.json)
- **Private account**. “Has my Binance deposit credited after the required confirmations?” The gate returned `UNCERTAIN` without citations, a tool call, or a Qwen presentation call. [Full smoke transcripts](m34-evidence/experimental-conversations.json)

## Verification and remaining criteria

All **29 M3 tests**, including 12 integration cases, and **24 M2 tests** passed. The ten live smoke conversations matched their expected routes and Evidence Gate outcomes. The sampled warm documentation requests took 221–350 ms end to end. The two block hybrid requests took 1.45–1.49 seconds. The failed-transaction hybrid took 1.43 seconds. With the BGE-M3 runner confirmed cold, the gate returned `UNCERTAIN` at 1,495.4 ms without citations. Four simultaneous pairs produced four supported responses and four uncited busy responses. This sample measures the single-slot behavior and does not establish representative workload latency. [Live probes](m34-evidence/integration-probes.json)

Protected chain 31337 remained at block 202, with all 250 protected evidence files matching. The 86 Ethereum chunks and 24 Binance chunks matched their prior logical index fingerprints. BGE-M3 FP16 and Qwen2.5:3b retained their pinned digests. The M2 implementation and historical results retained their baseline content. [Integrity record](m34-evidence/integrity.json)

The inherited production criteria remain open. Persian Hit@5 is 94.6% against a 95% threshold. The final gate's zero false acceptances followed a regression on previously seen questions, and independent bilingual review of fresh positives, negatives and cited passages is still pending. The new router and bilingual explanations were tested on bounded examples and lack independent coverage and sufficiency judgments. The one-slot gate abstains under contention, and representative concurrent agent workloads have yet to satisfy the latency and coverage criteria. Output is bounded to the existing 44 documented intents, and the integration cannot verify mainnet state, live Binance policies, or exchange-internal records. [Frozen readiness criteria](M3_READINESS.md) · [Final standalone review](M3_SEMANTIC_GATE.md)
