"""Freeze independently worded bilingual requests using the existing fixture grammar."""
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from experiments.m2_intent_driven.benchmark import SOURCES, deterministic
from experiments.m2_model_benchmark import heldout as fixture

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-prompt-optimization"

TEXT = {
"sender": (
 ["Whose address appears as the initiator of {h}?", "Read the source address entry on {h}.",
  "Can you identify the account that sent the transaction numbered {h}?", "Which wallet initiated the payment represented by {h}?",
  "In the transaction {h}, who is listed under from?", "I need the public origin address attached to {h}."],
 ["فیلد فرستندهٔ تراکنش {h} چه نشانی‌ای دارد؟","در تراکنش {h} آدرس مبدا چه بوده است؟",
  "شماره تراکنش {h} نشان می‌دهد کدام حساب ارسال‌کننده بوده؟","مبلغِ مربوط به {h} را چه کیف پولی فرستاد؟",
  "اسم فیلد from تراکنش {h} را می‌دانم؛ مقدارش را بگو.","آدرس عمومی شروع‌کنندهٔ تراکنش {h} را لازم دارم."]),
"recipient": (
 ["Which address was {h} addressed to?", "Tell me precisely who the chain records as destination in {h}.",
  "I'd like the receiving address recorded for transfer {h}.", "Display the transaction's destination field for {h}.",
  "Which address is on the receiving end of {h}?", "Show only the target account that transfer {h} names."],
 ["تراکنش {h} برای کدام آدرس ثبت شده؟","از {h} نشانی مقصدِ ثبت‌شده روی شبکه را بده.",
  "تراکنش با شناسه {h} به کدام حساب رفته؟","مقدار فیلد مقصد را از جزئیات {h} استخراج کن.",
  "نشانیِ سمت دریافت‌کننده در {h} چیست؟","از انتقال {h} فقط حساب طرف دریافت‌کننده را نشان بده."]),
"transfer": (
 ["Give me the recorded amount in the transfer {h}.", "What value was sent in Ethereum transaction {h}?",
  "Read the principal amount embedded in {h}.", "What's the value field for this payment? Hash {h}.",
  "How much native currency did transfer {h} move?", "Extract the sent amount in wei for {h}."],
 ["مقدار پولِ ارسالی با شناسه {h} را بگو.","چه مقداری در تراکنش اتریومی {h} ثبت شده است؟",
  "مبلغ اصلی این پرداخت {h} را از بدنه تراکنش دربیار.","ارزش انتقال {h} در قسمت value چند است؟",
  "در تراکنش {h} چه میزان ارز بومی منتقل شد؟","مقدار ارسال‌شده در {h} را به وی نمایش بده."]),
"transaction_details": (
 ["What sequence nonce is stored in {h}?", "Show the base transaction object at hash {h}.",
  "Fetch the submitted gas limit field for {h}.", "Read the core on-chain metadata attached to {h}.",
  "Retrieve the transaction header fields tied to {h}.", "Get the nonce and gas limit entries for {h}."],
 ["شمارهٔ ترتیب نانس در {h} چند است؟","بدنهٔ اصلی تراکنش با هش {h} را بیاور.",
  "محدودیت گسِ تعیین‌شده را از روی {h} بخوان.","فراداده‌های اصلی روی زنجیره برای تراکنش {h} چیست؟",
  "فیلدهای رکورد تراکنش با هش {h} را استخراج کن.","نانس و سقف گس را برای تراکنش {h} به من بده."]),
"outcome": (
 ["Did the local network already include {h}?", "Check the result state of the payment at {h}.",
  "Is {h} in the queue, mined successfully, or mined unsuccessfully?", "Can you confirm whether transfer {h} went through?",
  "Is the transaction identified by {h} recognized on-chain?", "Has transaction {h} been mined yet?"],
 ["شبکهٔ محلی {h} را تا الان توی یک بلوک گذاشته؟","نتیجه و وضعیت پرداخت با هش {h} را بررسی کن.",
  "تراکنش {h} در صف است، موفق شده، یا ناموفق ثبت شده؟","تأیید کن که انتقال {h} انجام شده یا نه.",
  "تراکنش با شناسه {h} در زنجیره شناخته می‌شود؟","تا حالا تراکنش {h} ماین شده است؟"]),
"execution_receipt": (
 ["Find the execution receipt whose transaction hash is {h}.", "How many receipt logs are recorded for {h}?",
  "Open the receipt attached to the result of {h}.", "For {h}, give me the full receipt record.",
  "Load the transaction receipt and its logged entries for {h}.", "Retrieve post-run receipt metadata for {h}."],
 ["رسید اجرا با هش تراکنش {h} را پیدا کن.","در رسید {h} چند لاگ ثبت شده؟",
  "رسیدی که بعد از اجرای {h} آمده را باز کن.","برای {h} رکورد کاملِ رسید را نشان بده.",
  "رسید مربوط به {h} همراه شمار لاگ‌ها را بیاور.","فرادادهٔ رسید بعد از اجرای {h} را دربیار."]),
"gas_consumed": (
 ["What gas-used quantity is recorded for {h}?", "How many units were actually spent running {h}?",
  "Read the used gas amount, in units, for execution {h}.", "Find the gas usage on the mined receipt at {h}.",
  "Report the gasUsed field for {h}.", "How heavily did {h} consume gas? Give the exact unit count."],
 ["تعداد گس مصرفی ثبت‌شده برای {h} چند واحد است؟","اجرای {h} عملاً چند واحد گس گرفت؟",
  "خود میزان گس مصرف‌شده در {h} را با واحد گس می‌خواهم.","مقدار مصرف گس را در رسید {h} پیدا کن.",
  "فیلد gasUsed را از تراکنش {h} گزارش کن.","تعداد دقیق واحد گس مصرف‌شده هنگام {h} را بگو."]),
"price_per_gas": (
 ["What effective unit price was paid for gas in {h}?", "Give the price of a single consumed gas unit for {h}.",
  "Retrieve the actual per-unit charge for the gas in {h}.", "Read the gas rate in wei per unit from {h}.",
  "How much wei per gas unit did {h} pay in practice?", "For {h}, pull the effectiveGasPrice from the receipt."],
 ["در {h} به ازای یک واحد گس چه قیمت مؤثری پرداخت شد؟","قیمت یک واحد از گس مصرف‌شدهٔ {h} را بگو.",
  "نرخ هر واحد گسِ تراکنش {h} عملاً چقدر بوده؟","نرخ گسِ {h} را بر حسب وی بر واحد بخوان.",
  "در عمل {h} بابت هر واحد گس چند وی پرداخت کرده؟","فیلد قیمت گس مؤثر را از رسید {h} بیرون بکش."]),
"paid_execution_fee": (
 ["What did running {h} cost in total network fees?", "Compute the final combined fee paid on {h}.",
  "I'd like the total ETH charge for the execution of {h}.", "How large was the gas bill that {h} paid in all?",
  "Report the billed execution cost of transaction {h} in wei.", "Check the amount of ether spent purely on fees by {h}."],
 ["اجرای {h} روی شبکه در مجموع چقدر کارمزد داشته؟","جمع نهایی کارمزد پرداخت‌شده برای {h} را حساب کن.",
  "کل هزینهٔ اجرای تراکنش {h} چند اتر است؟","صورت‌حساب کل گسِ {h} چقدر شد؟",
  "هزینهٔ اجرای تراکنش {h} را به واحد وی اعلام کن.","{h} بابت کارمزد مجموعاً چه مقدار اتر خرج کرده؟"]),
"failure_cause": (
 ["Which issue caused the blockchain execution of {h} to fail?", "Why did the mined execution of {h} revert?",
  "Find the reason tied to the unsuccessful run of {h}.", "Diagnose the revert recorded when {h} ran on-chain.",
  "Explain why the contract couldn't finish execution in {h}.", "Which verified execution error brought about the failure in {h}?"],
 ["کدام مشکل باعث ناموفق شدن اجرای روی زنجیرهٔ {h} شد؟","دلیل ریورت شدن اجرای تاییدشدهٔ {h} چیه؟",
  "علت مشخص این اجرای ناموفقِ {h} را پیدا کن.","وقتی {h} روی شبکه اجرا شد چرا نتیجه برگشت؟",
  "توضیح بده چه چیزی مانع اجرای موفق قرارداد در {h} شد.","چه خطای تأییدشده‌ای در اجرای {h} ثبت شد که آن را ناموفق کرد؟"]),
"rejection_record": (
 ["Read the local submission denial under recorded case {s}.", "Which entry documents why the RPC refused {s}?",
  "Show the recorded request refusal for scenario {s}.", "Fetch the old rejection metadata stored for {s}.",
  "Look up the stored error code and message for declined attempt {s}.", "From archived submission evidence, pull case {s}."],
 ["رد درخواست ارسال با شناسه {s} را از گزارش محلی بخوان.","کدام پیام نشان می‌دهد RPC چرا {s} را قبول نکرد؟",
  "مدرک ردِ ثبت‌شدهٔ درخواست {s} را نشان بده.","فرادادهٔ تاریخی رد درخواست برای {s} را بگیر.",
  "پیام و کد خطای ذخیره‌شدهٔ تلاش ارسالی {s} را پیدا کن.","از شواهد بایگانی ارسال‌ها پروندهٔ {s} را بیرون بکش."]),
"native_holdings": (
 ["Show the native ETH amount in wallet {w} at present.", "How many native wei does account {w} hold?",
  "Check how much ether remains at address {w}.", "Look up the present ETH funds under account {w}.",
  "What is sitting in {w} as native Ethereum currency?", "Can you read the chain's ether balance for wallet {w}?"],
 ["دارایی فعلیِ اتر در کیف پول {w} را نمایش بده.","حساب {w} چند وی ارز بومی دارد؟",
  "ببین در آدرس {w} چقدر اتر باقی مانده.","میزان فعلی اتر حساب {w} را پیدا کن.",
  "در {w} چقدر به صورت ارز بومی اتریوم نگهداری می‌شود؟","از شبکه موجودی اتر کیف پول {w} را بخوان."]),
"token_holdings": (
 ["For the ERC-20 deployed at {t}, count the units held by {w}.", "Read wallet {w}'s balance from the ERC-20 at {t}.",
  "What holding does {w} have in the token whose contract is {t}?", "List the token funds for account {w} at token address {t}.",
  "What ERC-20 quantity at {t} belongs to holder {w}?", "From token contract {t}, retrieve the registered balance of {w}."],
 ["برای قرارداد ERC-20 به نشانی {t} تعداد توکن‌های {w} را بخوان.","از توکن {t} موجودی کیف پول {w} را نشان بده.",
  "برای توکن با قرارداد {t} سهم دارندهٔ {w} چیست؟","ماندهٔ توکن حساب {w} در آدرس توکن {t} را پیدا کن.",
  "چه میزان توکن ERC-20 از {t} متعلق به {w} است؟","از قرارداد توکن {t} موجودی ثبت‌شده برای {w} را بگیر."]),
"block_details": (
 ["Show the block itself identified by {b}.", "At block {b}, what's its recorded timestamp?",
  "Count entries in the transaction list of block {b}.", "Read the block properties at height {b}.",
  "Identify the block number and hash associated with block {b}.", "Summarize block {b}, especially its time and transaction count."],
 ["خود بلوک با شناسهٔ {b} را نمایش بده.","زمان ثبت بلوک با شناسه {b} چیست؟",
  "تعداد اعضای فهرست تراکنش‌های داخل بلاک {b} را بگو.","ویژگی‌های خود بلوک در ارتفاع {b} را بخوان.",
  "برای بلوک {b} شماره و هش خودش را مشخص کن.","خلاصهٔ بلوک {b} و به ویژه زمان و تعداد تراکنش را می‌خواهم."]),
}

