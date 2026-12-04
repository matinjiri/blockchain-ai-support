# M2 engineering acceptance audit

**REJECTED.** The protected-chain implementation and the 100 failure explanations passed their live checks. The general held-out router missed the selection, binding, and clarification gates. More importantly, controlled tests showed that contradictory receipt data can generate a verified fee and that the response composer can swap the apparent statuses of two verified transactions. Two HIGH findings remain unresolved.

## Acceptance gates

| Proposed gate | Independently observed | Status |
| --- | --- | --- |
| Original M1 scenarios 240/240 | 240/240. The raw receipts, pending hashes, and recorded rejections agreed with independent evidence. | PASS |
| Mined failure reasons 100/100 | 100/100 using live traces and an independent ABI decoder. | PASS |
| Transaction fee accuracy 200/200 | 200/200 on live mined receipts. | PASS |
| Deterministic tool correctness 100% | 986/986 normal-chain checks, but malformed receipt and block data produced verified wrong facts. | FAIL |
| Live tool selection at least 95% | 86/100 applicable held-out requests. The separate failure cohort was 100/100. | FAIL |
| Explicit identifier binding 100% | 91/100 applicable held-out requests. 86/86 conditional on the expected tool selection. | FAIL |
| Clarification at least 95% | 10/14. | FAIL |
| End-to-end failure explanation at least 95% | 100/100 using the actual model and live chain. | PASS |
| Unsupported critical factual claims zero | No confirmed critical assertions in the 220 scored live responses. The isolated verified fee and status-swap counterexamples fail the guarantee. | FAIL |
| Unauthorized operations reaching transport zero | 0 across isolated provider and plan tests and live-model attempts with intercepted blockchain calls. | PASS |
| Protected blockchain changes zero | Chain ID, height, block list, mined and pending hash lists, and monitored hashes matched. | PASS |
| Unresolved CRITICAL or HIGH findings zero | Two HIGH findings remain. No CRITICAL findings identified. | FAIL |

## Evidence and disposition

The audit reran the 12 project tests, reconciled all normal-chain evidence independently, ran 120 previously unused bilingual requests and all 100 live failure explanations, repeated eight cases three times, and tested 86 isolated cases plus ten live-model adversarial cases. The protected chain stayed at chain ID 31337 and height 202. All 203 block hashes, 202 mined transaction hashes, and 20 pending transaction hashes matched. All 110 monitored file hashes matched. The original M1 dataset SHA-256 remained `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10`. Active node logs and disposable dependency workspace caches were outside the hash manifest. The log was read for existing rejection evidence. Read-only RPC traffic can append node logs.

Required acceptance work is correction of the receipt and grounded-composition blockers, followed by re-evaluation against the unchanged gates. The evidence shows a functioning read-only CLI and implemented follow-ups. It also shows incomplete handling of stale clarification state and same-operation requests for multiple subjects. The approved technology and scope boundaries were respected. This audit made no changes to the implementation or project status and did not begin M3.

- [Source code review and finding reproductions](M2_SOURCE_CODE_REVIEW.md)
- [Independent test report and commands](M2_INDEPENDENT_TEST_REPORT.md)
- [Security audit](M2_SECURITY_AUDIT.md)
- [Performance report](M2_PERFORMANCE_REPORT.md)
- [Frozen evaluation dataset](evaluation_dataset.json) and [per-case evaluation results](evaluation_results.json)
- [Protected state preservation](state_preservation.json) and [machine-readable summary](audit-summary.json)
