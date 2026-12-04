from eth_abi.exceptions import DecodingError

def reason_for_trace(web3, trace, transaction, receipt, catalog):
    if not isinstance(trace, dict) or trace.get("failed") is not True:
        return {"name": "UNKNOWN"}
    steps = trace.get("structLogs")
    if not isinstance(steps, list) or not steps or not isinstance(steps[-1], dict):
        return {"name": "UNKNOWN"}
    returned = trace.get("returnValue")
    if not isinstance(returned, str):
        return {"name": "UNKNOWN"}
    try:
        data = bytes.fromhex(returned.removeprefix("0x"))
    except ValueError:
        return {"name": "UNKNOWN"}
    last = steps[-1]
    if data and last.get("op") == "REVERT" and last.get("depth") == 1:
        abi = catalog.get(data[:4])
        if abi:
            name, signature, types = abi
            try:
                arguments = web3.codec.decode(types, data[4:])
                if web3.codec.encode(types, arguments) == data[4:]:
                    return {"name": name, "signature": signature,
                            "arguments": [str(value) for value in arguments]}
            except (DecodingError, ValueError):
                pass
    gas = last.get("gas")
    if (not data and last.get("op") == "JUMPI" and last.get("depth") == 1
            and type(gas) is int and 0 <= gas < 10 and type(last.get("pc")) is int
            and receipt["gasUsed"] == transaction["gas"]
            and sum(isinstance(step, dict) and step.get("depth") == 1
                    and step.get("pc") == last["pc"] for step in steps) > 1):
        return {"name": "OUT_OF_GAS"}
    return {"name": "UNKNOWN"}

