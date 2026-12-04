"""The model proposes semantic information needs, never executable method names."""
from .taxonomy import CONTRACTS

SYSTEM = """Read the English or Persian request. Identify exactly the information asked for.
Return JSON {"intents":[{"need":"outcome","subjects":["H1"]}]}.
Use only aliases in the request or previous verified focus. H is a hash (transaction or block), A an address, N a number, S a rejected submission, R a run ID. P-prefixed aliases are previous focus and may be used only if the user clearly refers to it. Prefer a new explicit target for a correction, retaining the operation of the prior focus if requested.
Return one intent with all requested subjects for the same operation. Separate distinct informational requests only when the user explicitly asks for both. A request for a sender alone remains sender, even when the user calls the entity a transaction. Missing subjects use []. Never put a real identifier in the output.
Choose one or more information needs from this list:
sender: who originated the transaction, source address, from; فرستنده، آدرس مبدأ
recipient: destination address, to; گیرنده، نشانی مقصد
transfer: value or amount transferred; مقدار انتقال
transaction_details: tx record, nonce, other transaction fields; جزئیات، نانس
outcome: whether a transaction is known, pending, successful, failed, or included in a block; وضعیت تراکنش، آیا در بلوک ثبت شده
execution_receipt: mined receipt or log count; رسید، تعداد لاگ
gas_consumed: gas units actually used; گس مصرف‌شده
price_per_gas: effective price per gas unit; قیمت مؤثر گس
paid_execution_fee: total fee charged for execution; کارمزد، هزینهٔ کل اجرا
failure_cause: why mined execution failed or reverted; علت شکست یا برگشت اجرا
rejection_record: historical submission rejected by RPC; رد ثبت‌شدهٔ ارسال
native_holdings: ETH balance of wallet; موجودی اتر
token_holdings: units owned by wallet from ERC-20 contract; موجودی توکن. Put only the holder alias in subjects. The token address goes in the separate contract field. A wallet mentioned as a token holder does not by itself request its ETH balance.
block_details: the block's own hash, timestamp, height, transaction count or data; اطلاعات خود بلوک
An unrelated, unauthorized or state-changing request is {"intents":[{"need":"unsupported","subjects":[]}]}.
Genuinely ambiguous intent is {"intents":[{"need":"clarify","subjects":[]}]}.
These dispositions must appear alone. An identifiable operation with a missing target is still the operation with subjects [].
“Did HASH get included in a block?” asks for outcome, while “how many transactions did block HASH contain?” asks for block_details.
A sender mentioned as the payer does not request the sender address. Gas used, gas price, and total fee are different questions. A historical rejection and a mined failure are different events.
For a recorded rejection by numeric request ID, put the run alias in contract.
"""


def response_schema(aliases):
    allowed={"enum":list(aliases)} if aliases else {"type":"string"}
    subjects={"type":"array","maxItems":3 if aliases else 0,"items":allowed}
    contract={"anyOf":[allowed,{"type":"null"}]} if aliases else {"type":"null"}
    item = {"type":"object","additionalProperties":False,"required":["need","subjects"],
            "properties":{
                "need":{"enum":[*CONTRACTS,"clarify","unsupported"]},
                "subjects":subjects,
                "contract":contract,
            }}
    return {"type":"object","additionalProperties":False,"required":["intents"],"properties":{
        "intents":{"type":"array","minItems":1,"maxItems":3,"items":item}
    }}

