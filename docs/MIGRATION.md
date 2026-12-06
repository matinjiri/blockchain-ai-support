# Windows migration and restoration

This checkpoint preserves M1 through M5, the legacy M0 rerun, the two M1 fixture datasets, the evaluation records, and the M5 product-testing fixes. Run the steps from a fresh checkout on the destination. The source machine was checked on December 6, 2026. **Production remains NO-GO.**

## Data to move separately

Git contains code, manifests, locks, reports, both blockchain fixture datasets, the frozen reviews, and the two privacy-filtered M4 evaluation trace batches. A clone alone restores the recorded research evidence. The following items are needed to reproduce the current local service state.

| Data | Current location | What the backup preserves |
| --- | --- | --- |
| M5 product database | Docker volume `blockchain-m5_product` | Customer conversations, turn results, the imported review queue, and future human reviews. Checkpoint readback found 45 conversations, 51 turns, 60 imported cases, and zero saved human reviews. |
| Langfuse database and object store | `blockchain-m4_postgres`, `blockchain-m4_clickhouse`, `blockchain-m4_objects`, `blockchain-m4_redis` | Project identity, traces, dataset runs, scores, raw event objects and queue state. Move these four volumes together. |
| Local settings | `.m4/.env` and `.m5/.env` | Docker passwords, Langfuse API and encryption keys, and local admin/session settings. Move privately with the matching volumes. Fresh settings are generated for empty environments. |
| Retrieval files | `.m3/sources`, `.m3/chroma`, `.m3/binance-chroma`, `.m3/semantic-intent-vectors.json`, `.m5/ethereum-knowledge` | The exact source cache, embeddings, index data, and intent prototypes. Archive whole index directories after all local agents and evaluations close so SQLite and index files are captured together. |
| Ollama model store | `%USERPROFILE%\.ollama\models` unless `OLLAMA_MODELS` points elsewhere | Copy the model store with its `blobs`, `manifests`, and `manifests-v2` directories, or pull and verify the two pinned models. Copy the `models` directory only. |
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

When restoring without volumes, run the two setup commands `python -m m4.config` and `python -m m5.config` from the M3 environment, then launch both Compose stacks. This creates a fresh product database and Langfuse project. To republish the frozen research captures on the clean Langfuse instance after the health check, use the commands below. Original product chat history, ad hoc product traces, and separately entered reviews require the private backups.

```powershell
$m3Python = './.tools/m3-venv/Scripts/python.exe'
& $m3Python -B -X utf8 -m m4.evaluate publish --out docs/m4-evidence
& $m3Python -B -X utf8 -m m43.evaluation publish --dir docs/m43-evidence --answers docs/m43-evidence/actual-answers.json
```

Use these publishing commands only on the fresh instance. Give the worker time to ingest the data before verification. The archived export contains automated values only. [Langfuse runbook](M4_EVALUATION_OBSERVABILITY.md) · [Human review runbook](M43_HUMAN_EVALUATION.md)

## Restore Ollama and ChromaDB

Start Ollama at `127.0.0.1:11434` after restoring the model directory. In place of copying, pull `qwen2.5:3b` and `bge-m3:567m-fp16`. Compare the full digests returned by `/api/tags` before starting the agent. Treat any mismatch as a missing pinned model and recover it from the old model store.

| Model | Expected digest |
| --- | --- |
| `qwen2.5:3b` | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| `bge-m3:567m-fp16` | `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |

Restore the ChromaDB directories and vector cache while agent processes are stopped. The expected collections contain 86 Ethereum chunks, 24 Binance chunks, and 88 chunks in the separate M5 Ethereum index. If the retrieval backup is unavailable, build in a fresh checkout using the frozen manifests. Regenerated embeddings remain separately reproducible, and the archived metrics describe their original runs.

```powershell
(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models | Select-Object name,digest
$m3Python = './.tools/m3-venv/Scripts/python.exe'
& $m3Python -B -X utf8 -m m3_rag fetch
& $m3Python -B -X utf8 -m m3_rag build
& $m3Python -B -X utf8 -m m3_rag.binance build
& $m3Python -B -X utf8 -m m3_rag.semantic_review prepare
& $m3Python -B -X utf8 -m m5.knowledge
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

The verifier should report 100 successful, 100 failed, 20 pending, 20 rejected, and block height 202. Keep terminal A running while testing the product. Use a `stop.request` file in that new fixture directory for a controlled stop. Live transaction-producing tests must have their own process on port 8546, so run those tests before starting the supervisor or after stopping it. The nine product tools use only the protected read-only endpoint.

## Start the product and verify the restored state

Use the [M5 startup commands](M5_PRODUCT_INTERFACE.md#start-the-application-on-windows) to start the API on `127.0.0.1:18085` and the Node 24 frontend on `127.0.0.1:13005`. The admin interface uses local credentials from `.m5/.env`. Check that the Langfuse URL points to `127.0.0.1:13104` and start only local services.

```powershell
$m3Python = './.tools/m3-venv/Scripts/python.exe'
Invoke-RestMethod 'http://127.0.0.1:13104/api/public/health'
& $m3Python -B -X utf8 -m m4.evaluate verify --out docs/m4-evidence
& $m3Python -B -X utf8 -m m43.evaluation verify --answers docs/m43-evidence/actual-answers.json
& $m3Python -B -X utf8 -m m34_integration --experimental-rag --json 'Show information for block 5 on the local Hardhat chain.'
```

Expect 48 M4 case traces and 275 scores, 60 M4.3 trace roots and 409 observations, and a verified local block result. With the full backup, check that saved conversations and their trace links appear in admin, and that no human scores were added. In customer chat, check an English greeting and Persian ERC-721 and ETH transfer questions. Verify citation links and language direction. [Customer chat](http://127.0.0.1:13005/) · [Admin](http://127.0.0.1:13005/admin) · [Product test findings](M5_PRODUCT_TESTING.md) · [Checkpoint evidence](migration-evidence/checkpoint.json)
