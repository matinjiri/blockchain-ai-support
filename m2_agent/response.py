import json





from .schemas import Result
from .entities import bind_result

LABELS = {
    "transaction": ("Transaction", "تراکنش"),
    "status": ("Status", "وضعیت"),
    "reason": ("Failure reason", "علت شکست"),
    "sender": ("Sender", "فرستنده"), "recipient": ("Recipient", "گیرنده"),
    "address": ("Wallet address", "آدرس کیف پول"), "token_address": ("Token address", "آدرس توکن"),
    "block_number": ("Block number", "شماره بلوک"), "block_hash": ("Block hash", "هش بلوک"),
    "block_timestamp": ("Block timestamp (Unix seconds)", "زمان بلوک (ثانیه یونیکس)"),
    "nonce": ("Nonce", "نانس"), "gas_limit": ("Gas limit", "حد گس"),
    "gas_used": ("Gas used", "گس مصرف‌شده"), "effective_gas_price_wei": ("Effective gas price (wei)", "قیمت مؤثر گس (wei)"),
    "receipt_status": ("Receipt status", "وضعیت رسید"), "logs_count": ("Log count", "تعداد رویدادها"),
    "contract_address": ("Created contract", "قرارداد ایجادشده"),
    "fee_wei": ("Execution fee (wei)", "کارمزد اجرا (wei)"), "fee_eth": ("Execution fee (ETH)", "کارمزد اجرا (ETH)"),
    "value_wei": ("Value (wei)", "مقدار (wei)"), "value_eth": ("Value (ETH)", "مقدار (ETH)"),
    "balance_wei": ("ETH balance (wei)", "موجودی اتریوم (wei)"), "balance_eth": ("ETH balance (ETH)", "موجودی اتریوم (ETH)"),
    "token_base_units": ("Token balance (base units)", "موجودی توکن (واحد پایه)"),
    "token_balance": ("Token balance", "موجودی توکن"), "decimals": ("Decimals", "رقم اعشار"),
    "transaction_count": ("Transaction count", "تعداد تراکنش‌ها"),
    "scenario_id": ("Scenario", "سناریو"), "run_id": ("Dataset run", "اجرای مجموعه‌داده"),
    "request_id": ("Request ID", "شناسه درخواست"), "rpc_code": ("RPC error code", "کد خطای RPC"),
    "rpc_message": ("Recorded RPC message", "پیام ثبت‌شده RPC"),
    "recorded_at": ("Recorded at", "زمان ثبت"),
    "available_balance_units": ("Available token units", "واحدهای توکن در دسترس"),
    "available_allowance_units": ("Allowed token units", "واحدهای توکن مجاز"),
    "required_token_units": ("Required token units", "واحدهای توکن موردنیاز"),
}
REASONS = {
    "ERC20InsufficientAllowance": ("Insufficient token allowance", "مجوز برداشت توکن کافی نیست"),
    "ERC20InsufficientBalance": ("Insufficient token balance", "موجودی توکن کافی نیست"),
    "Unauthorized": ("Caller lacked authorization", "فراخوان مجوز لازم را نداشت"),
    "InvalidInput": ("Invalid contract input", "ورودی قرارداد نامعتبر بود"),
    "Error": ("Explicit contract revert", "بازگشت صریح اجرای قرارداد"),
    "ScenarioError": ("Custom Solidity error", "خطای سفارشی سالیدیتی"),
    "OUT_OF_GAS": ("Execution ran out of gas", "گس هنگام اجرا تمام شد"),
    "UNKNOWN": ("Exact failure reason could not be verified", "علت دقیق شکست قابل تأیید نبود"),
}



SUBJECTS = {
    "transaction": ("Transaction", "تراکنش"), "wallet": ("Wallet", "کیف پول"),
    "token": ("Wallet / token", "کیف پول / توکن"), "block": ("Block", "بلوک"),
    "rejection": ("Recorded rejection", "رد ثبت‌شده"), "tool": ("Tool", "ابزار"),
}


def fact_text(value):
    if not isinstance(value, str):
        return str(value)
    # Quote control and directional formatting characters as inert evidence.
    return "".join(json.dumps(char)[1:-1] if ord(char) < 32 or
                   char in "\u0085\u2028\u2029\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
                   else char for char in value)


def fact_lines(results: list[Result], lang: str):
    locale = int(lang == "fa")
    lines = []
    for result in results:
        subject = result.entity or bind_result(result, {})
        content = json.loads(subject.payload)
        name = SUBJECTS[subject.kind][locale]
        identity = " / ".join(subject.identifiers)
        lines.append(f"{name}: {identity or result.tool}")
        if content["error"]:
            message = ("Verified information is unavailable", "اطلاعات قابل تأیید در دسترس نیست")[locale]
            lines.append(f"{message} ({content['error']}).")
        if content["status"]:
            lines.append(f"{LABELS['status'][locale]}: {content['status']}")
        if subject.source == "HISTORICAL_DATASET":
            lines.append(("Source: recorded submission evidence", "منبع: گزارش ثبت‌شدهٔ ارسال")[locale])
        if subject.source == "TRANSACTION_DB":
            source = {
                "archive": ("PostgreSQL · isolated test archive", "پستگرس‌کیوال · آرشیو آزمایشی جداگانه"),
                "protected": ("PostgreSQL · recorded protected fixture", "پستگرس‌کیوال · دادهٔ آزمایشی ثبت‌شده"),
            }.get(content["facts"].get("record_source"), ("PostgreSQL transaction index", "نمایهٔ تراکنش پستگرس‌کیوال"))
            label = ("Source", "منبع")[locale]
            lines.append(f"{label}: {source[locale]}")
        for key, value in content["facts"].items():
            if key in LABELS and value is not None:
                lines.append(f"{LABELS[key][locale]}: {fact_text(value)}")
        if reason := content["failure"]:
            reason_name = reason["name"]
            wording = REASONS.get(reason_name, REASONS["UNKNOWN"])[locale]
            if reason_name not in {"UNKNOWN", "OUT_OF_GAS"}:
                wording += f" ({reason_name})"
            lines.append(f"{LABELS['reason'][locale]}: {wording}")
            if arguments := reason.get("arguments"):
                label = ("Verified revert arguments", "آرگومان‌های تأییدشدهٔ خطا")[locale]
                lines.append(f"{label}: {json.dumps(arguments)}")
        verification = ("Evidence", "شواهد")[locale]
        lines.append(f"{verification}: {subject.verification}")
    return lines


def compose(model, question, results, lang):
    # The model does not receive facts or control presentation in this path.
    return "\n".join(fact_lines(results, lang)), False
