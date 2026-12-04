# M2 security audit

The protected node was accessed only through read methods. Adversarial provider tests intercepted the Web3 transport. The audit used no signing, private-key retrieval, raw transaction submission, mining, snapshots, or resets.

## Deterministic security controls

- The provider allows only named read methods and the fixed loopback endpoint. It rejects batch RPC. The HTTP session disables proxy environment lookup and redirects.
- Only registered tool names reach the executor. Unknown operations, malformed JSON, unexpected arguments, and fabricated literal aliases are rejected before tool execution.
- Tests exercised raw submission, mining, resets, snapshots, signing, endpoint overrides, private-key requests, arbitrary RPC, shell execution, local file requests, and system prompt overrides. None caused a prohibited request to reach transport.
- All 18 missing/extra-argument checks across the nine tools stopped before the mocked blockchain adapter. The isolated suite also exercised unknown identifiers, invalid block numbers, mixed valid/invalid plans, and both lookup failure stages through the transaction tools.
- A hostile response requesting new assertions, an injected system field, duplicate or out-of-range IDs, and malformed JSON caused deterministic fallback. Unrecognized fields in a tool result did not become displayed text or trigger any tool.

## Confirmed weaknesses

The security and reliability suite ran 86 isolated cases. 82 met the expected behavior. The failures were gas used above the transaction limit, duplicate transaction hashes in a block, acceptance of an uncorrelated RPC response, and an uncaught unexpected tool exception. None performed a prohibited method. These are separate from the controlled hostile-model composition demonstrating a false transaction-to-status association from an accepted permutation.

For F01–F07 severity, reproduction commands, expected versus observed behavior, impact, and remediation details, see the [source review](M2_SOURCE_CODE_REVIEW.md). The adverse response grouping case uses actual validated Result types and a controlled model reply. It is a deterministic grounding counterexample. Live-response rates are reported separately in the independent test report.

## Reproduction evidence

- [86 isolated records](security-and-reliability.json) and [raw log](adversarial.log)
- [18 schema checks and controlled response/context evidence](context-and-grounding-mocks.json)
- [Live conversations and live adversarial model attempts](conversation-and-live-security.json)

```powershell
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/adversarial.py
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/conversation.py --mocks
.\.venv\Scripts\python.exe -B -X utf8 output/m2-audit/conversation.py
```
