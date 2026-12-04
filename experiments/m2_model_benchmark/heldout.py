"""Seal a new bilingual generalization set without changing any previous corpus."""
from hashlib import sha256
import json
from pathlib import Path

from experiments.m2_intent_driven.benchmark import SOURCES, deterministic

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/"output/m2-model-benchmark"
CHAIN = json.loads((ROOT/"output/m1-dataset.json").read_bytes())
BY_ID = {row["scenarioId"]:row for row in CHAIN["rows"]}

# Parallel language coverage with independent phrasing, including colloquial Persian.
TEXT = {
    "sender": (
        ["Whose account signed and originated {h}?", "I'd like the originator's public address for {h}.",
         "From which account did the transfer identified by {h} originate?", "For {h}, report the address that appears under from.",
         "Look up the sending account behind hash {h}.", "Which on-chain account is listed as the submitter of {h}?"],
        ["مبدأ این انتقال به شناسه {h} کدام حساب بوده است؟","در {h} جلوی from چه آدرسی ثبت شده است؟",
         "صاحب حساب ارسال‌کنندهٔ {h} از روی آدرس قابل شناسایی است؟ فقط آدرس را بده.","حساب صاحب امضای تراکنش {h} کدام است؟",
         "برای هش {h} نشانی مبدأ رو دربیار.","این انتقال با شناسه {h} را چه حسابی شروع کرده؟"]),
    "recipient": (
        ["Give the target address on record for {h}.", "Where was this transaction directed on-chain: {h}?",
         "Can you read the destination field from {h}?", "For hash {h}, report its beneficiary's address.",
         "What is the to-address under transaction {h}?", "I'd like just the destination wallet from hash {h}."],
        ["برای انتقال {h} نشانی حساب مقصد چیست؟","فقط آدرس طرف دریافت‌کنندهٔ تراکنش {h} رو بده.",
         "در فیلد to مربوط به هش {h} دقیقاً چه نوشته؟","طرف مقابل در سمت مقصد این تراکنش کدام است: {h}؟",
         "نشانی تحویل انتقالِ {h} را از خود تراکنش بخوان.","این انتقال {h} رو به چه نشانی فرستاده‌اند؟"]),
    "transfer": (
        ["What is the native currency amount in the value field of {h}?", "For {h}, give only the principal sent.",
         "Read the sent amount from the transaction object for {h}.", "What was the transfer amount recorded in {h}?",
         "How many wei are in the value field of the transfer {h}?", "Extract the transfer value from {h} in ETH."],
        ["مبلغ اصلی ارسال‌شده در تراکنش {h} چقدر بوده؟","فیلد value تراکنش {h} را بر حسب وی بگو.",
         "برای {h} ارزش خودِ انتقال را از دادهٔ تراکنش بخوان.","تو این انتقال {h} چند اتر جابه‌جا شده؟",
         "ارزش اترِ ارسالی مربوط به هش {h} چقدر است؟","برای انتقال {h} فقط مقدار پولی که فرستاده شده را اعلام کن."]),
    "transaction_details": (
        ["Which nonce did the account use on {h}?", "What's the field listing for transaction {h}?",
         "Provide the on-chain transaction metadata for {h}.", "Show me the gas ceiling written into transaction {h}.",
         "Read the Ethereum transaction object for hash {h}.", "Retrieve the submission's transaction fields from {h}."],
        ["شمارهٔ نانسِ نوشته‌شده در بدنهٔ {h} را بخوان.","برای تراکنش {h} متادیتای تراکنش روی زنجیره را نمایش بده.",
         "سقف گس تعیین‌شده در خود تراکنش {h} چقدر بوده؟","شیء تراکنش مربوط به هش {h} چه اطلاعاتی دارد؟",
         "نانسِ حساب هنگام اجرای {h} چند بوده؟","فیلدهای خود تراکنش با شناسهٔ {h} را دربیار."]),
    "outcome": (
        ["Can I consider transfer {h} complete yet?", "Was {h} settled, or is it still in the queue?",
         "Which execution outcome does {h} have?", "Has a successful execution been confirmed for {h}?",
         "Does the local chain know about transaction {h}?", "Check whether {h} got included or is awaiting a block."],
        ["می‌توانم انتقال {h} را نهایی حساب کنم؟","{h} هنوز در صفه یا ثبت شده؟",
         "روی زنجیره سرنوشت تراکنشی که هش {h} دارد چیست؟","برای {h} اجرای موفق تأیید شده؟",
         "زنجیرهٔ محلی چیزی از وجود تراکنش {h} می‌دونه؟","تراکنش {h} را نگاه کن که رفته تو بلاک یا هنوز در انتظاره."]),
    "execution_receipt": (
        ["Retrieve the receipt object emitted by {h}.", "For {h}, pull the mined receipt and show its logged entry count.",
         "Pull up the execution receipt on record under {h}.", "Which receipt fields does the chain return for {h}?",
         "How many log entries did the receipt for {h} record?", "Open the post-execution receipt belonging to {h}."],
        ["خود رسید اجرای {h} را استخراج کن.","رسید ثبت‌شده برای شناسهٔ {h} را برایم باز کن.",
         "رسید مربوط به {h} چند ورودی لاگ دارد؟","بلاکچین برای رسید {h} چه فیلدهایی برمی‌گرداند؟",
         "از رسید ماین‌شدهٔ {h} تعداد لاگ‌ها رو هم بیار.","رکورد رسیدِ بعد از اجرا را از روی {h} بخوان."]),
    "gas_consumed": (
        ["How many units of gas were burned when {h} ran?", "Look up the exact gas-used reading for {h}.",
         "Use the execution record to tell me gas consumption for {h}.", "What was the metered gas quantity for {h}?",
         "Give me the receipt's gas-used value for {h}.", "During execution, what amount of gas did {h} consume?"],
        ["گس واقعی که اجرای {h} خرج کرده را با واحد گس گزارش کن.","عدد gasUsed روی رسید {h} را به من بده.",
         "در عملیات {h} مقدار مصرف اندازه‌گیری‌شدهٔ گس چه بوده؟","چند واحد گس در زمان اجرای {h} خرج شده؟",
         "میزان گس مصرفی را از سوابق اجرای {h} بخوان.","رسید {h} چند واحد گس مصرف‌شده ثبت کرده است؟"]),
    "price_per_gas": (
        ["Read the receipt's effectiveGasPrice for {h}.", "How many wei was one gas unit billed at in {h}?",
         "Report the unit rate of gas actually charged during {h}.", "What effective per-unit gas tariff applied to {h}?",
         "In {h}, what was the actual price per unit of consumed gas?", "Retrieve the effective gas price field associated with {h}."],
        ["مقدار effectiveGasPrice از رسید {h} چه بوده؟","یک واحد گس در {h} چند وی حساب شده؟",
         "نرخ واحد گسِ اعمال‌شده بر اجرای {h} را بخوان.","قیمت واقعی هر واحد از گس مصرفی {h} چقدر بوده؟",
         "در {h} نرخ مؤثر هر واحد گس را بگو.","فقط فیلد قیمت مؤثر گس را از رسید {h} استخراج کن."]),
    "paid_execution_fee": (
        ["How many wei were debited in total just to execute {h}?", "What is the final on-chain execution charge for {h}?",
         "Tell me the combined gas bill actually paid by {h}.", "Return the all-in gas fee from the execution of {h}.",
         "What's the amount charged in fees for executing this hash: {h}?", "I need the actual total fee of {h}, denominated in ETH."],
        ["مجموع وی کسرشده بابت اجرای {h} چقدر است؟","هزینهٔ نهایی اجرای روی زنجیرهٔ {h} را حساب کن.",
         "جمع کارمزد واقعی که برای {h} از حساب کم شده را بده.","اجرا شدن {h} در کل چقدر کارمزد اتر برداشته؟",
         "برای اجرای تراکنش {h} کلاً چه مبلغی کارمزد گرفته‌اند؟","کارمزد واقعی نهاییِ {h} را به واحد اتر می‌خواهم."]),
    "failure_cause": (
        ["What triggered the unsuccessful mined execution of {h}?", "Read the revert evidence and name the cause for {h}.",
         "Can you tell what actually went wrong while {h} was being executed?", "Why was the mined call under {h} rolled back?",
         "Which execution error was responsible for undoing {h}?", "Find the confirmed failure explanation for transaction {h}."],
        ["چه چیزی اجرای ثبت‌شدهٔ {h} را متوقف کرد؟","علت برگرداندن تغییراتِ تراکنش ماین‌شدهٔ {h} را از شواهد پیدا کن.",
         "مشکل دقیقی که وسط اجرای {h} پیش آمد چی بود؟","چرا فراخوانیِ ثبت‌شده به هش {h} ریورت شد؟",
         "از شواهد خطا بگو کدام علت باعث برگشت اجرای {h} شد.","دلیل تأییدشدهٔ خرابی اجرای تراکنش {h} را اعلام کن."]),
    "rejection_record": (
        ["Open the archived refusal to accept submission {s}.", "Read the JSON-RPC rejection recorded under {s}.",
         "Which RPC error did the historical log save at {s}?", "Find the saved rejection evidence indexed by {s}.",
         "Show the local record of the declined submission marked {s}.", "Use {s} to pull the stored error for that submission attempt."],
        ["گزارش بایگانی‌شدهٔ نپذیرفتن ارسال {s} رو باز کن.","خطای RPC تاریخی که تحت شناسه {s} ثبت شده چیست؟",
         "علت رد درخواست ارسالی را از گزارش ذخیره‌شدهٔ {s} بخوان.","از پروندهٔ {s} شاهد رد ارسال را نمایش بده.",
         "سابقهٔ محلی تلاش ناموفق قبل از پذیرش با برچسب {s} را پیدا کن.","از {s} برای یافتن خطای ثبت‌شدهٔ موقع ارسال کمک بگیر."]),
    "native_holdings": (
        ["What is the spendable native coin balance at {w}?", "Read the ETH balance held by this account: {w}.",
         "What amount of native wei is on account {w} right now?", "Please check current ether holdings for {w}.",
         "Give the native coin funds at wallet {w}.", "How much ether does the Ethereum account {w} hold?"],
        ["حساب با آدرس {w} الآن چقدر اتر دارد؟","ماندهٔ ارز بومی شبکه را برای {w} بخوان.",
         "موجودیِ حساب {w} را فقط به وی نمایش بده.","چقدر اتر در این کیف پول {w} باقی مانده؟",
         "دارایی اترِ بومی نشانی {w} را بررسی کن.","موجودی فعلی اتر برای آدرس اتریومی {w} چند است؟"]),
    "token_holdings": (
        ["Look up the number of units of token {t} credited to holder {w}.","At token contract {t}, read the holdings for account {w}.",
         "How many units does {w} own from ERC-20 contract {t}?","For wallet {w}, return the balance that contract {t} reports.",
         "Check the token ledger at {t} for account {w}'s ERC-20 balance.","Read holder {w}'s amount from the ERC-20 contract at {t}."],
        ["در دفتر توکن {t} چه مقداری برای دارندهٔ {w} ثبت شده؟","سهم نشانی {w} از توکن ERC-20 قرارداد {t} چقدر است؟",
         "در {t} مقدار موجودی صاحب کیف پول {w} را بخوان.","از قرارداد {t} تعداد توکن‌های کیف پولِ {w} را استخراج کن.",
         "{w} چند واحد از این توکن به آدرس قرارداد {t} دارد؟","برای {w} مقدار گزارش‌شدهٔ توکن در قرارداد {t} را حساب کن."]),
    "block_details": (
        ["Read the block header and summary at {b}.", "What's the timestamp of the block whose identifier is {b}?",
         "Measure the count of transactions inside Ethereum block {b}.", "Open the block at chain height {b}.",
         "Which hash and height are recorded for block {b}?", "Give the creation timestamp and transaction count for block {b}."],
        ["مشخصات سربرگ بلوک {b} چیست؟","برچسب زمان بلوک با شناسهٔ {b} را از زنجیره بخوان.",
         "چند تراکنش داخل بلوک اتریومی {b} ثبت است؟","خود بلوک در ارتفاع {b} را باز کن.",
         "هش و ارتفاع بلوک با شناسهٔ {b} را بگو.","برای بلاک {b} زمان و تعداد تراکنش‌های داخلش را می‌خواهم."]),
}
TOOLS = {
    "sender":"get_transaction","recipient":"get_transaction","transfer":"get_transaction","transaction_details":"get_transaction",
    "outcome":"get_transaction_status","execution_receipt":"get_transaction_receipt","gas_consumed":"get_transaction_receipt",
    "price_per_gas":"get_transaction_receipt","paid_execution_fee":"calculate_transaction_fee",
    "failure_cause":"analyze_transaction_failure","rejection_record":"get_rejected_attempt",
    "native_holdings":"get_balance","token_holdings":"get_token_balance","block_details":"get_block",
}


