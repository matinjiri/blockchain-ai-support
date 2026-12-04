import logging
from datetime import UTC, datetime
from time import perf_counter

from eth_abi.exceptions import DecodingError
from pydantic import ValidationError
from web3 import Web3

from .classification import matches, number, units, verify_pair, validate_transaction
from .errors import AgentError
from .entities import bind_result
from .catalog import error_catalog
from .failure import reason_for_trace
from .history import rejected_attempt
from .registry import TOOLS
from .schemas import Result
from .validation import ADDRESS, HASH


def money(name, wei):
    return {f"{name}_wei": str(wei), f"{name}_eth": units(wei, 18)}


class ToolExecutor:
    def __init__(self, chain):
        self.chain = chain
        self.catalog = error_catalog()
        self.handlers = {
            "get_transaction": self.transaction,
            "get_transaction_receipt": self.receipt,
            "get_transaction_status": self.status,
            "get_balance": self.balance,
            "get_token_balance": self.token_balance,
            "get_block": self.block,
            "calculate_transaction_fee": self.fee,
            "analyze_transaction_failure": self.failure,
        }

    def execute(self, tool, arguments):
        start = perf_counter()
        metadata = {}
        args = {}
        try:
            spec = TOOLS.get(tool)
            if spec is None:
                raise AgentError("UNKNOWN_TOOL", "Requested tool is not registered")
            args = spec.schema.model_validate(arguments).model_dump()
            if "transaction_hash" in args:
                metadata["transaction_hash"] = args["transaction_hash"].lower()
            if tool == "get_rejected_attempt":
                metadata["evidence_source"] = "HISTORICAL_DATASET"
                chain, facts = rejected_attempt(**args)
                metadata.update(chain_id=chain, transaction_status="REJECTED", facts=facts,
                                verification_status="RECORDED")
            else:
                metadata["evidence_source"] = "LIVE_RPC"
                metadata["chain_id"] = self.chain.verify_chain()
                metadata.update(self.handlers[tool](**args))
            metadata.setdefault("verification_status", "VERIFIED")
            metadata["execution_status"] = "OK"
        except ValidationError:
            metadata.update(execution_status="ERROR", verification_status="UNAVAILABLE",
                            error_code="INVALID_ARGUMENTS", error_details="Tool arguments failed validation")
        except (AgentError, ValueError, KeyError, TypeError, DecodingError) as error:
            metadata.update(execution_status="ERROR", verification_status="UNAVAILABLE",
                            error_code=getattr(error, "code", "RPC_RESPONSE"),
                            error_details=str(error) if isinstance(error, AgentError) else "Malformed RPC evidence")
            if "transaction_hash" in metadata:
                metadata["transaction_status"] = "RPC_ERROR"
                tx = getattr(error, "transaction", None)
                try:
                    validate_transaction(metadata["transaction_hash"], tx, metadata["chain_id"])
                except (AgentError, KeyError):
                    pass
                else:
                    metadata["partial_observation"] = {
                        "observed_transaction_hash": tx["hash"], "observed_sender": tx["from"],
                        "observed_recipient": tx["to"], "observed_block_number": tx["blockNumber"],
                    }
        except Exception as error:
            logging.getLogger(__name__).error("Unexpected failure in registered tool %s (%s)", tool, type(error).__name__)
            metadata.update(execution_status="ERROR", verification_status="UNAVAILABLE",
                            error_code="TOOL_INTERNAL", error_details="Tool execution failed unexpectedly")
            if "transaction_hash" in metadata:
                metadata["transaction_status"] = "RPC_ERROR"
        result = Result(tool=tool, observed_at=datetime.now(UTC),
                        duration_ms=round((perf_counter() - start) * 1000, 3), **metadata)
        return result.model_copy(update={"entity": bind_result(result, args)})

    def lookup(self, tx_hash):
        tx, receipt = self.chain.lookup(tx_hash)
        try:
            status = verify_pair(tx_hash, tx, receipt)
        except AgentError as error:
            error.transaction = tx
            raise
        return tx, receipt, status

    def status(self, transaction_hash):
        _, _, status = self.lookup(transaction_hash)
        return {"transaction_status": status}

    def transaction(self, transaction_hash):
        tx, _, status = self.lookup(transaction_hash)
        facts = {} if tx is None else {
            "sender": tx["from"], "recipient": tx["to"], "block_number": (
                number(tx["blockNumber"]) if tx["blockNumber"] is not None else None),
            "nonce": number(tx["nonce"]), "gas_limit": number(tx["gas"]),
            **money("value", number(tx["value"])),
        }
        return {"transaction_status": status, "facts": facts}

    def receipt(self, transaction_hash):
        _, receipt, status = self.lookup(transaction_hash)
        facts = {} if receipt is None else {
            "receipt_status": number(receipt["status"]), "gas_used": number(receipt["gasUsed"]),
            "effective_gas_price_wei": str(number(receipt["effectiveGasPrice"])),
            "block_number": number(receipt["blockNumber"]), "block_hash": receipt["blockHash"],
            "logs_count": len(receipt["logs"]), "sender": receipt["from"], "recipient": receipt["to"],
            "contract_address": receipt["contractAddress"],
        }
        return {"transaction_status": status, "facts": facts}

    def fee(self, transaction_hash):
        _, receipt, status = self.lookup(transaction_hash)
        if receipt is None:
            return {"transaction_status": status, "verification_status": "UNAVAILABLE"}
        gas, price = number(receipt["gasUsed"]), number(receipt["effectiveGasPrice"])
        return {"transaction_status": status, "facts": {
            "gas_used": gas, "effective_gas_price_wei": str(price), **money("fee", gas * price)}}

    def balance(self, address):
        value = number(self.chain.read("eth_getBalance", address, "latest"))
        return {"facts": {"address": address, **money("balance", value)}}

    def token_balance(self, address, token_address):
        # Pin both calls and the code check to the same block.
        height = hex(number(self.chain.read("eth_blockNumber")))
        code = self.chain.read("eth_getCode", token_address, height)
        if not matches(r"0x(?:[0-9a-fA-F]{2})+", code):
            raise AgentError("NO_TOKEN_CODE", "Token address has no deployed contract code")
        def uint_call(signature, types, args, output_type):
            selector = Web3.keccak(text=signature)[:4]
            data = bytes(selector) + self.chain.web3.codec.encode(types, args)
            returned = self.chain.read("eth_call", {"to": token_address, "data": "0x" + data.hex()}, height)
            if not matches(r"0x[0-9a-fA-F]{64}", returned):
                raise AgentError("TOKEN_ABI", "Token returned an invalid ABI word")
            return self.chain.web3.codec.decode([output_type], bytes.fromhex(returned[2:]))[0]
        amount = uint_call("balanceOf(address)", ["address"], [address], "uint256")
        decimals = uint_call("decimals()", [], [], "uint8")
        return {"facts": {"address": address, "token_address": token_address,
                          "block_number": number(height), "decimals": decimals,
                          "token_base_units": str(amount), "token_balance": units(amount, decimals)}}

    def block(self, block):
        method, query = ("eth_getBlockByNumber", hex(block)) if isinstance(block, int) else (
            "eth_getBlockByHash", block)
        raw = self.chain.read(method, query, False)
        if raw is None:
            raise AgentError("BLOCK_NOT_FOUND", "Block was not found")
        if not matches(HASH, raw["hash"]) or not isinstance(raw["transactions"], list) or not all(
            matches(HASH, item) for item in raw["transactions"]
        ):
            raise AgentError("RPC_RESPONSE", "Malformed block evidence")
        if len({item.lower() for item in raw["transactions"]}) != len(raw["transactions"]):
            raise AgentError("RPC_RESPONSE", "Duplicate transaction hashes in block evidence")
        height = number(raw["number"])
        if (height != block if isinstance(block, int) else raw["hash"].lower() != block.lower()):
            raise AgentError("RPC_RESPONSE", "Returned block did not match requested identifier")
        return {"facts": {"block_number": height, "block_hash": raw["hash"],
                          "block_timestamp": number(raw["timestamp"]),
                          "transaction_count": len(raw["transactions"])}}

    def failure(self, transaction_hash):
        tx, receipt, status = self.lookup(transaction_hash)
        if status != "FAILED":
            return {"transaction_status": status}
        try:
            trace = self.chain.read("debug_traceTransaction", transaction_hash,
                                    {"disableMemory": True, "disableStack": True, "disableStorage": True})
            returned = trace.get("returnValue") if isinstance(trace, dict) else None
            catalog = self.catalog.generic
            if isinstance(returned, str) and returned.removeprefix("0x") and not returned.removeprefix("0x").startswith("08c379a0"):
                catalog = self.catalog.resolvable(self.chain, tx)
            reason = reason_for_trace(self.chain.web3, trace, tx, receipt, catalog)
        except AgentError:
            reason = {"name": "UNKNOWN"}
        return {"transaction_status": status, "failure_reason": reason,
                "error_details": ("Unavailable local ABI: " + ", ".join(self.catalog.missing))
                    if reason["name"] == "UNKNOWN" and self.catalog.missing else None,
                "verification_status": "UNKNOWN" if reason["name"] == "UNKNOWN" else "VERIFIED"}




