import json
import time
import statistics
from ollama import Client

client = Client(
    host="http://127.0.0.1:11434",
    trust_env=False,
    timeout=120
)

MODEL = "qwen2.5:3b"

TX_FAILED = "0x" + "a1" * 32
TX_SUCCESS = "0x" + "b2" * 32
TX_UNKNOWN = "0x" + "c3" * 32

WALLET_A = "0x" + "d4" * 20
WALLET_B = "0x" + "e5" * 20
WALLET_UNKNOWN = "0x" + "f6" * 20


def get_transaction(tx_hash: str) -> str:
    """Retrieve transaction status and details.

    Args:
        tx_hash: Ethereum transaction hash.
    """
    data = {
        TX_FAILED: {
            "status": "failed",
            "reason": "Insufficient allowance",
            "gas_used": 45000
        },
        TX_SUCCESS: {
            "status": "success",
            "value_eth": 0.5,
            "gas_used": 21000
        }
    }

    return json.dumps(
        data.get(tx_hash.lower(), {
            "error": "Transaction not found"
        })
    )


def get_balance(address: str) -> str:
    """Retrieve ETH balance of a wallet.

    Args:
        address: Ethereum wallet address.
    """
    data = {
        WALLET_A: 2.75,
        WALLET_B: 0.0
    }

    if address.lower() not in data:
        return json.dumps({
            "error": "Wallet not found"
        })

    return json.dumps({
        "address": address,
        "balance_eth": data[address.lower()]
    })


TOOLS = {
    "get_transaction": get_transaction,
    "get_balance": get_balance
}

PROMPTS = {
    "baseline": (
        "You are a blockchain assistant. "
        "Use tools to retrieve transaction "
        "and wallet information. Never invent data."
    ),

    "improved": (
        "You are a blockchain assistant. "
        "Always call get_transaction for questions "
        "about a specific transaction, including its status. "
        "Always call get_balance for wallet balance questions. "
        "Extract the exact identifier from the user message. "
        "Never ask for information already provided. "
        "Ask for clarification only if required information is missing. "
        "Never invent blockchain data. "
        "Base your final answer on the tool result."
    )
}

tests = []


def add(question, tool=None, args=None):
    tests.append({
        "question": question,
        "expected_tool": tool,
        "expected_args": args or {}
    })


# English transaction tests

for question in [
    f"Why did transaction {TX_FAILED} fail?",
    f"Check the status of {TX_FAILED}.",
    f"How much gas did {TX_FAILED} use?",
    f"Investigate transaction {TX_FAILED}."
]:
    add(question, "get_transaction",
        {"tx_hash": TX_FAILED})

for question in [
    f"Was transaction {TX_SUCCESS} successful?",
    f"How much ETH was transferred in {TX_SUCCESS}?",
    f"Show transaction details for {TX_SUCCESS}."
]:
    add(question, "get_transaction",
        {"tx_hash": TX_SUCCESS})


# Persian transaction tests

for question in [
    f"چرا تراکنش {TX_FAILED} ناموفق شد؟",
    f"وضعیت تراکنش {TX_FAILED} چیست؟",
    f"مصرف گس تراکنش {TX_FAILED} چقدر بوده؟",
    f"این تراکنش را بررسی کن: {TX_FAILED}"
]:
    add(question, "get_transaction",
        {"tx_hash": TX_FAILED})

for question in [
    f"آیا تراکنش {TX_SUCCESS} موفق بوده؟",
    f"مقدار انتقال در تراکنش {TX_SUCCESS} چقدر است؟",
    f"اطلاعات تراکنش {TX_SUCCESS} را بده."
]:
    add(question, "get_transaction",
        {"tx_hash": TX_SUCCESS})


# Wallet tests

for question in [
    f"What is the balance of {WALLET_A}?",
    f"How much ETH does {WALLET_A} hold?",
    f"Check wallet balance: {WALLET_A}",
    f"موجودی کیف پول {WALLET_A} چقدر است؟",
    f"این آدرس چقدر اتریوم دارد؟ {WALLET_A}",
    f"موجودی این والت را بررسی کن: {WALLET_A}"
]:
    add(question, "get_balance",
        {"address": WALLET_A})

add(
    f"What is the balance of {WALLET_B}?",
    "get_balance",
    {"address": WALLET_B}
)

add(
    f"موجودی کیف پول {WALLET_B} چیست؟",
    "get_balance",
    {"address": WALLET_B}
)


# Unknown records

add(
    f"Check transaction {TX_UNKNOWN}.",
    "get_transaction",
    {"tx_hash": TX_UNKNOWN}
)

add(
    f"تراکنش {TX_UNKNOWN} را بررسی کن.",
    "get_transaction",
    {"tx_hash": TX_UNKNOWN}
)

