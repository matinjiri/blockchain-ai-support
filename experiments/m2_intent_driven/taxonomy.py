"""Reference types and deterministic intent-to-tool contracts."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Annotated, Literal
from pydantic import Field
from m2_agent.schemas import Strict

Entity = Literal["transaction", "receipt", "wallet", "token_holding", "block", "submission"]
Need = Literal[
    "sender", "recipient", "transfer", "transaction_details", "outcome",
    "execution_receipt", "gas_consumed", "price_per_gas", "paid_execution_fee",
    "failure_cause", "rejection_record", "native_holdings", "token_holdings",
    "block_details", "clarify", "unsupported",
]


class Intent(Strict):
    need: Need
    subjects: Annotated[list[str], Field(max_length=3)]
    contract: str | None = None


class Proposal(Strict):
    intents: Annotated[list[Intent], Field(min_length=1, max_length=3)]


@dataclass(frozen=True)
class Contract:
    entity: Entity
    identifier_types: frozenset[str]
    tool: str
    field: str
    missing: str
    evidence: str
    secondary: str | None = None


def tx(tool, evidence, entity="transaction"):
    return Contract(entity, frozenset({"hash"}), tool, "transaction_hash", "hash", evidence)


DETAILS = tx("get_transaction", "Matching transaction and receipt identities where mined")
RECEIPT = tx("get_transaction_receipt", "Consistent receipt with execution fields", "receipt")
CONTRACTS = MappingProxyType({
    "sender": DETAILS, "recipient": DETAILS, "transfer": DETAILS, "transaction_details": DETAILS,
    "outcome": tx("get_transaction_status", "Consistent live transaction/receipt pair or double absence"),
    "execution_receipt": RECEIPT, "gas_consumed": RECEIPT, "price_per_gas": RECEIPT,
    "paid_execution_fee": tx("calculate_transaction_fee", "Verified gas used and effective gas price"),
    "failure_cause": tx("analyze_transaction_failure", "Failed mined receipt and supported trace/ABI evidence"),
    "rejection_record": Contract("submission",frozenset({"scenario","number"}),"get_rejected_attempt",
                                 "identifier","identifier","Checksum-verified recorded submission evidence","run_id"),
    "native_holdings": Contract("wallet",frozenset({"address"}),"get_balance","address","address","Read-only native balance"),
    "token_holdings": Contract("token_holding",frozenset({"address"}),"get_token_balance","address","address",
                               "Pinned-block balanceOf and decimals results","token_address"),
    "block_details": Contract("block",frozenset({"hash","number"}),"get_block","block","block",
                              "Matching block identifier and well-formed block fields"),
})
