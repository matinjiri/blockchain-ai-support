"""Admin views of the protected local fixture and its deployment receipts."""

from collections import Counter
from dataclasses import dataclass
import json
from subprocess import SubprocessError
from time import perf_counter

from m2_agent.errors import AgentError
from m2_agent.history import read_dataset, read_verified_dataset, source_registry
from m61.agent import chain_read

from .config import RUNTIME

TRANSACTION_ARCHIVE = RUNTIME / "transaction-archive"
PROTECTED_DATASET = "protected"


@dataclass(frozen=True)
class FixtureRecord:
    dataset_id: str
    view: dict
    evidence: dict

FIXTURE_FIELDS = {
    "id": "scenarioId", "scenario": "scenario", "status": "observedOutcome",
    "hash": "transactionHash", "block": "blockNumber", "sender": "sender",
    "recipient": "recipient", "contract": "contractAddress", "value_wei": "transactionValueWei",
    "fee_wei": "transactionFeeWei", "gas_used": "gasUsed", "receipt_status": "receiptStatus",
    "timestamp": "timestamp",
}
TOKEN_TRANSFER_SCENARIOS = frozenset({
    "token-transfer", "approved-token-transfer", "insufficient-token-balance", "insufficient-allowance",
})


def transaction_kind(row):
    # The fixture also labels token transfers attempted through TransactionScenarios.pull.
    if row["scenario"] in TOKEN_TRANSFER_SCENARIOS:
        return "token_transfer"
    if row["contractAddress"] or row["request"].get("data", "0x") != "0x":
        return "contract_call"
    if row["recipient"] and int(row["transactionValueWei"]) > 0:
        return "eth_transfer"
    return "other"


def fixture_row(row, *, source="fixture"):
    reason = row.get("verifiedFailureReason") or {}
    error = row.get("rpcError") or {}
    return {**{name: row[field] for name, field in FIXTURE_FIELDS.items()}, "source": source, "kind": transaction_kind(row),
            "failure_reason": reason.get("name"), "rpc_message": error.get("message")}


def deployment_rows(deployments):
    items = list(deployments.items())
    if not items:
        return []
    calls = [{"tool": "get_transaction_receipt", "arguments": {"transaction_hash": row["hash"]}}
             for _, row in items]
    try:
        results = [row["data"] for row in chain_read(calls, "en", perf_counter() + 5)]
    except (OSError, SubprocessError, ValueError, KeyError, TypeError, AgentError):
        results = [{} for _ in items]
    rows = []
    for (name, deployment), result in zip(items, results, strict=True):
        facts = result.get("facts") or {}
        verified = (result.get("verification_status") == "VERIFIED" and result.get("execution_status") == "OK"
                    and result.get("transaction_status") == "SUCCESS"
                    and result.get("transaction_hash") == deployment["hash"].lower()
                    and (facts.get("contract_address") or "").lower() == deployment["address"].lower())
        row = dict.fromkeys(FIXTURE_FIELDS)
        row.update(id=f"deployment-{name}", scenario=f"deploy-{name}", hash=deployment["hash"],
                   contract=deployment["address"], status="UNVERIFIED" if not verified else "SUCCESS",
                   source="unavailable" if not verified else "live", kind="contract_deployment",
                   failure_reason=None, rpc_message=None)
        if verified:
            row.update(block=facts["block_number"], sender=facts["sender"], recipient=facts["recipient"],
                       gas_used=str(facts["gas_used"]), receipt_status=facts["receipt_status"],
                       fee_wei=str(facts["gas_used"] * int(facts["effective_gas_price_wei"])))
        rows.append(FixtureRecord(PROTECTED_DATASET, row, {"receipt_facts": facts} if verified else {}))
    return rows


def archived_rows():
    try:
        report = json.loads((TRANSACTION_ARCHIVE / "verification.json").read_bytes())
    except FileNotFoundError:
        return []
    dataset = read_verified_dataset(TRANSACTION_ARCHIVE / "dataset.json", report["sha256"])
    counts = {"SUCCESS": 800, "FAILED": 200}
    if (dataset["network"]["chainId"] != 31337 or dataset["profile"] != "additional-mined-v1"
            or dataset["profile"] != report["profile"] or dataset["runId"] != report["runId"]
            or report["protectedUnchanged"] is not True
            or report["distinctFromProtected"] is not True
            or Counter(row["observedOutcome"] for row in dataset["rows"]) != counts):
        raise ValueError("Unexpected isolated archive evidence")
    return [FixtureRecord(dataset["runId"], fixture_row(row, source="archive"), row) for row in dataset["rows"]]


def load_transaction_records():
    dataset = read_dataset(source_registry()["original"])
    if dataset["network"]["chainId"] != 31337:
        raise ValueError("Expected the protected local fixture")
    rows = [FixtureRecord(PROTECTED_DATASET, fixture_row(row), row) for row in dataset["rows"]]
    rows.extend(deployment_rows(dataset["deployments"]))
    archive_unavailable = False
    try:
        archived = archived_rows()
        original = {record.view["hash"] for record in rows}
        extra = {record.view["hash"] for record in archived}
        if len(extra) != len(archived) or original & extra:
            raise ValueError("Overlapping protected and archived hashes")
        rows.extend(archived)
    except (AgentError, OSError, KeyError, TypeError, ValueError):
        archive_unavailable = True
    return rows, archive_unavailable
