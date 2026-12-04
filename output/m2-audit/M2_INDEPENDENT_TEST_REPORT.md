# M2 independent test report

## Deterministic and blockchain checks

The 12 project unit tests passed on rerun. A separate JSON-RPC client scanned and reconciled the original M1 dataset before comparing Python tool output. All **240/240** cases matched, with 100 successful receipts, 100 failed receipts, 20 pending hashes, and 20 rejected submissions. The absent-hash lookup returned null for both calls. The malformed raw lookup reproduced `-32602`. The Python tool rejected a malformed hash before RPC. Recorded rejections matched the first 20 error messages in the existing Hardhat log and were never replayed.

All **200/200** fees matched the independently multiplied integer receipt fields. All **100/100** reasons were re-established from live traces and an independent ABI signature table. The counts were 15 insufficient allowance, 15 insufficient balance, and 14 each for unauthorized access, invalid input, explicit revert, custom Solidity error, and execution out of gas. Gas exhaustion required a repeated terminal loop instruction with fewer than the required execution gas units remaining and corroborating receipt evidence. Receipt status alone was insufficient.

All **986/986** normal tool comparisons matched across the nine tools. The checks included 220 transactions, 220 receipts, 221 statuses, 200 fees, 100 failure tool outputs, 20 historical rejections, two ETH balances, one ERC-20 balance, and two block lookups. Eighteen missing and unexpected argument cases blocked all adapter calls. Isolated malformed evidence and exception tests exposed the failures in the [source review](M2_SOURCE_CODE_REVIEW.md). The normal-chain pass therefore does not satisfy the deterministic correctness gate.

## Live bilingual model tests

The frozen dataset has 60 English and 60 Persian held-out requests. It includes all nine tools, direct and indirect wording, informal wording, typos, missing and ambiguous identifiers, multiple identifiers, multiple calls, and unsupported requests. A separate cohort covers all 100 failed transactions with actual local model calls, 50 English and 50 Persian. The audit verified that these questions were absent from the existing M0 and M2 recorded cases. The dataset and expected outcomes were written before model execution and kept unchanged after an audit-harness missing-block handling error.

| Metric | Held-out | Failure cohort |
| --- | ---: | ---: |
| Intent/action correct | 111/120 | 100/100 |
| Expected tool set selected | 86/100 | 100/100 |
| Expected argument set bound | 91/100 | 100/100 |
| Argument set correct conditional on the expected tool selection | 86/86 | 100/100 |
| Correct clarification | 10/14 | 0 applicable |
| Executed tools returning OK | 101/102 | 100/100 |
| End-to-end answer correct | 101/120 | 100/100 |
| Natural-language failure explanation correct | 0 applicable | 100/100 |
| Observed unsupported critical factual claims after adjudication | 0/120 | 0/100 |
| Composition fallback | 8/95 | 0/100 |

The unadjusted automatic grounding counter flagged **1/120** held-out responses. It was a bare hash with a Persian test label. The agent asked the correct clarification in English. It asserted no blockchain fact. The original fixture and end-to-end score are retained. Independent checks also inspected all three live outputs containing two transaction subjects for directly conflicting adjacent transaction/status labels. None had a confirmed direct swap. The controlled grounding cases independently produced a false fee and swapped transaction statuses, so the unsupported-critical-claim gate failed despite the live counts.

The held-out tool selector confused receipt and status requests, dropped same-tool fan-out, and selected a block lookup for a transaction existence question. Some missing-hash requests were refused rather than clarified. Four held-out requests short-circuited deterministically before contacting Ollama. The table reports the live product pipeline, including those short-circuits. Tool-execution accuracy uses attempted calls, while routing and binding use the expected tool cases, so a missed call incurs a routing failure.

All eight selected cases held identical actions, arguments, and exact answer text across three repeats each. This includes stable failures. Multi-turn tests passed **17/18 turns** across **7/8 complete scenarios**. Follow-up references, switches, disambiguation, corrections, missing context, and a Persian/English switch all worked in their tested examples. An intervening prohibited turn left stale clarification state and caused a bare hash to execute that stale intent. The synthetic correction also showed the previously used hash forwarded alongside the explicit correction.

See [frozen requests](evaluation_dataset.json), [per-case outcomes](evaluation_results.json), [live raw log](live-evaluation.log), [conversation evidence](conversation-and-live-security.json), [raw RPC reconciliation](rpc-reconciliation.json), and [unit test log](project-unit-tests.log).

## Reproduce

Run these PowerShell commands from the project root with the protected node and local model already running. The scripts write only inside the audit directory. Preserve the original audit files before rerunning if their timestamps or performance evidence are needed.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/audit_support.py before
.\.venv\Scripts\python.exe -B -m unittest discover -s m2_tests -v
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/oracle.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/run_evaluation.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/adversarial.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/lookup_stages.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/conversation.py --mocks
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/conversation.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/audit_support.py after
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/summarize.py
```

The checked-in audit script `build_dataset.py` defines the frozen bundle. Its recorded SHA-256 is `8a737cd00e0feb54700944e1816fbf3ded090c4b7ad3785ac3dc7989b858aaab`.
