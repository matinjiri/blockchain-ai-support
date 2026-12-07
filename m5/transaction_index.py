"""Import trusted fixture evidence and look up transactions in PostgreSQL."""

from datetime import UTC, datetime
from decimal import Decimal
from subprocess import SubprocessError
from time import perf_counter

from psycopg import Error as DatabaseError
from psycopg.types.json import Jsonb

from m2_agent.entities import bind_result
from m2_agent.response import fact_lines
from m2_agent.schemas import Result
from m61.agent import chain_read
from m61.contracts import HASH_TOOLS

from .transactions import PROTECTED_DATASET, load_transaction_records

SCHEMA = """
create table if not exists transaction_records (
    dataset_id text not null,
    scenario_id text not null,
    transaction_hash text unique check (transaction_hash ~ '^0x[0-9a-f]{64}$'),
    summary jsonb not null,
    evidence jsonb not null,
    primary key (dataset_id, scenario_id)
)
"""


class TransactionIndex:
    def __init__(self, store):
        self.store = store
        self.archive_unavailable = False

    def sync(self):
        records, archive_unavailable = load_transaction_records()
        with self.store.connect() as conn:
            conn.execute(SCHEMA)
            with conn.cursor() as cur:
                cur.executemany("""
                    insert into transaction_records (dataset_id, scenario_id, transaction_hash, summary, evidence)
                    values (%s, %s, %s, %s, %s)
                    on conflict (dataset_id, scenario_id) do update
                    set transaction_hash=excluded.transaction_hash, summary=excluded.summary, evidence=excluded.evidence
                    where (transaction_records.transaction_hash, transaction_records.summary, transaction_records.evidence)
                          is distinct from (excluded.transaction_hash, excluded.summary, excluded.evidence)
                """, [(record.dataset_id, record.view["id"], (record.view["hash"] or "").lower() or None,
                       Jsonb(record.view), Jsonb(record.evidence)) for record in records])
        self.archive_unavailable = archive_unavailable

    def catalog(self):
        with self.store.connect() as conn:
            conn.read_only = True
            rows = [row["summary"] for row in conn.execute("select summary from transaction_records")]
        rows.sort(key=lambda row: (row["source"] == "archive", row["block"] is not None,
                                  row["block"] or 0, row["id"]), reverse=True)
        return {"chain_id": 31337, "rows": rows, "archive_unavailable": self.archive_unavailable}

    def lookup(self, hashes, rejections):
        with self.store.connect() as conn:
            conn.read_only = True
            conn.execute("set local statement_timeout = '2s'")
            rows = conn.execute("""
                select dataset_id, scenario_id, transaction_hash, summary, evidence
                from transaction_records
                where transaction_hash = any(%s::text[])
                   or (dataset_id = %s and scenario_id = any(%s::text[]) and transaction_hash is null)
            """, (hashes, PROTECTED_DATASET, rejections)).fetchall()
        return {row["transaction_hash"] or row["scenario_id"]: row for row in rows}

    def read(self, calls, locale, deadline):
        if perf_counter() >= deadline:
            raise TimeoutError("Transaction lookup deadline exhausted")
        indexed = {}
        other = []
        for position, call in enumerate(calls):
            tool, args = call["tool"], call["arguments"]
            if tool in HASH_TOOLS:
                indexed[position] = args["transaction_hash"].lower()
            elif tool == "get_rejected_attempt" and set(args) == {"identifier"} and isinstance(args["identifier"], str):
                indexed[position] = args["identifier"]
            else:
                # Balances, blocks, and explicitly scoped historical rejection runs retain their readers.
                other.append((position, call))

        rows = [None] * len(calls)
        if indexed:
            keys = set(indexed.values())
            try:
                hits = self.lookup([key for key in keys if key.startswith("0x")],
                                   [key for key in keys if not key.startswith("0x")])
            except DatabaseError:
                for position in indexed:
                    rows[position] = tool_row(calls[position], locale, "TRANSACTION_DB",
                                              error="TRANSACTION_INDEX_UNAVAILABLE")
            else:
                for position, key in indexed.items():
                    rows[position] = indexed_row(calls[position], hits.get(key), locale)
        if other:
            try:
                live_rows = chain_read([call for _, call in other], locale, deadline)
            except (OSError, SubprocessError, ValueError, KeyError, TypeError):
                live_rows = [tool_row(call, locale, None, error="CHAIN_LOOKUP_UNAVAILABLE") for _, call in other]
            for (position, _), row in zip(other, live_rows, strict=True):
                rows[position] = row
        return rows


