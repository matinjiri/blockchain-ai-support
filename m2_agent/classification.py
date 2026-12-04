import re

from .errors import AgentError
from .validation import ADDRESS, HASH

QUANTITY = r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)"
DATA = r"0x(?:[0-9a-fA-F]{2})*"


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def number(value):
    if not matches(QUANTITY, value) or len(value) > 66:
        raise ValueError("Malformed RPC quantity")
    return int(value, 16)


def require(condition, message):
    if not condition:
        raise AgentError("INCONSISTENT_LOOKUP", message)


def quantity(obj, key):
    try:
        return number(obj.get(key))
    except ValueError as error:
        raise AgentError("RPC_RESPONSE", f"Invalid or missing {key}") from error


def validate_transaction(tx_hash, tx, chain_id):
    require(isinstance(tx, dict), "Transaction is missing or malformed")
    require(matches(HASH, tx.get("hash")) and tx["hash"].lower() == tx_hash.lower(), "Transaction hash mismatch")
    require(matches(ADDRESS, tx.get("from")) and "to" in tx and
            (tx["to"] is None or matches(ADDRESS, tx["to"])), "Invalid transaction parties")
    for key in ("value", "gas", "nonce"):
        quantity(tx, key)
    require(matches(DATA, tx.get("input")), "Invalid transaction calldata")
    require({"blockNumber", "blockHash", "transactionIndex"} <= tx.keys(), "Missing transaction block fields")
    if tx["blockNumber"] is None:
        require(tx["blockHash"] is None and tx["transactionIndex"] is None, "Contradictory pending block fields")
    else:
        quantity(tx, "blockNumber")
        quantity(tx, "transactionIndex")
        require(matches(HASH, tx["blockHash"]), "Invalid transaction block hash")
    if tx.get("chainId") is not None:
        require(quantity(tx, "chainId") == chain_id, "Transaction chain ID mismatch")


def validate_fee_fields(tx, receipt, chain_id):
    kind = quantity(tx, "type")
    require(kind in {0, 1, 2}, "Unsupported transaction fee type")
    if kind:
        require(quantity(tx, "chainId") == chain_id, "Typed transaction chain ID mismatch")
    quoted = quantity(tx, "gasPrice")
    if kind == 2:
        cap = quantity(tx, "maxFeePerGas")
        tip = quantity(tx, "maxPriorityFeePerGas")
        require(tip <= cap and quoted <= cap, "Invalid dynamic fee caps")
    if receipt is None:
        return
    require(quantity(receipt, "type") == kind, "Receipt transaction type mismatch")
    effective = quantity(receipt, "effectiveGasPrice")
    require(effective == quoted, "Effective gas price contradicts the mined transaction")


def verify_pair(tx_hash, tx, receipt, chain_id=31337):
    require(matches(HASH, tx_hash), "Invalid requested transaction hash")
    if tx is None and receipt is None:
        return "NOT_FOUND"
    validate_transaction(tx_hash, tx, chain_id)
    if receipt is None and tx["blockNumber"] is None:
        validate_fee_fields(tx, None, chain_id)
        return "PENDING"
    require(isinstance(receipt, dict) and tx["blockNumber"] is not None, "Mined receipt is missing or conflicts with pending state")
    for rk, tk in (("transactionHash", "hash"), ("blockHash", "blockHash"),
                   ("from", "from"), ("to", "to"), ("blockNumber", "blockNumber"),
                   ("transactionIndex", "transactionIndex")):
        actual, expected = receipt.get(rk), tx[tk]
        require(rk in receipt and (actual.lower() if isinstance(actual, str) else actual)
                == (expected.lower() if isinstance(expected, str) else expected), f"Receipt {rk} mismatch")
    require(receipt.get("status") in ("0x0", "0x1"), "Unsupported receipt status")
    gas_used = quantity(receipt, "gasUsed")
    require(0 < gas_used <= quantity(tx, "gas"), "Receipt gas used exceeds the transaction gas limit or is zero")
    require(quantity(receipt, "cumulativeGasUsed") >= gas_used, "Cumulative gas is below receipt gas used")
    require(isinstance(receipt.get("logs"), list) and "contractAddress" in receipt and
            (receipt["contractAddress"] is None or matches(ADDRESS, receipt["contractAddress"])), "Invalid receipt logs or contract address")
    validate_fee_fields(tx, receipt, chain_id)
    return "SUCCESS" if receipt["status"] == "0x1" else "FAILED"


def classify(tx_hash, transaction, receipt):
    try:
        return verify_pair(tx_hash, transaction, receipt)
    except AgentError:
        return "RPC_ERROR"


def units(value, decimals):
    if decimals == 0:
        return str(value)
    whole, fraction = divmod(value, 10**decimals)
    suffix = str(fraction).zfill(decimals).rstrip("0")
    return f"{whole}.{suffix}" if suffix else str(whole)