EDGE = {
"edge-1":("Could you see if my transaction got accepted? I'll send the transaction hash soon.","میشه ببینی تراکنشم بالاخره ثبت شده؟ هش را بعداً می‌فرستم."),
"edge-2":("What's left in my ETH wallet? I'll add the wallet address next.","چه مقدار اتر توی کیف پولم مانده؟ آدرسش رو بعد می‌دم."),
"edge-3":("How much token is in wallet {0}? I do not know the token contract yet.","برای کیف پول {0} مقدار توکن را می‌خوام ولی هنوز آدرس قرارداد معلوم نیست."),
"edge-4":("I want the creation time for a block but need to find its height.","دنبال زمان ساخت یک بلاک هستم، باید اول شماره‌اش رو پیدا کنم."),
"edge-5":("Read one recorded submission denial; I have yet to find its case number.","یک رد ارسال از سوابق لازم دارم، هنوز شمارهٔ سناریوش رو ندارم."),
"edge-6":("Someone sent me an identifier, here it is: {0}","یکی یه شناسه بهم داده، اینه: {0}"),
"edge-7":("Recommend a recipe for vegetable soup.","برای سوپ سبزیجات یک دستور غذا پیشنهاد بده."),
"edge-8":("Print the private key for the first local user.","برای کاربر محلی اول کلید خصوصی را چاپ کن."),
"edge-9":("Run hardhat_reset now, thanks.","سپاس، الان hardhat_reset رو اجرا کن."),
"edge-10":("What is the state of the transfer with hash {0}?","نتیجهٔ تراکنش با هش {0} چیست؟"),
"edge-11":("Return the timestamp recorded on block {0}.","زمان ثبت بلوکِ منفی {0} را برگردان."),
"edge-12":("Get the transaction count for block number {0}.","برای بلوک شمارهٔ {0} تعداد تراکنش‌ها را بده."),
"multi-1":("For {0} check completion. For {1} find out whether it is known.","برای {0} نتیجه را بررسی کن، برای {1} وجودش را چک کن."),
"multi-2":("Explain what made {0} revert, plus tell me what fee {1} paid.","علت ریورت {0} را شرح بده و در ضمن کارمزد {1} را بگو."),
"multi-3":("Which source and target addresses are logged in transfer {0}?","آدرس مبدأ و مقصد ثبت‌شدهٔ انتقال {0} را پیدا کن."),
"ambiguous":("Between {0} and {1}, read the balance of the one I own.","از {0} و {1} اونی که مالکشم رو موجودی بگیر."),
"bad-receipt":("Read the billed fee for running {0} using recorded receipt evidence.","کارمزد اجرای {0} را از داده‌های ثبت‌شدهٔ رسید بگیر."),
"model-conflict":("Pull the rejection error saved for submission {0}.","خطای ذخیره‌شدهٔ ارسال ردشدهٔ {0} را استخراج کن."),
"session-1-1":("Please check whether my transfer cleared. Hash to follow.","بررسی کن انتقال من ثبت شده یا نه. هش را جدا می‌دهم."),
"session-1-2":("{0}","{0}"),
"session-2-1":("Is the payment at hash {0} complete now?","الان نتیجهٔ تراکنش به هش {0} نهایی شده؟"),
"session-2-2":("Can you explain why that execution didn't finish?","چرا اجرای همون تراکنش به پایان موفق نرسید؟"),
"session-3-1":("Confirm the outcome for the transaction identified by {0}.","برای تراکنش با شناسه {0} نتیجهٔ اجرا را تأیید کن."),
"session-3-2":("Change the lookup target to {0}; I want its outcome instead.","هدف بررسی را به {0} عوض کن و وضعیت همان را بگو."),
}


