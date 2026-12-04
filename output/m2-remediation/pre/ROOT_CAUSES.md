# Pre-change findings

The original reports and frozen dataset are in `output/m2-audit/`. The 86-case isolated counterexample suite and the context/composition reproducer were executed again before editing. Their exact payloads, expected and actual outcomes are recorded in the adjacent logs and JSON files. The original live routing, failure-explanation, and conversation records remain in the original audit directory.

| Finding | Pre-change reproduction and root cause | Planned correction |
| --- | --- | --- |
| F01 HIGH | A 21,000-gas transaction returned gasUsed 22,000 at 3 wei. Fee reported 66,000 wei VERIFIED. Receipt validation checked identity fields without execution invariants. | Share strict evidence validation before classification, fee, receipt, and trace handling. Preserve diagnostic observations separately. |
| F02 HIGH | SUCCESS and PENDING results plus model order [2,3,4,1] produced swapped adjacent labels. The composer permuted unbound lines. | Bind facts to immutable entities and render complete sections in Python. |
| F03 MEDIUM | An RPC reply with ID -123 and result 0x7a69 verified chain 31337. The adapter omitted ID matching. | Compare the reply ID with the encoded request ID. |
| F04 MEDIUM | A transaction lookup RuntimeError escaped the CLI execution boundary. | Contain unexpected exceptions with a structured error. |
| F05 MEDIUM | A missing transaction hash, a refused mining request, then a bare hash executed the original request. “Check that transaction instead” appended the previous hash to the correction. | Define invalidation transitions and give a new explicit identifier precedence. |
| F06 MEDIUM | Audit en-edge-14 and fa-edge-14 asked for two status calls, but the plan serviced one. The router deduplicated operations and bound a single subject. | Validate intent and support subject fan-out for a shared operation. |
| F07 LOW | Repeating a valid transaction hash in a mocked block produced a VERIFIED transaction count of two. | Reject duplicate hashes. |
| F08 LOW | The artifact probe silently skipped missing ABI files. Historical data was resolved through inline file/ID pairs. | Expose catalog availability and scope custom ABI decoding to verified deployment identities. Keep evidence sources explicit and pinned. |
