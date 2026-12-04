from dataclasses import dataclass
import json


@dataclass(frozen=True)
class BoundEvidence:
    kind: str
    identifiers: tuple[str, ...]
    chain_id: int | None
    execution_id: str
    source: str | None
    verification: str
    payload: str


def bind_result(result, arguments):
    facts = result.facts
    if result.transaction_hash:
        kind, identifiers = "transaction", (result.transaction_hash.lower(),)
    elif result.tool == "get_token_balance":
        kind, identifiers = "token", tuple(arguments[key].lower() for key in ("address", "token_address") if key in arguments)
    elif result.tool == "get_balance":
        kind, identifiers = "wallet", tuple(str(arguments[key]).lower() for key in ("address",) if key in arguments)
    elif result.tool == "get_block":
        kind, identifiers = "block", (str(facts.get("block_hash", arguments.get("block", ""))).lower(),)
    elif result.tool == "get_rejected_attempt":
        kind, identifiers = "rejection", tuple(str(value) for value in
            (facts.get("run_id", arguments.get("run_id")), facts.get("scenario_id", arguments.get("identifier"))) if value is not None)
    else:
        kind, identifiers = "tool", (result.tool,)
    payload = json.dumps({"facts": facts, "status": result.transaction_status,
                          "failure": result.failure_reason, "error": result.error_code},
                         ensure_ascii=True, separators=(",", ":"))
    return BoundEvidence(kind, identifiers, result.chain_id, result.execution_id,
                         result.evidence_source, result.verification_status, payload)
