# M2 remediation report

The original eight audit findings were reproduced or reviewed against their frozen audit cases before source edits. The two original HIGH findings are closed by controlled tests. The remaining acceptance blockers are fresh intent and binding misses, plus raw-model performance below the original gate.

| Finding | Severity | Root cause and before → after evidence | Status |
| --- | --- | --- | --- |
| F01 | HIGH | The old fee path verified 66,000 wei from gas used of 22,000 against a 21,000 gas limit. The shared `verify_pair` now rejects this across all five affected tools while retaining safe partial transaction observations. Tests also cover caps, unsupported transaction types, quantities, cumulative gas, and mismatched chain and position fields. | RESOLVED |
| F02 | HIGH | Ordering [2,3,4,1] swapped apparent statuses. The renderer now reads the frozen entity payload and does not call the model for composition. The same mock produces a correctly bound SUCCESS and PENDING. Tests exercise reversed order, duplicates, distinct failure reasons, wallet and token entities, and mixed success/error. | RESOLVED |
| F03 | MEDIUM | An uncorrelated JSON-RPC ID -123 previously passed. The exact encoded request and decoded response IDs now must agree. An intercepted wrong ID fails and a matching reply succeeds. | RESOLVED |
| F04 | MEDIUM | A RuntimeError escaped `Agent.ask`. The tool boundary now returns TOOL_INTERNAL and logs the exception class without displaying internal details. The replay passed. | RESOLVED |
| F05 | MEDIUM | A refused mining command left a clarification active. A correction also carried the old hash forward. The exact replays now clear the pending state and omit the old hash. The original live conversation set went from 17/18 to 18/18 turns. One fresh English correction used the right new hash and the wrong read tool, which remains a routing limitation. | RESOLVED for the reported state defects |
| F06 | MEDIUM | Same-tool multi-subject requests lost a hash because one tool name mapped to one binding. Explicit fan-out and ordinal selection now pass both original frozen cases. The fresh corresponding two-hash cases also passed. | RESOLVED |
| F07 | LOW | Duplicate transaction hashes from a mocked block increased the verified count. The tool now rejects duplicates case-insensitively. | RESOLVED |
| F08 | LOW | The artifact probe silently skipped unavailable ABI files. Historical dataset IDs and files were inline. Diagnostics now expose missing artifacts, known custom selectors require matched runtime provenance, and the evidence registry lists each permitted historical source with its checksum. All 100 live reasons and all 40 correlated historical lookups passed. | RESOLVED |

The original audit scripts and outputs were preserved. [Pre-change root causes](../output/m2-remediation/pre/ROOT_CAUSES.md) · [Original and revised controlled cases](../output/m2-remediation/security-and-reliability.json) · [Composition and state regressions](../output/m2-remediation/context-and-grounding-mocks.json)

## Changes and verification

Runtime edits cover `blockchain.py`, `classification.py`, `execution.py`, `failure.py`, `history.py`, `agent.py`, `context.py`, `schemas.py`, and `response.py`. New modules are `catalog.py`, `entities.py`, `hybrid.py`, and `rejection_sources.json`. The original router remains available to measure pre-correction model routing. Updated tests are in `m2_tests/`. No dependencies, endpoints, or model weights changed.

- 24 project tests passed. The old fixture tests now include the required typed RPC fields. The new cases explicitly validate both HIGH counterexamples.
- The isolated suite improved from 82/86 to 86/86, with zero prohibited requests reaching transport. It retained the original adverse inputs. Transport interception targets the corrected provider boundary. Composition tests require no model presentation call, since the unsafe presentation path was removed. Eighteen invalid-argument cases and both simulated timeout stages passed.
- Read-only RPC reconciliation matched all 240 records, all 100 failure reasons, all 200 fees, and 986/986 normal tool checks. Live regression matched 100/100 failure explanations.
- The original scorer still flags its language-neutral bare hash labeled Persian because the correct clarification is in English. Case expectations and scoring were kept. It did not contain an unsupported blockchain fact.
- The fresh suite contained 222 previously unused requests, 111 per language, including scripted conversations. Expected results and the dataset hash were frozen before execution. The revised hybrid passed the selection and clarification gates. Two expected plans did not bind because intent was misread. No implementation was tuned against the frozen fresh set.

The original M0, M1, and M2 audit evidence was preserved. The protected network's block list and transaction hash lists matched exactly. See the [final audit and performance comparison](M2_FINAL_AUDIT.md).