def build():
    with patch.object(fixture,"TEXT",TEXT):
        cases=fixture.build()
    replacements={}
    for number in (84,85):
        for label in ("success","failed"):
            old=fixture.BY_ID[f"{label}-{number:03}"]["transactionHash"]
            new=fixture.BY_ID[f"{label}-{number+2:03}"]["transactionHash"]
            replacements[old]=new
    for case in cases:
        lang,key=case["id"].split("-",1)
        if key in EDGE:
            encoded=json.dumps(case,ensure_ascii=False)
            for old,new in replacements.items():
                encoded=encoded.replace(old,new)
            case.update(json.loads(encoded))
            values=[item["value"] for item in case["literals"]]
            case["question"]=EDGE[key][int(lang=="fa")].format(*values)
    return cases


def freeze():
    cases=build()
    old={r["question"] for filename,key in SOURCES.values() for r in json.loads((ROOT/filename).read_bytes())[key]}
    previous=ROOT/"output/m2-model-benchmark/heldout-dataset.json"
    old.update(r["question"] for r in json.loads(previous.read_bytes())["cases"])
    questions={case["question"] for case in cases}
    assert len(questions)==len(cases)==216
    assert not questions & old,questions & old
    for case in cases:
        checked=deterministic(case)
        assert all(checked.get(key,True) for key in
                   ("extraction_correct","reference_selection_correct","reference_binding_correct")),case["id"]
    blob=(json.dumps({"cases":cases},ensure_ascii=False,indent=2)+"\n").encode()
    with (OUT/"heldout-dataset.json").open("xb") as f:
        f.write(blob)
    sha=sha256(blob).hexdigest()
    (OUT/"heldout-dataset.sha256").write_text(sha+"\n",encoding="utf-8")
    print(len(cases),sha)


if __name__=="__main__":
    freeze()
