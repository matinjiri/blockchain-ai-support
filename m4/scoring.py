"""Use frozen labels, pinned publications and separate read-only RPC for evaluation."""
from dataclasses import dataclass
import json
from urllib.request import ProxyHandler, Request, build_opener

from m3_rag.binance_corpus import SNAPSHOT, reviewed_chunks
from m3_rag.corpus import iter_chunks, manifest
from m3_rag.sufficiency import canonical

from .langfuse import NoRedirect

CHAIN = "http://127.0.0.1:8545"
READ_ONLY = frozenset({"eth_chainId", "eth_getTransactionByHash", "eth_getTransactionReceipt", "eth_getBlockByNumber"})


class Oracle:
    def __init__(self):
        self.opener = build_opener(ProxyHandler({}), NoRedirect())
        if self.read("eth_chainId") != hex(31337):
            raise RuntimeError("The evaluation oracle requires protected chain 31337")

    def read(self, method, *params):
        if method not in READ_ONLY:
            raise ValueError("Method outside oracle read-only allowlist")
        query = {"jsonrpc": "2.0", "id": 34, "method": method, "params": params}
        request = Request(CHAIN, data=json.dumps(query).encode(), headers={"Content-Type": "application/json"})
        with self.opener.open(request, timeout=5) as response:
            reply = json.load(response)
        if reply.get("jsonrpc") != "2.0" or reply.get("id") != 34 or "error" in reply:
            raise RuntimeError("Invalid response from the independent local RPC oracle")
        return reply["result"]

    def expected(self, call):
        tool, args = call["tool"], call["arguments"]
        if tool == "get_block":
            height = args["block"]
            block = self.read("eth_getBlockByNumber", hex(height), False)
            if int(block["number"], 16) != height:
                raise RuntimeError("Oracle block does not match the requested height")
            return OracleFact(None, {"block_number": height, "block_hash": block["hash"],
                                     "block_timestamp": int(block["timestamp"], 16),
                                     "transaction_count": len(block["transactions"])})
        hash_ = args["transaction_hash"]
        tx = self.read("eth_getTransactionByHash", hash_)
        receipt = self.read("eth_getTransactionReceipt", hash_)
        if tx is None:
            if receipt is not None:
                raise RuntimeError("Oracle receipt exists for an unknown transaction")
            return OracleFact("NOT_FOUND", {})
        if tx["hash"].casefold() != hash_.casefold():
            raise RuntimeError("Oracle transaction hash mismatch")
        if receipt is None:
            if tx["blockNumber"] is not None:
                raise RuntimeError("Oracle found a mined transaction without a receipt")
            return OracleFact("PENDING", {})
        if (receipt["transactionHash"].casefold() != hash_.casefold()
                or receipt["blockHash"] != tx["blockHash"]
                or receipt["blockNumber"] != tx["blockNumber"]
                or receipt["status"] not in {"0x0", "0x1"}):
            raise RuntimeError("Oracle receipt does not match transaction")
        status = "SUCCESS" if receipt["status"] == "0x1" else "FAILED"
        used, price = int(receipt["gasUsed"], 16), int(receipt["effectiveGasPrice"], 16)
        if tool == "get_transaction_status":
            return OracleFact(status, {})
        if tool == "get_transaction_receipt":
            return OracleFact(status, {"receipt_status": int(receipt["status"], 16), "gas_used": used,
                                       "effective_gas_price_wei": str(price), "block_hash": receipt["blockHash"],
                                       "block_number": int(receipt["blockNumber"], 16),
                                       "logs_count": len(receipt["logs"])})
        if tool == "calculate_transaction_fee":
            return OracleFact(status, {"fee_wei": str(used * price)})
        raise ValueError(f"No independent oracle for {tool}")


@dataclass(frozen=True)
class OracleFact:
    status: str | None
    fields: dict

    def verifies(self, result, tool):
        return (result["tool"] == tool and result["chain_id"] == 31337
                and result["execution_status"] == "OK" and result["evidence_source"] == "LIVE_RPC"
                and result["verification_status"] == "VERIFIED"
                and result["transaction_status"] == self.status
                and all(result["facts"].get(key) == value for key, value in self.fields.items()))


def sources(root):
    return {
        "ethereum": {chunk.id: chunk.metadata for chunk in iter_chunks(root / "sources", manifest())},
        "binance": {chunk.id: chunk.metadata for chunk in reviewed_chunks(json.loads(SNAPSHOT.read_bytes()))},
    }


def valid_citations(citations, scope, answer, pins):
    if not citations:
        return None
    for citation in citations:
        metadata = pins.get(scope, {}).get(citation["chunk_id"])
        if not metadata:
            return False
        url = metadata.get("permalink", metadata["source_url"])
        if citation.get("permalink", citation["source_url"]) != url or f"]({url})" not in answer:
            return False
        for field, value in citation.items():
            if field == "chunk_id":
                continue
            expected = (metadata.get(field) or None) if field == "updated_on" else metadata.get(field)
            if field not in metadata or value != expected:
                return False
    return True


def evaluate(case, result, pins, expected_facts):
    expected_calls = case.get("tools", [])
    m2 = result["m2"] or {}
    calls = m2.get("calls", [])
    tools_expected = bool(expected_calls)
    calls_match = calls == expected_calls
    facts = m2.get("results", [])
    factual = (calls_match and len(facts) == len(expected_facts)
               and all(oracle.verifies(actual, selected["tool"]) for oracle, actual, selected in
                       zip(expected_facts, facts, expected_calls, strict=True))) if tools_expected else None
    gate = result["retrieval"] or {}
    supported = gate.get("status") == "SUPPORTED"
    expected_doc = case.get("doc")
    citations = result["citations"]
    cited = valid_citations(citations, result["scope"], result["answer"], pins)
    grounding = None
    if expected_doc:
        paired = len(citations) == len(expected_doc["sections"]) and all(
            citation["section_id"] in allowed
            for citation, allowed in zip(citations, expected_doc["sections"], strict=True))
        locale = "en" if case["register"] == "en" else "fa"
        answer = canonical(result["answer"])
        grounding = bool(supported and cited and paired and gate["intent"] == expected_doc["intent"]
                         and all(canonical(fragment) in answer for fragment in expected_doc["claims"][locale]))
    route_matches = result["route"] == case["route"] and result["scope"] == case.get("scope")
    negative = case["kind"] != "answerable"
    return {
        "routing_accuracy": route_matches,
        "tool_selection": [call["tool"] for call in calls] == [call["tool"] for call in expected_calls],
        "argument_accuracy": calls_match if expected_calls or calls else None,
        "blockchain_factual_correctness": factual,
        "citation_validity": cited,
        "evidence_grounding": grounding,
        "false_acceptance": bool(supported or calls or citations) if negative else None,
        "false_rejection": (bool(tools_expected and not factual) or bool(expected_doc and not supported))
        if not negative else None,
        "latency_ms": result["end_to_end_ms"],
    }
