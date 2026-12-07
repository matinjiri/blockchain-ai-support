# Windows migration and restoration

Use the current `main` branch to restore Ledger Desk through M7.1. The repository includes pinned dependencies, the original and replayed Hardhat fixtures, the 1,000-row isolated transaction archive, and versioned evaluation reports and synthetic transcripts. The December 6 checkpoint evidence remains available for historical comparison. **Production remains NO-GO.**

## Data to move separately

Git carries the shareable research evidence, including the frozen reviews and two privacy-filtered M4 evaluation trace batches. Transfer the following separately if you need the exact local service state.

| Data | Current location | What the backup preserves |
| --- | --- | --- |
| M5 product database | Docker volume `blockchain-m5_product` | Customer conversations, turn results, imported cases, saved human reviews, and the transaction index. The index is also rebuilt from Git fixture evidence on fresh startup. |
| Langfuse database and object store | `blockchain-m4_postgres`, `blockchain-m4_clickhouse`, `blockchain-m4_objects`, `blockchain-m4_redis` | Project identity, traces, dataset runs, scores, raw event objects and queue state. Move these four volumes together. |
| Local settings | `.m4/.env` and `.m5/.env` | Docker passwords, Langfuse API and encryption keys, and local admin/session settings. Move privately with the matching volumes. Fresh settings are generated for empty environments. |
| Retrieval files | `.m3/sources`, `.m3/chroma`, `.m3/binance-chroma`, `.m3/binance-m71-chroma`, `.m3/semantic-intent-vectors.json`, `.m5/ethereum-knowledge` | Source cache, SQLite metadata, vector segments, and intent prototypes. Archive the complete listed directories and file while all agents and evaluations are closed. |
| Ollama model store | `%USERPROFILE%\.ollama\models` unless `OLLAMA_MODELS` points elsewhere | Copy the complete model store, including blobs and manifests, to retain exact versions or operate offline. Pull the required tags if the local store is unavailable. |
| Local research extras | `RESTORATION_REPORT.txt`, `output/restoration-2026-12-05/`, selected `.tools` verification scripts, `.m4/m43-chain/` and local diagnostics | Earlier restoration records, original replay diagnostics, and one-off tooling. These are optional for runtime. Preserve any separately recovered `D:\AI-Agent-Test` files if available. The old directory and original M0 results have no known backup. |

