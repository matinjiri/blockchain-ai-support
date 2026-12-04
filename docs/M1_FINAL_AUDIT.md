# M1 final acceptance audit

**RECOMMENDED_FOR_APPROVAL.** All seven findings have verified remediations. No milestone approval was applied. M2 remains outside implementation scope.

## Tests and fresh-node results

The isolated npm install added 117 packages using the unchanged lockfile. Hardhat compiled both Solidity 0.8.30 contracts. The final suite reported **34 passed, 0 failed**, including 14 contract subtests plus their parent test, and 19 lookup or RPC tests. The isolated authorization mutation independently proved that removal of the `pull` guard is detected.

Two fresh Hardhat processes on 127.0.0.1:8546 each deployed both contracts, generated a separate schema v2 dataset, passed the read-only verifier, replayed 20 expected rejections, and retained the same height and exact mined and pending hash lists after verification and replay. The process closed after each run. No listener remained on port 8546.

| Outcome | Verified per run |
| --- | ---: |
| SUCCESS | 100 |
| FAILED | 100 |
| PENDING | 20 |
| REJECTED with correlated evidence | 20 |
| NOT_FOUND | 1 separate lookup observation |
| RPC_ERROR | 1 separate lookup observation |

The independent verifier queried mined execution traces and used a separate decoder from the generator. All 100 failure reasons per run were verified. These comprised 15 insufficient allowance, 15 insufficient token balance, plus 14 each for unauthorized access, invalid input, explicit revert, custom error, and out of gas. The out-of-gas checks required empty return data, full gas consumption, a repeated loop instruction, and insufficient remaining gas for the terminal operation.

Stable fields matched across all 240 records, including request payloads, transaction hashes, classifications, amounts, gas and fee data, nonces, decoded reasons, and rejection errors. Run IDs, observation and block timestamps, and block hashes vary between runs.

| Dataset | SHA-256 |
| --- | --- |
| Original schema v1 | `338cf9b832e78fc0e547fd62081581fc3b57276369435d55dec9d11b41011b10` |
| Run 1 schema v2 | `b4e46b7b4d32099e4ed7435d984c01f0551fef3d8730b1d21afd2689ccf9a50b` |
| Run 2 schema v2 | `0e614d13713d0cc0794f132dfda69fe647f9e6141451ec2966fb10d34f1e9780` |

See the [final test log](../output/m1-remediation/final-tests.log), [mutation result](../output/m1-remediation/mutation.json), [reproduction report](../output/m1-remediation/final-runs/reproduction.json), [run 1 dataset](../output/m1-remediation/final-runs/run-1.json), and [run 2 dataset](../output/m1-remediation/final-runs/run-2.json).

## Protected integrity

The before-and-after comparisons matched at block **202**, with all **202 mined hashes** and **20 pending hashes** equal in order. The original dataset and both M0 file hashes were identical. Default verification on port 8545 confirmed all 240 historical records and both observations, retaining the original rejection evidence.

See the [baseline](../output/m1-remediation/protected-before.json), [final snapshot](../output/m1-remediation/protected-after.json), [comparison](../output/m1-remediation/protected-comparison.json), and [protected verification](../output/m1-remediation/protected-verification.json).

## M2 environment readiness

Python 3.13.2 successfully queried the protected chain ID using a standard-library HTTP client. The installed Ollama executable was started after its endpoint initially refused connections. Ollama 0.40.19 listened on 127.0.0.1:11434 and the existing `qwen2.5:3b` returned `READY` in a two-token local inference smoke test. The model reported about 2.16 GB loaded in VRAM. The machine has an RTX 3050 Ti Laptop GPU with 4,096 MiB VRAM and approximately 16 GB RAM. A post-inference snapshot reported 1,798 MiB free VRAM and approximately 3.6 GiB free physical RAM. No model was downloaded.

Web3.py is absent from the existing Python environment. Published Web3.py 7.14.1 metadata lists Python 3.13 support. The readiness check confirmed local HTTP connectivity and package-level compatibility. Actual Web3.py import and adapter execution remain M2 checks. [Web3.py package metadata](https://pypi.org/project/web3/7.14.1/)

See the [Ollama smoke test](../output/m1-remediation/m2-environment.json), [memory snapshot](../output/m1-remediation/m2-memory.json), and [Python RPC response](../output/m1-remediation/python-rpc.json).

## Acceptance checklist

- [x] All seven audit findings resolved and verified.
- [x] Default verification is allowlisted and read-only. Rejection replay is restricted to owned, disposable processes.
- [x] All 34 tests pass, including authorization, balance, allowance, event, and state-preservation checks.
- [x] All 240 rows and both lookup observations reconcile in each isolated run.
- [x] All 100 failed mining outcomes have trace-verified reasons in each isolated run.
- [x] Every new rejected attempt has its own matching request and response IDs within its run.
- [x] Both isolated fresh-node runs succeeded and their deterministic fields matched.
- [x] The npm mirror, compiler cache, version pins, and two EDR version identifiers are documented accurately.
- [x] The protected node, original dataset, and M0 research files passed the before-and-after comparison.
- [x] The approved written architecture was preserved. The original diagram is absent from the workspace. No subsequent milestone was implemented.

Historical rejection IDs are unavailable in schema v1. Compiler retrieval with an empty global Hardhat cache was outside this verification. The existing mirror answered a registry ping, while future clean installations still depend on its availability.
