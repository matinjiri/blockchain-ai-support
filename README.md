# Blockchain AI Support Agent

The project will investigate Ethereum transactions, explain verified failures, check wallet balances, and answer blockchain questions from local data and domain knowledge. M1 supplies the local blockchain and transaction evidence used by later milestones.

## Run M1 on Windows

The verified toolchain uses Node.js 22.14.0, npm 10.9.2, Hardhat 3.0.15, Solidity 0.8.30, OpenZeppelin Contracts 5.4.0, and ethers 6.15.0. The EDR package and Windows native package are locked at `0.12.0-next.14`. The RPC client string reports EDR `0.3.8`.

The configured npm registry and all 143 resolved lockfile URLs use `https://mirror-npm.runflare.com`. A clean cache requires access to that mirror. Registry outages, firewall rules, proxies, or missing cache entries can block setup. Leave the registry, dependency versions, and integrity hashes in place unless the architect approves a change. Hardhat uses the pinned npm `solc/soljson.js` compiler, but Hardhat 3.0.15 also initializes its compiler lists/cache during the build. A cold compiler cache may require access to `binaries.soliditylang.org`. Preserve or populate that cache before disconnected builds. Blockchain requests use only loopback.

Copy `package.json`, `package-lock.json`, `hardhat.config.ts`, `contracts/`, `scripts/`, and `test/` into a fresh workspace. From that workspace, in PowerShell:

```powershell
$env:HARDHAT_DISABLE_TELEMETRY = "true"
npm.cmd ci --no-audit --no-fund
npm.cmd run build
npm.cmd test
npm.cmd run generate -- http://127.0.0.1:8546 .\m1-evidence --replay
```

Keep port 8546 free. The contract suite starts and stops one owned Hardhat child process. The generation command creates a new output directory and starts two fresh Hardhat processes sequentially. Each run generates a schema v2 dataset and verifies it while the node is alive. The optional `--replay` mode verifies rejection behavior on the process it owns. It rejects port 8545 and existing listeners. The command compares stable records across runs and records checksums in `reproduction.json`. Use a new output directory for each invocation.

From the project workspace, default verification reads the historical dataset against the protected node on port 8545.

```powershell
npm.cmd run verify
```

The verifier uses an explicit read-only RPC allowlist and checks recorded rejection evidence, without resubmitting historical requests. The original dataset uses schema v1. Its rejection records predate per-request correlation. Schema v2 adds the run ID, scenario ID, matched JSON-RPC request and response, and response timestamp. The protected dataset and node are outside the disposable workflow.

## Repository layout

| Path | Purpose |
| --- | --- |
| `contracts/` | ERC-20 token and controlled scenario contracts |
| `scripts/` | RPC client, deployment, scenario plan, evidence collection, generation, and verification |
| `test/` | Automated contract and outcome classification tests |
| `output/` | Generated ground-truth dataset |
| `docs/` | Architecture, milestones, decisions, and current status |
| `hardhat.config.ts` | Loopback node configuration and Solidity compiler settings |
| `package.json`, `package-lock.json` | Tool entry points and pinned dependencies |

See [architecture](docs/ARCHITECTURE.md), [milestones](docs/MILESTONES.md), [decisions](docs/DECISIONS.md), and [project status](docs/PROJECT_STATUS.md).



## M2 local Python agent

M2 uses Python 3.13.2, Web3.py 7.14.1, Pydantic 2.12.5, and the existing local `qwen2.5:3b` model. The Windows lock is in `requirements-m2.txt`. The pinned Ollama Python client is included for running the original M0 benchmark. The agent itself uses Ollama's loopback HTTP API.

From PowerShell in the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-m2.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 -m m2_agent
.\.venv\Scripts\python.exe -X utf8 -m m2_agent --json "Show information for block 5."
```

Keep the existing Hardhat node on 127.0.0.1:8545 running and Ollama serving qwen2.5:3b on 127.0.0.1:11434. The agent uses the M1 compiled ABI artifacts for known custom errors. If the artifacts are absent, run the documented M1 build step without restarting the protected node. Type `/quit` to exit the interactive CLI. A follow-up may explicitly refer to the previous validated identifiers or provide a requested missing identifier.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s m2_tests -v
.\.venv\Scripts\python.exe -X utf8 -m m2_tests.live_tools
New-Item -ItemType Directory -Force output\m2\m0-rerun | Out-Null
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
Copy-Item 'D:\AI-Agent-Test\test_tools.py' output\m2\m0-rerun\test_tools.py
Push-Location output\m2\m0-rerun
try { & $python -X utf8 test_tools.py } finally { Pop-Location }
.\.venv\Scripts\python.exe -X utf8 -m m2_tests.acceptance
```

The M0 script writes its rerun output to the selected working directory. Use the copy shown above to protect the original M0 results. The live tests read M1 and M0 evidence in place and write M2 reports under `output/m2/`. See the [implementation report](docs/M2_IMPLEMENTATION_REPORT.md), [agent architecture](docs/M2_AGENT_ARCHITECTURE.md), and [test report](docs/M2_TEST_REPORT.md).

The remediated agent renders each entity's verified facts directly in Python. See the [revised architecture](docs/M2_REVISED_ARCHITECTURE.md) and [final remediation audit](docs/M2_FINAL_AUDIT.md) for frozen and fresh evaluation evidence. M2 remains CHANGES_REQUIRED pending the binding and raw-model gates.

## M3.4 local RAG experiment

Use the existing M3 environment and the explicit feature flag from the project root.

```powershell
& ./.tools/m3-venv/Scripts/python.exe -B -X utf8 -m m34_integration --experimental-rag --json 'What does receipt status zero mean on Ethereum?'
```

The [experiment runbook](docs/M34_EXPERIMENT.md) covers both collections, hybrid requests, the original M2 fallback, and the remaining production readiness criteria.

## M4 local evaluation and observability

The [M4 runbook](docs/M4_EVALUATION_OBSERVABILITY.md) covers the loopback Docker deployment, opt-in Langfuse tracing, the deterministic bilingual evaluation, and verified dashboard evidence.

## M5 local product interface

The [M5 runbook and browser evidence](docs/M5_PRODUCT_INTERFACE.md) cover the bilingual customer chat, the authenticated admin dashboard, the dedicated product database, and the human review workflow. Both panels are for local product testing.

## Migration checkpoint

Use the [Windows migration and restoration guide](docs/MIGRATION.md) to move the local runtime and verify the restored evidence. The [Agent redesign plan](docs/AGENT_REDESIGN_PLAN.md) records the proposed follow-up for review after migration.

## Experimental Agent

M6.1 adds a reversible local experiment alongside M5. The legacy agent remains the default. See the [M6.1 architecture, switch, and verification evidence](docs/M61_AGENT_EXPERIMENT.md). Production remains NO-GO pending product testing and independent human review.
