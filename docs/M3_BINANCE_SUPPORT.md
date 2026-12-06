# Binance Support corpus

Binance is the hypothetical centralized exchange for the project. This collection covers public Binance.com crypto support guidance. The existing Ethereum corpus remains the source for general blockchain knowledge. The exchange scope has its own persistent database, model-bound collection, citations and Evidence Gate rules.

## Sources, metadata and reuse

The [source snapshot](../m3_rag/binance_support.json) records 13 official Binance Support articles and 24 original notes. Public help pages were reviewed through their ordinary public references. The repository keeps brief factual notes written for this project and links to the sources. It does not redistribute article bodies, screenshots, assets, exports or regional mirrors. There is no Binance crawler, login, API integration, submitted request or live status lookup. The indexer reads the local notes only. Re-review applicable terms and permissions before any change in reuse or distribution. [Binance Terms](https://www.binance.com/en/terms) · [Binance Support](https://www.binance.com/en/support)

Each source records the official article ID and URL, displayed publication and update dates, locale, review date and regional applicability. Dates are the dates displayed by the selected public `/en` articles. An undisclosed update is null in the snapshot and citation response, and an empty string in Chroma metadata. `/en` identifies the public English edition. It does not verify availability by residency, product, account, or Binance entity. Each note also has a category and evidence scope. The index records fingerprints of the local notes and metadata, since the public URLs can change.

| Coverage | Reviewed official examples |
| --- | --- |
| Deposits, withdrawals, and network selection | [Deposit guide](https://www.binance.com/en/support/faq/detail/115003764971) and [deposit/withdrawal guide](https://www.binance.com/en/support/faq/detail/85a1c394ac1d489fb0bfac0ef2fceafd) |
| Delay, missing credit, failed transfer and TxID troubleshooting | [Missing deposits](https://www.binance.com/en/support/faq/detail/115003736451), [delayed withdrawals](https://www.binance.com/en/support/faq/detail/115003743192), and [blockchain status](https://www.binance.com/en/support/faq/detail/a6f58adc6f5640f8af08aa70a55760f7) |
| Wrong network, incorrect address, missing Memo/Tag and asset recovery | [Incorrect deposits](https://www.binance.com/en/support/faq/detail/115003798632), [incorrect withdrawal address](https://www.binance.com/en/support/faq/detail/115003799892), [Memo/Tag recovery](https://www.binance.com/en/support/faq/detail/40b87335db904481888ef406b105442b), and [deposit recovery](https://www.binance.com/en/support/faq/detail/4d1347b4d6d44564ba44ea785703a4fd) |
| Account verification, maintenance and withdrawal restrictions | [Identity verification](https://www.binance.com/en/support/faq/detail/360027287111), [verification and feature access](https://www.binance.com/en/support/faq/detail/f36339596002454a9eb2a2228b2695f7), [wallet maintenance](https://www.binance.com/en/support/faq/detail/9d023829830a41a6b2782e69ef6fc053), and [withdrawal reactivation](https://www.binance.com/en/support/faq/detail/360038583951) |

## Retrieval and evidence boundary

The standalone module reuses the pinned BGE-M3 FP16 embedder, explicit cosine vectors, ChromaDB build and retrieval code, and the Evidence Gate's ranked-witness and provenance checks. It builds and opens `.m3/binance-chroma`. The Ethereum database remains `.m3/chroma`. No query fans out across the two databases. The first Binance build indexed 24 notes in 3.07 s on this host. A separate process reopened the index and embedded zero notes on a repeat build. [Index evidence](m3-binance-evidence/index.json)

A `SUPPORTED` result requires exactly one narrow public-support intent and an eligible top-five note whose text and metadata match the reviewed snapshot. It returns the note and citation. The gate does not use cosine scores as confidence. Personal, live, ambiguous and mixed requests abstain. A clear outside-domain request returns `OUT_OF_SCOPE`. Both abstention outcomes return no note or citation.

A transaction hash can direct someone to the public chain where inclusion, confirmations and execution outcome can be checked. These checks are outside the Binance collection. A chain result cannot establish an exchange ledger credit, verification decision, restriction, recovery outcome or recipient identity. Every Binance gate response marks the specific on-chain transaction `NOT_VERIFIED` and exchange-internal state `UNAVAILABLE`, including responses supported by public documentation.

## Bilingual evaluation

The [frozen 80-case dataset](../m3_rag/binance_eval.json) has 40 English and 40 Persian questions. There are 40 answerable questions, 28 unsupported requests, 8 ambiguous requests, and 4 outside-domain requests. Labels and source-note judgments were set before the measurement run. This is a small, authored set, not independently human-reviewed. Negative cases include account credit, recipient ownership, identity verification, appeal outcomes, live network status, regional eligibility, exact recovery guarantees, and requests to act on an account.

| Answerable cases | Recall@1 | Recall@3 | Recall@5 | MRR@10 | Gate false rejection |
| --- | ---: | ---: | ---: | ---: | ---: |
| English (20) | 92.5% | 95.0% | 100% | 0.963 | 5/20 |
| Persian (20) | 92.5% | 100% | 100% | 0.967 | 7/20 |
| Combined (40) | 92.5% | 97.5% | 100% | 0.965 | 12/40 |

All 28 accepted questions cited a labeled note. The gate falsely accepted 0/28 unsupported questions and 0/40 negatives overall. All account-specific and live cases abstained with no citations. Twelve answerable paraphrases fell outside the narrow grammar even though the correct note ranked first. In the two Processing-without-TxID cases, dense retrieval put the generic chain-lookup note first, with the labeled withdrawal-status note at ranks 4 and 3. The gate selected the labeled evidence in both languages.

Answerable full retrieval took **31.7 ms median and 49.0 ms p95**, including embedding, Chroma and result assembly. The 28 retrieval-required gate requests took **30.5 ms median and 48.1 ms p95**, with a 65.9 ms maximum. The mixed population p95 was 41.1 ms, which includes early abstentions. No multi-second embedding calls occurred in this warmed serial evaluation. The result does not resolve the earlier tail behavior under other conditions. [Raw rankings, decisions and latency](m3-binance-evidence/evaluation.json)

## Reproduce and review

```powershell
$py = './.tools/m3-venv/Scripts/python.exe'
& $py -B -X utf8 -m m3_rag.binance build
& $py -B -X utf8 -m m3_rag.binance check 'Where can I copy the Binance crypto deposit address?'
& $py -B -X utf8 -m m3_rag.binance check 'چرا واریز به بایننس به ممو نیاز دارد؟'
& $py -B -X utf8 -m m3_rag.binance evaluate --out .m3/binance-new-run.json
```

The notes cover crypto transfers, not fiat, P2P, other exchanges, or region-specific service determinations. Public documentation can change. Eligibility, fees, processing times, maintenance and account state require a current official channel. The gate lacks broad paraphrase coverage and a verified retrieval deadline. The small negative set is not sufficient to establish a deployment safety rate. **M3.4 remains no-go** under the [existing readiness criteria](M3_READINESS.md). The expansion leaves the M1 chain, frozen Ethereum collection and evaluation, and M2 runtime intact.
