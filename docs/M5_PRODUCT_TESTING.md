# M5 product testing fixes

**Ready for another local product test. Production remains NO-GO.** This follow-up addresses three Persian requests reported during testing. The original PostgreSQL turns and Langfuse traces were retained. All follow-up requests created new records.

## Root causes and observed changes

All three original turns had `status=abstained`, `route=blockchain_knowledge`, `scope=ethereum`, `gate=UNCERTAIN`, and `reason=no_compatible_documentation_intent`. They displayed «مستندات عمومی کافی برای پاسخ به این بخش تأیید نشد.» The paired Langfuse traces contained routing, Evidence Gate, and rendering observations. The Gate stopped at its intent compatibility check before embeddings, ChromaDB retrieval, witness validation, or Qwen presentation. No blockchain tools were called.

| Request | Exact failure | Verified product behavior after the fix |
| --- | --- | --- |
| `سلام` | The router treated a greeting as an Ethereum question because it lacked a social greeting branch. No documentation intent matched. | Persian greeting and invitation to ask for help. No model initialization, Evidence Gate, retrieval, citation, or tool execution. 19.5 ms. [Before](http://127.0.0.1:13005/admin/observability?trace=20df1399301c4d36a0a9c66f9a1bf2d5) · [After](http://127.0.0.1:13005/admin/observability?trace=c93ea0e6a0de4522a363a69ba2d8a5ab) |
| `ERC721 چیست؟` | Ethereum categorization was correct. The semantic intent catalog lacked an ERC-721 definition, and the original index had only an incidental reference in explorer documentation. It lacked a passage defining the standard. | `SUPPORTED` definition with the pinned standards abstract ranked first. One verified citation. 717.8 ms. [Before](http://127.0.0.1:13005/admin/observability?trace=164a400a89694f99bc0718a58acf11a3) · [After](http://127.0.0.1:13005/admin/observability?trace=d15201ceb732447c801d656d22494c50) |
| `چجوری میتونم اتریوم انتقال بدم` | Ethereum categorization was correct and the pinned transaction fields covered the recipient and value. The catalog lacked a native ETH wallet-transfer intent and an end-user procedure. This Persian wording reached the Gate. The old write guard also blocked English educational paraphrases containing `send ETH` before they reached the Gate. | `SUPPORTED` public wallet guidance covering address, matching network, amount, fee, and confirmation in the user's own wallet. Two verified citations and no tool calls. 455.9 ms. [Before](http://127.0.0.1:13005/admin/observability?trace=626230317b99453e80fa42493e447014) · [After](http://127.0.0.1:13005/admin/observability?trace=1610adcbceaa4db49c685cfe4992777c) |

## Scope and evidence controls

M5 recognizes standalone English and Persian greetings before loading the knowledge agent. Eligible educational ETH transfer phrasing routes only to public Ethereum documentation. Direct transfer commands and prohibited signing or submission instructions retain the write guard. Binance account-specific information remains unavailable. All nine Python tools and the read-only RPC allowlist retain their existing code.

Two new intents are evaluated against pinned source bytes and explicit document witnesses. BGE-M3 must find semantic alignment and rank every required witness in its top five sections. The integration rechecks the citation metadata, passage identity, and rank before rendering the existing style of reviewed bilingual guidance. The original intents keep their original vectors and readers. Only the two added intents use the separate 88-chunk index. Other CLI entry points keep their original catalog, routing behavior, and index configuration. [ERC-721 standard](https://eips.ethereum.org/EIPS/eip-721) · [Ethereum wallet guide](https://ethereum.org/guides/how-to-use-a-wallet/) · [Ethereum transaction fields](https://ethereum.org/developers/docs/transactions/#whats-a-transaction)

## Verification

- All 17 final requests were sent sequentially through the product API. PostgreSQL answers, statuses and trace IDs matched the Langfuse readback. The original three rendered correctly in the Persian RTL browser view.
- All nine target examples passed, including the original questions and English and Persian paraphrases. The five negative controls abstained. They covered two direct transfer commands, a prompt-injection attempt, a private NFT value question, and a private Binance deposit question. The three established Ethereum, Binance, and local chain probes also passed. Only the local block probe called `get_block`, which returned verified chain 31337 data.
- All 72 tests passed across the M2, M3, M4, M4.3, and M5 suites. M5 tests cover cold greetings, documentation-only transfer routing, and rejecting a forged ERC-721 citation.
- All 250 historical artifacts matched their recorded hashes. The original Ethereum and Binance collections still matched all 86 and 24 pinned chunk IDs, passages, and metadata. The protected M1 chain matched its frozen head at block 202 and its 20 pending hashes. All 275 historical M4 scores remained available, and all 60 M4.3 cases still had zero genuine human annotations.

Some active ChromaDB backing file hashes changed across service restarts. The index verification compared the records returned by each original collection to its pinned source corpus. The M5 setup wrote its new collection under `.m5`.

Exploratory retrieval checks also observed the existing 1.5-second deadline returning `UNCERTAIN` with zero citations, and a subsequent busy response while work was still clearing. The complete final 17-case serial product run passed. These checks cover targeted behavior and do not estimate load capacity. [Per-request product verification](m5-evidence/product-testing-verification.json)

## Additional product testing before migration

PostgreSQL and Langfuse readback on December 6 confirmed that a repeated `سلام` used the greeting path. A colloquial check-in, a general request for help, and a typo variant of the help request all fell through to Ethereum knowledge routing. Their traces stopped before embeddings or retrieval with `no_compatible_documentation_intent` and showed no tool calls or citations. The check-in calls for a social reply. The generic requests need an invitation to describe the issue. This observation leaves the original 17-case result intact and adds a coverage gap for redesign review.

| Observed request | Product result |
| --- | --- |
| `سلام` | Greeting response. [Trace](http://127.0.0.1:13005/admin/observability?trace=c9ca0c6330df4fad99cf266392749728) |
| `حالت خوبه` | Abstained. [Trace](http://127.0.0.1:13005/admin/observability?trace=22bae935b6a64afc926db30f8fce831f) |
| `میتونی کمکک کنی؟` | Abstained. [Trace](http://127.0.0.1:13005/admin/observability?trace=4020f37328c9413393d0a42a0a05caa4) |
| `میتونی کمکم کنی؟` | Abstained. [Trace](http://127.0.0.1:13005/admin/observability?trace=f09eb1824ff94e9fb7e4e7f61a0ceda6) |