def eth(wei):
    if wei is None:
        return None
    return format(Decimal(f"{wei}e-18"), "f").rstrip("0").rstrip(".")


def indexed_row(call, record, locale):
    tool = call["tool"]
    if record is None:
        return tool_row(call, locale, "TRANSACTION_DB", status="NOT_FOUND")
    row, raw = record["summary"], record["evidence"]
    status = row["status"]
    facts = {"record_source": "archive" if row["source"] == "archive" else "protected",
             "scenario_id": row["id"], "block_number": row["block"], "recorded_at": row["timestamp"]}
    if row["source"] == "archive":
        facts["run_id"] = record["dataset_id"]
    if status == "UNVERIFIED":
        return tool_row(call, locale, "TRANSACTION_DB", facts=facts, error="RECEIPT_UNAVAILABLE")
    if tool == "get_transaction":
        facts.update(sender=row["sender"], recipient=row["recipient"], value_wei=row["value_wei"],
                     value_eth=eth(row["value_wei"]), gas_limit=raw.get("gasLimit"), nonce=raw.get("nonce"))
    elif tool == "get_transaction_receipt":
        receipt = raw.get("rawReceipt") or {}
        receipt_facts = raw.get("receipt_facts") or {}
        facts.update(receipt_status=row["receipt_status"], gas_used=row["gas_used"], sender=row["sender"], recipient=row["recipient"],
                     effective_gas_price_wei=raw.get("effectiveGasPriceWei") or receipt_facts.get("effective_gas_price_wei"),
                     block_hash=receipt.get("blockHash") or receipt_facts.get("block_hash"),
                     logs_count=len(receipt["logs"]) if "logs" in receipt else receipt_facts.get("logs_count"),
                     contract_address=receipt.get("contractAddress") or receipt_facts.get("contract_address"))
    elif tool == "calculate_transaction_fee":
        facts.update(fee_wei=row["fee_wei"], fee_eth=eth(row["fee_wei"]), gas_used=row["gas_used"])
    elif tool == "get_rejected_attempt":
        error = raw["rpcError"]
        facts.update(sender=row["sender"], recipient=row["recipient"], rpc_code=error["code"], rpc_message=error["message"])
    failure = raw.get("verifiedFailureReason") if status == "FAILED" else None
    if failure and failure["name"] in {"ERC20InsufficientBalance", "ERC20InsufficientAllowance"}:
        _, available, required = failure["arguments"]
        key = "available_balance_units" if failure["name"] == "ERC20InsufficientBalance" else "available_allowance_units"
        facts.update({key: available, "required_token_units": required})
    return tool_row(call, locale, "TRANSACTION_DB", status=status, facts=facts, failure=failure)


def tool_row(call, locale, source, *, status=None, facts=None, failure=None, error=None):
    result = Result(tool=call["tool"], transaction_hash=call["arguments"].get("transaction_hash", "").lower() or None,
                    chain_id=31337, transaction_status=status, execution_status="ERROR" if error else "OK",
                    verification_status="UNAVAILABLE" if error else "UNKNOWN" if status == "NOT_FOUND" else "RECORDED",
                    evidence_source=source, facts=facts or {}, failure_reason=failure, error_code=error,
                    observed_at=datetime.now(UTC), duration_ms=0.0)
    result = result.model_copy(update={"entity": bind_result(result, call["arguments"])})
    return {"data": result.model_dump(mode="json"), "text": "\n".join(fact_lines([result], locale))}