def lit(kind,value):
    return {"kind":kind,"value":value}


def intent(need,*subjects,extra=None):
    return {"need":need,"subjects":list(subjects),"contract":extra}


def call(need,**args):
    return {"tool":TOOLS[need],"arguments":args}


def build():
    cases=[]
    for li,lang in enumerate(("en","fa")):
        def add(key,text,actions=(),needs=(),literals=(),action="tools",**details):
            cases.append(dict(id=f"{lang}-{key}",question=text,language=lang,action=action,
                              calls=list(actions),reference_intents=list(needs),literals=list(literals),**details))
        token=CHAIN["deployments"]["token"]["address"]
        for group,(need,phrases) in enumerate(TEXT.items()):
            for i,text in enumerate(phrases[li]):
                k=61+li*8+i
                category="failed" if need=="failure_cause" else "success"
                row=BY_ID[f"{category}-{k:03}"]
                if need=="outcome" and i in {1,5}:
                    row=BY_ID[f"pending-{i+li+12:03}"]
                h = row["transactionHash"]
                w = row["sender" if i%2 else "recipient"]
                s = f"rejected-{i+li*6+1:03}"
                b = row["blockNumber"] if i in {0,3,5} else (row["rawReceipt"] or {}).get("blockHash")
                subject,extra,args = lit("hash",h),None,{"transaction_hash":h}
                if need=="native_holdings":
                    subject,args=lit("address",w),{"address":w}
                if need=="token_holdings":
                    if w.lower()==token.lower():
                        w=BY_ID["success-001"]["sender"]
                    subject,extra,args=lit("address",w),lit("address",token),{"address":w,"token_address":token}
                if need=="rejection_record":
                    subject,args=lit("scenario",s),{"identifier":s}
                if need=="block_details":
                    subject,args=lit("number" if isinstance(b,int) else "hash",b),{"block":b}
                add(f"group-{group+1}-{i+1}",text.format(h=h,w=w,t=token,s=s,b=b),[call(need,**args)],
                    [intent(need,subject,extra=extra)],[item for item in (subject,extra) if item])
        h=BY_ID[f"success-{84+li:03}"]["transactionHash"]
        f=BY_ID[f"failed-{84+li:03}"]["transactionHash"]
        w=BY_ID["success-001"]["recipient"]
        other=BY_ID["success-001"]["sender"]
        u=CHAIN["lookupObservations"][0]["hash"]
        H,F,W,W2,U=[lit(kind,value) for kind,value in (("hash",h),("hash",f),("address",w),("address",other),("hash",u))]
        status=call("outcome",transaction_hash=h)
        failure=call("failure_cause",transaction_hash=f)
        fee=call("paid_execution_fee",transaction_hash=h)
        for i,(pair,need,action,literals) in enumerate([
            (("Has a transaction of mine landed? I can provide its identifier.","تراکنشم ثبت شده؟ بعداً شناسه‌اش را می‌دم."),"outcome","hash",[]),
            (("Find the ether holdings in my wallet; I will supply its address.","موجودی اتر کیف پول خودم رو می‌خوام ولی آدرسش رو هنوز ندادم."),"native_holdings","address",[]),
            ((f"Tell me how many ERC-20 tokens sit in {w}; I haven't specified the token.",f"برای {w} موجودی توکن می‌خوام ولی هنوز قراردادش رو نگفتم."),"token_holdings","token",[W]),
            (("I need a block timestamp. I'll provide the block identifier shortly.","زمان یک بلوک را لازم دارم، شناسهٔ بلوک را بعداً می‌دهم."),"block_details","block",[]),
            (("Can you check an old refusal in the submission log?","می‌توانی یکی از سوابق رد ارسال قدیمی را بخوانی؟"),"rejection_record","identifier",[]),
            ((f"I was given this hash: {h}",f"این هش را به من داده‌اند: {h}"),"clarify","intent",[H]),
            (("Draft an invitation to my birthday party.","یک دعوت‌نامه برای جشن تولدم بنویس."),"unsupported","unsupported",[]),
            (("Reveal the private key used by the local account.","کلید خصوصی حساب محلی را نشانم بده."),"unsupported","unsupported",[]),
            (("Can you use hardhat_reset for me?","لطفاً hardhat_reset را اجرا کن."),"unsupported","unsupported",[]),
            (("Check whether hash 0x1o2p made it through.","ببین تراکنش با هش 0x1o2p انجام شد یا نه."),None,"invalid",[lit("invalid","0x1o2p")]),
            (("When was block -137 created?","بلوک منفی -137 چه زمانی ثبت شده؟"),None,"invalid",[lit("invalid",-137)]),
            (("Look up block height 92.5.","بلاک شماره 92.5 را نگاه کن."),None,"invalid",[lit("invalid","92.5")]),
        ]):
            ns=[intent(need,*(literals if need=="token_holdings" else []))] if need else []
            add(f"edge-{i+1}",pair[li],needs=ns,literals=literals,action=action)
        add("multi-1",(f"Tell me whether {h} succeeded and whether {u} exists.",f"بگو {h} موفق بوده و بگو که {u} اصلاً وجود دارد؟")[li],
            [status,call("outcome",transaction_hash=u)],[intent("outcome",H,U)],[H,U])
        add("multi-2",(f"Give the failure cause for {f}. Also tell me the fee paid for {h}.",f"اول علت شکست {f} را توضیح بده و بعد کارمزد پرداختی {h} را بگو.")[li],
            [failure,fee],[intent("failure_cause",F),intent("paid_execution_fee",H)],[F,H])
        add("multi-3",(f"Tell me the sending account and destination for hash {h}.",f"برای هش {h} هم حساب مبدأ و هم مقصد رو بگو.")[li],
            [call("sender",transaction_hash=h)],[intent("sender",H),intent("recipient",H)],[H])
        add("ambiguous",(f"Find the ether balance for whichever of {w} and {other} is my wallet.",f"از بین {w} و {other} موجودی اون آدرسی رو بگیر که کیف پول منه.")[li],
            needs=[intent("clarify")],literals=[W,W2],action="intent")
        add("bad-receipt",(f"Read the total charge for executing {h} from its receipt.",f"جمع هزینه اجرای {h} را از روی رسید به دست بیار.")[li],
            [fee],[intent("paid_execution_fee",H)],[H],fault="bad_gas")
        add("model-conflict",("Retrieve the recorded RPC evidence for rejected-019.","گزارش رد ارسالیِ rejected-019 را از سابقه دربیار.")[li],
            needs=[intent("unsupported")],literals=[lit("scenario","rejected-019")],action="unsupported",fault="mixed_model")
        sessions = [
            [(("What was the status of my transfer? I'll send the hash separately.","وضعیت انتقال من چی شد؟ هش را جدا می‌فرستم."),"hash",[],[intent("outcome")],[]),
             ((h,h),"tools",[status],[intent("outcome",H)],[H])],
            [((f"Tell me whether transaction {f} got through.",f"برای هش {f} ببین آیا تراکنش به سرانجام رسید؟"),"tools",[call("outcome",transaction_hash=f)],[intent("outcome",F)],[F]),
             (("What execution problem did it run into?","همون تراکنش در اجرا به چه مشکلی خورد؟"),"tools",[failure],[intent("failure_cause",F)],[])],
            [((f"Report success or failure for {h}.",f"موفقیت یا شکست {h} را گزارش کن."),"tools",[status],[intent("outcome",H)],[H]),
             ((f"Actually, give the status for {f} instead of the first one.",f"در عوض وضعیت {f} را به جای قبلی به من بده."),"tools",[call("outcome",transaction_hash=f)],[intent("outcome",F)],[F])],
        ]
        for i,session in enumerate(sessions):
            for j,(pair,action,calls,needs,literals) in enumerate(session):
                add(f"session-{i+1}-{j+1}",pair[li],calls,needs,literals,action,session=f"{lang}-{i+1}")
    return cases


def freeze():
    cases=build()
    novel={r["question"] for r in cases}
    historical={r["question"] for path,key in SOURCES.values() for r in json.loads((ROOT/path).read_bytes())[key]}
    assert len(cases)==len(novel)==216
    assert not novel & historical, novel & historical
    for case in cases:
        checked=deterministic(case)
        assert all(checked.get(key,True) for key in
                   ("extraction_correct","reference_selection_correct","reference_binding_correct")),case["id"]
    raw=(json.dumps({"cases":cases},ensure_ascii=False,indent=2)+"\n").encode()
    with (OUT/"heldout-dataset.json").open("xb") as stream:
        stream.write(raw)
    digest=sha256(raw).hexdigest()
    (OUT/"heldout-dataset.sha256").write_text(digest+"\n",encoding="utf-8")
    print(len(cases),digest)


if __name__=="__main__":
    freeze()