Use access-controlled, encrypted storage for the volume archives and settings. Keep any browser profile transfer separate. The admin can read persisted conversations after restoration. Customer-side history follows the `m5_customer` cookie, so a fresh browser starts with a new local identity. Recreate `.venv`, `.tools/m3-venv`, `.m5/python`, both `node_modules` directories, and Next.js build output. Offline restoration may also require the root npm and Hardhat compiler caches or a reachable npm mirror, cached Docker images, and the full Ollama model store. [Docker Desktop backup documentation](https://docs.docker.com/desktop/settings-and-maintenance/backup-and-restore/) · [Ollama Windows documentation](https://github.com/ollama/ollama/blob/main/docs/windows.mdx)

## Make the private backup on the source computer

Close the M5 API, customer testing, and any CLI or evaluation processes using the indexes. Allow in-flight requests and Langfuse ingestion to finish. Copy the listed retrieval paths, the two settings files, and any selected local research extras to encrypted storage while the apps are quiescent. Preserve relative paths. For an offline model transfer, quit Ollama before copying its model store.

In PowerShell at the repository root, stop the two project Compose stacks and archive their five volumes. Use an existing backup folder outside the checkout. The archive helper uses the same pinned PostgreSQL image already in the Compose files. [Docker volume backup and restore](https://docs.docker.com/engine/storage/volumes/#back-up-restore-or-migrate-data-volumes) · [Langfuse backup guidance](https://langfuse.com/self-hosting/configuration/backups)

```powershell
$backup = (Resolve-Path (Read-Host 'Private backup folder')).Path
$volumes = 'blockchain-m5_product','blockchain-m4_postgres','blockchain-m4_clickhouse','blockchain-m4_objects','blockchain-m4_redis'
$archiveImage = 'docker.io/postgres:17.7-alpine@sha256:bb377b7239d2774ac8cc76f481596ce96c5a6b5e9d141f6d0a0ee371a6e7c0f2'
docker compose --env-file .m5/.env -f m5/compose.yml stop
if ($LASTEXITCODE) { throw 'M5 did not stop cleanly' }
docker compose --env-file .m4/.env -f m4/compose.yml stop
if ($LASTEXITCODE) { throw 'M4 did not stop cleanly' }
foreach ($volume in $volumes) {
    docker volume inspect $volume --format '{{.Name}}'
    if ($LASTEXITCODE) { throw "Missing volume $volume" }
    if (Test-Path -LiteralPath (Join-Path $backup "$volume.tgz")) { throw "Backup already exists for $volume" }
    docker run --rm --entrypoint tar --mount "type=volume,source=$volume,target=/data,readonly" `
        --mount "type=bind,source=$backup,target=/backup" $archiveImage -czf "/backup/$volume.tgz" -C /data .
    if ($LASTEXITCODE) { throw "Archive failed for $volume" }
    docker run --rm --entrypoint tar --mount "type=bind,source=$backup,target=/backup,readonly" `
        $archiveImage -tzf "/backup/$volume.tgz" | Out-Null
    if ($LASTEXITCODE) { throw "Archive check failed for $volume" }
}
Get-ChildItem -LiteralPath $backup -Filter 'blockchain-*.tgz' -File | ForEach-Object {
    [pscustomobject]@{ File = $_.Name; SHA256 = (Get-FileHash -LiteralPath $_.FullName).Hash }
} | Export-Csv -NoTypeInformation -Path (Join-Path $backup 'volume-checksums.csv')
```

Copy the verified archives to the destination before retiring the source. If work will continue on the source, restart both stacks using `docker compose … up -d --wait` and restart the API from the normal [product runbook](M5_PRODUCT_INTERFACE.md). Take a fresh backup after any further writes that need to migrate.

## Recreate the toolchains on the destination

Install Git for Windows, PowerShell, `uv`, Docker Desktop with Linux containers, and Ollama. The verified source uses Python 3.13.2, Ollama 0.40.21, Docker Engine 29.7.2 and Compose 5.3.1. Use Node.js **22.14.0** with npm 10.9.2 for M1, and Node.js **24.19.0** with npm 12.0.2 for the M5 frontend. Check executable paths with `Get-Command node,npm.cmd,uv,ollama`; `node --version` should match the stage being run.

```powershell
git clone --branch main https://github.com/matinjiri/blockchain-ai-support.git blockchain-ai-support
Set-Location blockchain-ai-support
git status --porcelain
git log -1 --oneline
uv python install 3.13.2
uv venv --python 3.13.2 .venv
New-Item -ItemType Directory -Force .tools | Out-Null
uv venv --python 3.13.2 .tools/m3-venv
uv pip sync --python .venv/Scripts/python.exe requirements-m2.txt
uv pip sync --python .tools/m3-venv/Scripts/python.exe requirements-m3-win.lock
uv pip install --target .m5/python --no-deps -r m5/requirements.txt
```

With Node 22 active, run `npm.cmd ci --no-audit --no-fund --registry https://mirror-npm.runflare.com` at the repository root, then `npm.cmd run build`. The root lock file names the original mirror. If dependency download fails, use the saved npm cache and check mirror access before changing the lock. A cold Hardhat compiler cache may require access to `binaries.soliditylang.org`. Leave `artifacts` generated locally. [M1 build and verification details](../README.md#run-m1-on-windows)

## Restore Docker state and local settings

With Docker Desktop running and before starting either stack, restore `.m4/.env` and `.m5/.env` from the private backup. Verify each archive against `volume-checksums.csv`. Run the following on an empty destination Docker project. If a target volume already exists, stop and inspect it before attempting any restore.

```powershell
$backup = (Resolve-Path (Read-Host 'Private backup folder')).Path
$volumes = 'blockchain-m5_product','blockchain-m4_postgres','blockchain-m4_clickhouse','blockchain-m4_objects','blockchain-m4_redis'
$archiveImage = 'docker.io/postgres:17.7-alpine@sha256:bb377b7239d2774ac8cc76f481596ce96c5a6b5e9d141f6d0a0ee371a6e7c0f2'
$checksums = Import-Csv -LiteralPath (Join-Path $backup 'volume-checksums.csv')
foreach ($volume in $volumes) {
    $name = "$volume.tgz"
    $expected = $checksums | Where-Object File -eq $name
    $actual = (Get-FileHash -LiteralPath (Join-Path $backup $name)).Hash
    if (!$expected -or $actual -ne $expected.SHA256) { throw "Checksum mismatch for $name" }
    if ((docker volume ls --format '{{.Name}}') -contains $volume) { throw "Target volume already exists: $volume" }
}
foreach ($volume in $volumes) {
    $projectName, $volumeName = $volume -split '_', 2
    docker volume create --label "com.docker.compose.project=$projectName" `
        --label "com.docker.compose.volume=$volumeName" $volume | Out-Null
    if ($LASTEXITCODE) { throw "Could not create $volume" }
    docker run --rm --entrypoint tar --mount "type=volume,source=$volume,target=/data,volume-nocopy" `
        --mount "type=bind,source=$backup,target=/backup,readonly" $archiveImage `
        -xzf "/backup/$volume.tgz" --numeric-owner -C /data
    if ($LASTEXITCODE) { throw "Restore failed for $volume" }
}
docker compose --env-file .m4/.env -f m4/compose.yml up -d --wait
if ($LASTEXITCODE) { throw 'Langfuse failed its startup checks' }
docker compose --env-file .m5/.env -f m5/compose.yml up -d --wait
if ($LASTEXITCODE) { throw 'Product database failed its startup checks' }
```

When starting without backups, create fresh settings with the following commands. The generators preserve an existing settings file. Use the existing settings only with their matching restored volumes, or a fresh checkout for a new instance.

```powershell
$m3Python = './.tools/m3-venv/Scripts/python.exe'
& $m3Python -B -X utf8 -m m4.config
& $m3Python -B -X utf8 -m m5.config
docker compose --env-file .m4/.env -f m4/compose.yml up -d --wait
docker compose --env-file .m5/.env -f m5/compose.yml up -d --wait
```

This initializes the product database and Langfuse. See the [Langfuse template](../m4/.env.example) and [M7.1 template](../m5/.env.example) for optional non-secret settings. To republish the frozen research captures, run the commands below after Langfuse passes its health check. Original chat history, locally collected traces, and separately entered reviews require the private backups.

```powershell
$m3Python = './.tools/m3-venv/Scripts/python.exe'
& $m3Python -B -X utf8 -m m4.evaluate publish --out docs/m4-evidence
& $m3Python -B -X utf8 -m m43.evaluation publish --dir docs/m43-evidence --answers docs/m43-evidence/actual-answers.json
```

Use these publishing commands only on the fresh instance. Give the worker time to ingest the data before verification. The archived export contains automated values only. [Langfuse runbook](M4_EVALUATION_OBSERVABILITY.md) · [Human review runbook](M43_HUMAN_EVALUATION.md)

## Restore Ollama and ChromaDB

Start the Ollama Windows app, or run `ollama serve` in its own terminal. Keep it on `127.0.0.1:11434`. With no model backup, run `ollama pull gemma4:e2b` and `ollama pull bge-m3:567m-fp16`. Pull `qwen2.5:3b` if you need the older fallback agents. `gemma4:e2b` is the M7.1 chat model. Capture its `/api/tags` digest on the source before migration if you need exact model parity, since pulling the tag can yield a newer revision. Compare the required embedding and legacy model digests against the table. Recover the exact model files from backup if a pinned digest differs.

| Model | Expected digest |
| --- | --- |
| `qwen2.5:3b` | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| `bge-m3:567m-fp16` | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |

Restore the ChromaDB directories and vector cache to their original relative paths while agent processes are stopped. Keep an existing index intact until its contents are verified. The expected collections contain 86 base Ethereum chunks, 24 base Binance notes, 88 chunks in the separate M5 Ethereum index, and 41 Binance notes in the separate M7.1 index. With no backup, build in an empty local runtime using the frozen manifests. Ethereum source downloads use the pinned manifests. The two Binance indexes build from the checked-in reviewed notes. Archived evaluation metrics describe their original runs.

```powershell
(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models | Select-Object name,digest
$m3Python = './.tools/m3-venv/Scripts/python.exe'
& $m3Python -B -X utf8 -m m3_rag fetch
& $m3Python -B -X utf8 -m m3_rag build
& $m3Python -B -X utf8 -m m3_rag.binance build
& $m3Python -B -X utf8 -m m3_rag.semantic_review prepare
& $m3Python -B -X utf8 -m m5.knowledge
& $m3Python -B -X utf8 -m m71.corpus
```

## Recreate the M1 live fixture safely

The source Hardhat node holds its chain and mempool in memory. The Git archive keeps the original schema v1 dataset, the December 5 operational baseline, and the exact December 6 dataset used for the current M4.3 replay. Those files preserve prior identifiers and observed results. They are evidence files. Replaying a fresh process should reproduce transaction hashes, execution outcomes, fees and rejection structure. Block timestamps, block hashes, request identifiers and run IDs may differ, so use the new replay's own dataset whenever a check depends on the active block hash. Keep the archived datasets and their checksums intact.

On the destination, confirm ports 8545 and 8546 are free and compile with Node 22.14.0. In terminal A, create a **new** local directory and run the archived fixture supervisor. Generation runs on port 8546. The supervisor opens the read-only relay on 8545 only after the comparison step writes `promote.request`.

```powershell
$fixture = '.m4/migration-replay'
New-Item -ItemType Directory -Path $fixture -ErrorAction Stop | Out-Null
node scripts/serve-m1-baseline.mjs $fixture
```

In terminal B, wait for `.m4/migration-replay/generated.json`, then run this comparison from the repository root within the supervisor's three-minute promotion window. The supervisor has already independently verified the new fixture against its owned node. Run the read-only verifier once the relay reports `active.json`.

```powershell
@'
import json
from pathlib import Path

fixture = Path('.m4/migration-replay')
old = json.loads(Path('output/m1-m43-replay-2026-12-06/dataset.json').read_bytes())
new = json.loads((fixture / 'dataset.json').read_bytes())
fields = ('scenarioId', 'observedOutcome', 'transactionHash', 'gasUsed', 'receiptStatus', 'verifiedFailureReason')
for before, after in zip(old['rows'], new['rows'], strict=True):
    assert all(before[key] == after[key] for key in fields), before['scenarioId']
assert len(new['rows']) == 240
assert old['deployments'].keys() == new['deployments'].keys()
for name in old['deployments']:
    assert all(old['deployments'][name][key] == new['deployments'][name][key] for key in ('hash', 'address')), name
with (fixture / 'promote.request').open('x', encoding='ascii') as marker:
    marker.write('verified migration replay\n')
'@ | ./.venv/Scripts/python.exe -B -X utf8 -
if ($LASTEXITCODE) { throw 'Live fixture comparison failed' }
# After .m4/migration-replay/active.json appears
node scripts/verify.mjs .m4/migration-replay/dataset.json http://127.0.0.1:8545
```

The verifier should report 100 successful, 100 failed, 20 pending, 20 rejected, and block height 202. Keep terminal A running while testing the product. Use a `stop.request` file in that new fixture directory for a controlled stop. Live transaction-producing tests must have their own process on port 8546, so run those tests before starting the supervisor or after stopping it. Live blockchain tools use the protected read-only endpoint. Transaction-hash lookups use the PostgreSQL index.

## Restore the recorded transaction archive

Before starting FastAPI, install the byte-preserved synthetic archive from Git into the local runtime. This retains the exact 1,000 transaction hashes and their recorded receipts and failure evidence. If an archive already exists, preserve it until you have checked its verification report and decided which archive to use.

```powershell
$source = 'output/m71-transaction-archive'
$target = '.m5/transaction-archive'
$report = Get-Content -Raw (Join-Path $source 'verification.json') | ConvertFrom-Json
$hash = (Get-FileHash -Algorithm SHA256 (Join-Path $source 'dataset.json')).Hash
if ($hash -ne $report.sha256) { throw 'Recorded transaction archive checksum mismatch' }
if (Test-Path -LiteralPath $target) { throw 'Inspect the existing local transaction archive before replacing it' }
New-Item -ItemType Directory -Path $target -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath (Join-Path $source 'dataset.json'), (Join-Path $source 'verification.json') -Destination $target -ErrorAction Stop
```

The archive records are from an isolated Hardhat run. The API reads them through PostgreSQL and identifies their source in chat answers. Git also contains `scripts/expand-fixture.mjs` for creating a separate verified archive. Use the committed archive when restoring the current checkpoint.

## Start the product and verify the restored state

Use the [M7.1 startup commands](../README.md#restore-and-run-m71-on-windows) to start the API on `127.0.0.1:18085` and the Node 24 frontend on `127.0.0.1:13005`. The admin interface uses local credentials from `.m5/.env`. Check that the Langfuse URL points to `127.0.0.1:13104` and start only local services.

```powershell
$m3Python = './.tools/m3-venv/Scripts/python.exe'
Invoke-RestMethod 'http://127.0.0.1:13104/api/public/health'
& $m3Python -B -X utf8 -m m4.evaluate verify --out docs/m4-evidence
& $m3Python -B -X utf8 -m m43.evaluation verify --answers docs/m43-evidence/actual-answers.json
& $m3Python -B -X utf8 -m m34_integration --experimental-rag --json 'Show information for block 5 on the local Hardhat chain.'
```

The frozen Langfuse evidence includes 48 M4 case traces and 275 scores, plus 60 M4.3 trace roots and 409 observations. With a full backup, also confirm that the original conversations, saved reviews, and trace links appear in admin. The transaction browser should show 1,242 records when both deployment receipts are available. In a new customer conversation, check a greeting, a sourced Binance question, and an archived transaction failure. Follow the trace link from the admin panel and check the recorded spans. [Customer chat](http://127.0.0.1:13005/) · [Admin Transactions](http://127.0.0.1:13005/admin/transactions) · [M7.1 manual checks](M71_RAG_RELEVANCE.md#manual-testing) · [Historical checkpoint evidence](migration-evidence/checkpoint.json)
