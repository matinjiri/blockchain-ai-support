# M1 remediation report

All seven audit findings are **RESOLVED**. The protected chain and original schema v1 dataset were checked before and after remediation. The disposable workflow used an isolated workspace and separate Hardhat processes bound to 127.0.0.1:8546.

| Finding | Before | After and evidence | Status |
| --- | --- | --- | --- |
| F01 Read-only verification | The verifier resubmitted rejected requests. | The default verifier only uses allowlisted read methods and the historical rejection records. Unit tests block sends, mining, snapshots, resets, and configuration changes before transport. They also reject replay against protected and unowned clients. Explicit replay reproduced 20 errors per disposable run. Full mined and pending hash lists stayed equal before and after verification and replay. | RESOLVED |
| F02 Registry and reproducibility | The lockfile used a mirror that the README did not identify. | The README names the configured mirror, availability limits, and compiler cache. The mirror returned PONG. A clean isolated workspace installed 117 packages and compiled both contracts. The existing lockfile was preserved with SHA-256 `aec5541eeb27cf2b2f7ab811621a5ad39a7363fb28b3d84b08cfe7d0216cb6ad`. The install could use existing npm cache entries. The build used the existing Hardhat compiler cache. | RESOLVED |
| F03 Contract assertions | The suite did not challenge `pull` with a funded and approved source or check individual state transitions. | Tests cover ETH value and fee, ERC-20 balances and allowance, Transfer and Approval events, both authorization paths, revert arguments, and state preservation. Removing the `pull` guard from the isolated source made the target test fail with SUCCESS where FAILED was expected. The source copy was restored and tests passed. | RESOLVED |
| F04 EDR documentation | The RPC version component was listed as the installed package version. | RPC reported `0.3.8`. Installed and locked EDR and its Windows native package were `0.12.0-next.14`. README, decisions, and project status distinguish both. | RESOLVED |
| F05 RPC error attribution | Receipt lookup failures could be attributed to the transaction lookup and discard the transaction. | Tests inject failures at each lookup and a transport failure at receipt lookup. The exact failed method, JSON-RPC code/message/data, and already retrieved transaction are preserved. Transport failures have a null JSON-RPC code. | RESOLVED |
| F06 Evidence consistency | Receipt status took precedence over contradictory lookup results. | Classification requires a well-formed transaction and matching transaction hash, block hash, and block number before assigning mined outcomes. Tests cover mismatches, malformed responses, missing receipts or transactions, invalid status, pending, and unknown hashes. Inconsistent pairs use RPC_ERROR and retain raw observations. | RESOLVED |
| F07 Rejection correlation | Repeated historical error records could only be correlated by sequence. | Schema v2 stores the run ID, scenario ID, timestamp, full request, and full error response. Matching JSON-RPC IDs are unique within each run. All 20 correlations per run passed. The historical schema v1 file retains its original evidence and checksum. | RESOLVED |

## Implementation files

- `scripts/rpc.mjs`, `scripts/disposable.mjs`, and `scripts/contracts.mjs` handle the read-only allowlist, owned child lifecycle, and explicit RPC routing.
- `scripts/evidence.mjs`, `scripts/generate.mjs`, `scripts/verify.mjs`, `scripts/replay.mjs`, and `scripts/reproduce.mjs` handle lookup semantics, correlated export, independent verification, optional replay, and fresh-run comparison.
- `test/contracts.test.mjs` and `test/evidence.test.mjs` cover live disposable contract behavior and RPC safety and consistency.
- `package.json` routes generation to the disposable workflow. `.gitignore` excludes disposable workspace copies and retains remediation logs. The production Solidity contracts, Hardhat configuration, dependency versions, and lockfile were preserved.
- README, AGENTS, and the architecture, decisions, and status docs record the safeguards. The architecture diagram is absent from the project workspace. The approved written architecture governed this work.

See the [final audit](M1_FINAL_AUDIT.md) and [machine-readable acceptance summary](../output/m1-remediation/acceptance-summary.json).
