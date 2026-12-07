import hashlib
import json
from pathlib import Path

from .errors import AgentError

OUTPUT = Path(__file__).resolve().parents[1] / "output"
SOURCE_REGISTRY = Path(__file__).with_name("rejection_sources.json")


def source_registry():
    try:
        return json.loads(SOURCE_REGISTRY.read_bytes())
    except (OSError, ValueError) as error:
        raise AgentError("HISTORY_UNAVAILABLE", "Historical source registry is unavailable") from error


def read_dataset(source):
    path = (OUTPUT / source["file"]).resolve()
    if not path.is_relative_to(OUTPUT):
        raise AgentError("HISTORY_INTEGRITY", "Historical source is outside the evidence directory")
    return read_verified_dataset(path, source["sha256"])


def read_verified_dataset(path, digest):
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise AgentError("HISTORY_UNAVAILABLE", "Historical evidence file is unavailable") from error
    if hashlib.sha256(raw).hexdigest() != digest:
        raise AgentError("HISTORY_INTEGRITY", "Historical evidence checksum mismatch")
    return json.loads(raw)


def rejected_attempt(identifier, run_id):
    sources = source_registry()
    if run_id is None:
        if not isinstance(identifier, str):
            raise AgentError("MISSING_RUN_ID", "Request IDs require the dataset run ID")
        source = sources["original"]
    else:
        if run_id not in sources["runs"]:
            raise AgentError("HISTORY_NOT_FOUND", "Dataset run not found")
        source = sources["runs"][run_id]
    dataset = read_dataset(source)
    for row in dataset["rows"]:
        exchange = row.get("rejectionEvidence") or {}
        request_id = exchange.get("request", {}).get("id")
        if row["observedOutcome"] != "REJECTED" or row["transactionHash"] is not None:
            continue
        if identifier != row["scenarioId"] and identifier != request_id:
            continue
        if row["rpcError"]["method"] != "eth_sendTransaction":
            raise AgentError("HISTORY_INTEGRITY", "Unexpected rejection method")
        if run_id is not None and (exchange.get("runId") != run_id
                or exchange.get("scenarioId") != row["scenarioId"]
                or request_id != exchange.get("response", {}).get("id")):
            raise AgentError("HISTORY_INTEGRITY", "Historical request and response do not correlate")
        return dataset["network"]["chainId"], {
            "scenario_id": row["scenarioId"], "run_id": run_id, "request_id": request_id,
            "rpc_code": row["rpcError"]["code"], "rpc_message": row["rpcError"]["message"],
            "rpc_method": row["rpcError"]["method"], "rpc_data": row["rpcError"].get("data"),
            "sender": row["sender"], "recipient": row["recipient"], "recorded_at": row["timestamp"],
        }
    raise AgentError("HISTORY_NOT_FOUND", "Recorded rejection not found")

