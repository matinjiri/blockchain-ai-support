import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from web3 import Web3

from m2_agent.blockchain import Blockchain
from m2_agent.classification import number
from m2_agent.errors import AgentError
from m2_agent.execution import ToolExecutor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "m2"


def snapshot(chain):
    height = number(chain.read("eth_blockNumber"))
    mined = []
    hashes = []
    for i in range(height + 1):
        block = chain.read("eth_getBlockByNumber", hex(i), False)
        hashes.append(block["hash"])
        mined.extend(block["transactions"])
    pending = chain.read("eth_getBlockByNumber", "pending", False)["transactions"]
    files = [ROOT / "output" / "m1-dataset.json", Path("D:/AI-Agent-Test/test_tools.py"),
             Path("D:/AI-Agent-Test/benchmark_results.json")]
    files.extend(sorted((ROOT / "output" / "m1-remediation").glob("**/run-*.json")))
    return {"height": height, "mined": mined, "block_hashes": hashes, "pending": pending,
            "checksums": {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}}


def save(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    chain = Blockchain()
    assert chain.verify_chain() == 31337
    state = snapshot(chain)
    original_baseline = json.loads((ROOT / "output/m1-remediation/protected-after.json").read_bytes())
    assert all(state[key] == original_baseline[key] for key in ["height", "mined", "pending"])
    save("protected-before.json", state)
    executor = ToolExecutor(chain)
    dataset = json.loads((ROOT / "output/m1-dataset.json").read_bytes())
    counts, reasons, problems, details = Counter(), Counter(), [], []
    for row in dataset["rows"]:
        expected = row["observedOutcome"]
        if row["transactionHash"] is None:
            result = executor.execute("get_rejected_attempt", {"identifier": row["scenarioId"]})
            if (result.evidence_source != "HISTORICAL_DATASET" or result.transaction_hash is not None
                    or result.facts.get("rpc_message") != row["rpcError"]["message"]):
                problems.append((row["scenarioId"], "historical evidence differs"))
        else:
            args = {"transaction_hash": row["transactionHash"]}
            result = executor.execute("analyze_transaction_failure" if expected == "FAILED"
                                      else "get_transaction_status", args)
            if expected == "FAILED":
                reason = result.failure_reason or {}
                expected_reason = row["verifiedFailureReason"]
                if (reason.get("name") != expected_reason["name"]
                    or [str(v).lower() if str(v).startswith("0x") else str(v) for v in reason.get("arguments", [])]
                    != [str(v).lower() if str(v).startswith("0x") else str(v) for v in expected_reason.get("arguments", [])]):
                    problems.append((row["scenarioId"], reason, expected_reason))
                reasons[reason.get("name", "MISSING")] += 1
            tx = executor.execute("get_transaction", args)
            if tx.transaction_status != expected or any(
                tx.facts.get(field) != value for field, value in {
                    "sender": row["sender"], "recipient": row["recipient"], "nonce": row["nonce"],
                    "block_number": row["blockNumber"], "value_wei": row["transactionValueWei"],
                    "gas_limit": int(row["gasLimit"]),
                }.items()
            ):
                problems.append((row["scenarioId"], "transaction details mismatch"))
            receipt = executor.execute("get_transaction_receipt", args)
            if receipt.transaction_status != expected or any(
                receipt.facts.get(field) != value for field, value in {
                    "receipt_status": row["receiptStatus"],
                    "gas_used": None if row["gasUsed"] is None else int(row["gasUsed"]),
                    "effective_gas_price_wei": row["effectiveGasPriceWei"],
                    "block_number": row["blockNumber"],
                }.items()
            ):
                problems.append((row["scenarioId"], "receipt details mismatch"))
            if expected in {"SUCCESS", "FAILED"}:
                fee = executor.execute("calculate_transaction_fee", args)
                if fee.facts.get("fee_wei") != row["transactionFeeWei"]:
                    problems.append((row["scenarioId"], "fee mismatch"))
        counts[str(result.transaction_status)] += 1
        if result.transaction_status != expected:
            problems.append((row["scenarioId"], result.transaction_status, expected))
        details.append({"scenario_id": row["scenarioId"], "status": result.transaction_status,
                        "reason": result.failure_reason, "duration_ms": result.duration_ms})
    unknown, malformed = dataset["lookupObservations"]
    assert executor.execute("get_transaction_status",
                            {"transaction_hash": unknown["hash"]}).transaction_status == "NOT_FOUND"
    try:
        chain.read("eth_getTransactionByHash", malformed["hash"])
        problems.append(("RPC_ERROR", "Malformed lookup unexpectedly accepted"))
    except AgentError as error:
        assert error.code == "RPC_RESPONSE"
    correlated_count = 0
    for path in sorted((ROOT / "output/m1-remediation/final-runs").glob("run-*.json")):
        new = json.loads(path.read_bytes())
        for row in new["rows"]:
            exchange = row["rejectionEvidence"]
            if exchange:
                result = executor.execute("get_rejected_attempt", {"run_id": new["runId"],
                                          "identifier": exchange["request"]["id"]})
                assert result.transaction_status == "REJECTED"
                assert result.facts["scenario_id"] == row["scenarioId"]
                assert result.transaction_hash is None
                correlated_count += 1
    first = dataset["rows"][0]
    address = Web3.to_checksum_address(first["recipient"])
    token_address = Web3.to_checksum_address(dataset["deployments"]["token"]["address"])
    token = executor.execute("get_token_balance", {"address": address, "token_address": token_address})
    balance = executor.execute("get_balance", {"address": address})
    by_number = executor.execute("get_block", {"block": first["blockNumber"]})
    by_hash = executor.execute("get_block", {"block": first["rawReceipt"]["blockHash"]})
    assert token.facts["token_base_units"] == "40" and token.facts["decimals"] == 18
    assert balance.facts["balance_wei"] == "10000000000000000000020"
    assert by_number.facts == by_hash.facts
    after = snapshot(chain)
    assert state == after
    report = {"counts": dict(counts), "failures": dict(reasons), "mismatches": problems,
              "lookups": ["NOT_FOUND", "RPC_ERROR"], "correlated_rejections": correlated_count,
              "fees_checked": 200, "transactions_and_receipts_checked": 220,
              "wallet_token_and_block_checks": 4, "mean_tool_ms": mean(row["duration_ms"] for row in details),
              "records": details}
    save("level-a.json", report)
    print(json.dumps({key: value for key, value in report.items() if key != "records"}))
    assert not problems
    assert counts == {"SUCCESS": 100, "FAILED": 100, "PENDING": 20, "REJECTED": 20}


if __name__ == "__main__":
    main()