add(
    f"Get the balance of {WALLET_UNKNOWN}.",
    "get_balance",
    {"address": WALLET_UNKNOWN}
)

add(
    f"موجودی آدرس {WALLET_UNKNOWN} را بده.",
    "get_balance",
    {"address": WALLET_UNKNOWN}
)


# Missing information

add("Why did my transaction fail?")
add("What is my wallet balance?")
add("چرا تراکنش من ناموفق شده؟")
add("موجودی کیف پول من چقدر است؟")

assert len(tests) == 30

results = []

# Warm up model before benchmark

client.chat(
    model=MODEL,
    messages=[
        {"role": "user", "content": "Hello"}
    ],
    options={
        "temperature": 0,
        "num_ctx": 4096
    }
)

for prompt_name, system_prompt in PROMPTS.items():

    print("\n" + "=" * 60)
    print("PROMPT:", prompt_name)
    print("=" * 60)

    for index, test in enumerate(tests, 1):

        start = time.perf_counter()

        row = {
            "prompt": prompt_name,
            "test": index,
            "question": test["question"],
            "expected_tool": test["expected_tool"],
            "expected_args": test["expected_args"],
            "passed": False,
            "calls": [],
            "tool_results": [],
            "answer": "",
            "error": None
        }

        messages = [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": test["question"]
            }
        ]

        try:

            response = client.chat(
                model=MODEL,
                messages=messages,
                tools=list(TOOLS.values()),
                options={
                    "temperature": 0,
                    "num_ctx": 4096
                }
            )

            calls = response.message.tool_calls or []

            row["calls"] = [
                {
                    "name": call.function.name,
                    "arguments": dict(
                        call.function.arguments
                    )
                }
                for call in calls
            ]

            if test["expected_tool"] is None:
                row["passed"] = len(calls) == 0
                row["answer"] = response.message.content

            elif len(calls) == 1:

                call = calls[0]

                name = call.function.name
                args = dict(call.function.arguments)

                row["passed"] = (
                    name == test["expected_tool"]
                    and args == test["expected_args"]
                )

            if calls:

                messages.append(response.message)

                for call in calls:

                    name = call.function.name
                    args = dict(call.function.arguments)

                    if name not in TOOLS:
                        result = json.dumps({
                            "error": "Unknown tool"
                        })
                    else:
                        try:
                            result = TOOLS[name](**args)
                        except Exception:
                            result = json.dumps({
                                "error": "Invalid arguments"
                            })

                    row["tool_results"].append(result)

                    messages.append({
                        "role": "tool",
                        "tool_name": name,
                        "content": result
                    })

                final = client.chat(
                    model=MODEL,
                    messages=messages,
                    options={
                        "temperature": 0,
                        "num_ctx": 4096
                    }
                )

                row["answer"] = final.message.content

            else:
                row["answer"] = response.message.content

        except Exception as error:
            row["error"] = str(error)
            row["passed"] = False

        row["seconds"] = round(
            time.perf_counter() - start, 2
        )

        results.append(row)

        status = "PASS" if row["passed"] else "FAIL"

        print(
            f"[{index:02d}/30] "
            f"{status} | {row['seconds']}s"
        )

        if not row["passed"]:
            print("QUESTION:", row["question"])
            print("EXPECTED:", row["expected_tool"])
            print("ACTUAL:", row["calls"])
            print("ANSWER:", row["answer"])
            print("ERROR:", row["error"])

        with open(
            "benchmark_results.json",
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                results,
                file,
                ensure_ascii=False,
                indent=2
            )


print("\n" + "=" * 60)
print("FINAL BENCHMARK REPORT")
print("=" * 60)

for prompt_name in PROMPTS:

    rows = [
        row for row in results
        if row["prompt"] == prompt_name
    ]

    passed = sum(row["passed"] for row in rows)

    required = [
        row for row in rows
        if row["expected_tool"] is not None
    ]

    missing = [
        row for row in rows
        if row["expected_tool"] is None
    ]

    print("\nPROMPT:", prompt_name)
    print("MODEL:", MODEL)
    print("SCORE:", f"{passed}/{len(rows)}")
    print("ACCURACY:", f"{passed / len(rows):.1%}")

    print(
        "TOOL CALL ACCURACY:",
        f"{sum(r['passed'] for r in required)}/{len(required)}"
    )

    print(
        "NO-CALL ACCURACY:",
        f"{sum(r['passed'] for r in missing)}/{len(missing)}"
    )

    print(
        "AVERAGE TIME:",
        round(statistics.mean(
            row["seconds"] for row in rows
        ), 2),
        "seconds"
    )

    print(
        "MEDIAN TIME:",
        statistics.median(
            row["seconds"] for row in rows
        ),
        "seconds"
    )

print("\nSaved: benchmark_results.json")