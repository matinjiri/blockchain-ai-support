from dataclasses import dataclass
import json
from pathlib import Path

from eth_abi.exceptions import DecodingError
from web3 import Web3

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
CONTRACTS = ("TestToken", "TransactionScenarios")
GENERIC_NAME = "Error"


@dataclass(frozen=True)
class Catalog:
    generic: dict
    contracts: dict
    missing: tuple[str, ...]

    def resolvable(self, chain, tx):
        height = tx["blockNumber"]
        target = tx["to"]
        known = dict(self.generic)
        if target is None or not self.contracts:
            return known
        code = chain.read("eth_getCode", target, height)
        for contract, (runtime, holes, errors) in self.contracts.items():
            if not runtime_matches(code, runtime, holes):
                continue
            known.update(errors)
            if contract == "TransactionScenarios" and "TestToken" in self.contracts:
                token_lookup = chain.read("eth_call", {"to": target, "data": "0x" +
                    bytes(Web3.keccak(text="token()")[:4]).hex()}, height)
                if isinstance(token_lookup, str) and token_lookup.startswith("0x" + "0" * 24) and len(token_lookup) == 66:
                    token_code = chain.read("eth_getCode", "0x" + token_lookup[-40:], height)
                    token_runtime, token_holes, token_errors = self.contracts["TestToken"]
                    if runtime_matches(token_code, token_runtime, token_holes):
                        known.update(token_errors)
            break
        return known


def runtime_matches(code, target, holes):
    if not isinstance(code, str) or not code.startswith("0x") or len(code) != len(target):
        return False
    normalized = code.lower()
    for start, length in holes:
        start = 2 + 2 * start
        end = start + 2 * length
        normalized = normalized[:start] + target[start:end] + normalized[end:]
    return normalized == target


def selectors(entries):
    result = {}
    for item in entries:
        types = [arg["type"] for arg in item["inputs"]]
        signature = f"{item['name']}({','.join(types)})"
        result[bytes(Web3.keccak(text=signature)[:4])] = (item["name"], signature, types)
    return result


def error_catalog(root=ARTIFACTS):
    generic = selectors([{"name": GENERIC_NAME, "inputs": [{"type": "string"}]}])
    contracts, missing = {}, []
    compiler_outputs = []
    for path in sorted((root / "build-info").glob("*.output.json")):
        try:
            compiler_outputs.append(json.loads(path.read_bytes())["output"]["contracts"])
        except (OSError, ValueError, KeyError):
            continue
    for name in CONTRACTS:
        try:
            artifact = json.loads((root / "contracts" / f"{name}.sol" / f"{name}.json").read_bytes())
            template = artifact["deployedBytecode"].lower()
            runtime = next(item[name]["evm"]["deployedBytecode"] for output in compiler_outputs
                           for source, item in output.items() if source.endswith(f"/{name}.sol") and name in item
                           and "0x" + item[name]["evm"]["deployedBytecode"]["object"].lower() == template)
            holes = tuple((ref["start"], ref["length"]) for group in runtime.get("immutableReferences", {}).values()
                          for ref in group)
            errors = selectors(item for item in artifact["abi"] if item["type"] == "error")
            contracts[name] = template, holes, errors
        except (OSError, ValueError, KeyError, StopIteration):
            missing.append(name)
    return Catalog(generic, contracts, tuple(missing))

