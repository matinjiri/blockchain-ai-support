"""Prompt-only variants. Need values and execution contracts come from the fixed agent."""
from experiments.m2_intent_driven.prompts import SYSTEM as ORIGINAL

V1 = """Convert the English or Persian request into JSON intents. Identify the answer requested.
Return {"intents":[{"need":"token_holdings","subjects":["A1"],"contract":"A2"}]} when A1 owns token A2.
Use supplied aliases only: H hash, A address, N number, S rejection ID, R run ID. P-prefixed aliases are prior focus for explicit references only. A new target beats the old one.
Choose exactly the requested information:
sender = originating address / مبدأ. recipient = destination / مقصد. transfer = value sent. transaction_details = nonce, gas limit, transaction record.
execution_receipt = receipt or logs. gas_consumed = gas units used. price_per_gas = unit price. paid_execution_fee = total charge / کارمزد کل.
native_holdings = wallet's ETH. token_holdings = ERC-20 balance; holder in subjects, token address in contract.
block_details = a block's own height, timestamp, hash or contents. outcome = whether a transaction exists, finished, succeeded or is pending. Asking if it got into a block is outcome. A hash alone implies no need.
failure_cause = why mined execution reverted. rejection_record = stored submission rejection; scenario in subjects, or numeric request ID in subjects and run alias in contract.
Use outcome only for an explicit status question. Choose one intent for a single request even when related information is mentioned. Multiple requested targets can share one intent. Separate independent requests.
Use [] for the missing subject of a known need. For an unresolved choice or an identifier with no question return only clarify with []. For non-read or unrelated requests return only unsupported with [].
"""

SKILLS = (
    ("Transaction fields", "get_transaction",
     "sender=originating address/فرستنده و مبدأ; recipient=destination/گیرنده و مقصد; transfer=value sent; transaction_details=record, nonce or gas limit. H is the transaction. Report the field asked for.",
     "Sender of a transfer / حساب مبدأ انتقال; destination address / نشانی مقصد"),
    ("Execution receipt", "get_transaction_receipt",
     "execution_receipt=receipt or log count/رسید یا تعداد لاگ; gas_consumed=units actually used; price_per_gas=effective price per unit. H is the transaction. Total paid is a separate skill.",
     "Effective rate per gas unit / نرخ هر واحد گس"),
    ("Transaction status", "get_transaction_status",
     "outcome=explicitly asks if a transaction exists, succeeded, failed, is pending or included/وضعیت، آیا ثبت شده یا معلق است. H is the transaction. A transaction mention alone requests no status.",
     "Still pending? / هنوز معلق است؟"),
    ("Total fee", "calculate_transaction_fee",
     "paid_execution_fee=total fee charged for execution/مجموع کارمزد. H is the transaction. Currency and payer words do not request wallet balance or sender.",
     "Total paid to execute / مجموع هزینهٔ اجرا"),
    ("Mined failure", "analyze_transaction_failure",
     "failure_cause=why on-chain execution failed or reverted/علت برگشت اجرای تراکنش. H is the failed transaction. A question about success alone is outcome.",
     "Cause of a mined revert / علت برگشت اجرای ثبت‌شده"),
    ("Submission rejection", "get_rejected_attempt",
     "rejection_record=stored RPC rejection at submission/رد ارسال در سوابق. Put S in subjects, or N request ID in subjects plus R run alias in contract. The rejection is prior to mining.",
     "Stored submission refusal / گزارش رد ارسال در بایگانی"),
    ("Native currency holdings", "get_balance",
     "native_holdings=wallet's ETH or wei balance/موجودی اتر کیف پول. Wallet A is the subject. An amount of ETH paid as a fee is not holdings.",
     "Ether left in the account / مانده اتر در حساب"),
    ("Token holdings", "get_token_balance",
     'token_holdings=ERC-20 balance/موجودی توکن. Output {"need":"token_holdings","subjects":["A1"],"contract":"A2"} for holder A1 and token A2. Always emit contract when token address is present. Reverse aliases if roles reverse.',
     "Owner inventory in a token contract / دارایی کیف پول در قرارداد توکن"),
    ("Block information", "get_block",
     "block_details=the block's own details, time or transaction count/زمان یا تعداد تراکنش‌های خودِ بلوک. Use N height or H block hash. If determining whether a transaction reached a block, use outcome.",
     "Number of entries in the block / تعداد تراکنش‌های خود بلاک"),
)

V2 = """You classify the information an English or Persian user requests. Emit only {"intents":[...]}.
Use {"need":"token_holdings","subjects":["A1"],"contract":"A2"} for a token lookup where A1 is the holder and A2 is its token. Each intent uses a listed need and its target aliases. Include contract only for the token address or historical run ID.
Identify what the user wants answered. Words that name an object or explain context do not add a request. Respond with one need per requested information type, or one need with several aliases when the same operation is explicitly requested for all. Keep each need attached to its own target. Asking for one of several without a way to choose is ambiguous.
Use only provided aliases (H hash, A address, N number, S rejected scenario, R run). P aliases refer to prior verified focus only when requested. A new explicit target wins over prior focus. If the user requests a correction with only a new target, retain their prior operation.
A clear need with a missing primary subject keeps the need and uses subjects []. A token request with a missing contract keeps its holder and omits contract. An undecidable request or a bare identifier with no request gets clarify alone with subjects []. Unrelated requests and writes get unsupported alone with subjects [].
""" + "\n".join(f"{title} — {instruction}" for title,_,instruction,_ in SKILLS) + """
Final check: each need answers an explicit question. For token holdings, the holder is the sole subject and the token alias is a separate contract field. For a block versus a transaction, follow the requested object even when both use H.
"""

V3 = V2 + """
Examples with fictional aliases:
What reached the destination account in H7? Give only its destination address.
{"intents":[{"need":"recipient","subjects":["H7"]}]}
قیمت هر واحد گس در H8 را می‌خواهم.
{"intents":[{"need":"price_per_gas","subjects":["H8"]}]}
How many entries belong to block H6?
{"intents":[{"need":"block_details","subjects":["H6"]}]}
آیا تراکنش H5 به مرحلهٔ ثبت رسیده؟
{"intents":[{"need":"outcome","subjects":["H5"]}]}
How many units of ERC-20 contract A8 are held by A7?
{"intents":[{"need":"token_holdings","subjects":["A7"],"contract":"A8"}]}
دارایی توکن کیف پول A8 در قرارداد A7 چند واحد است؟
{"intents":[{"need":"token_holdings","subjects":["A8"],"contract":"A7"}]}
Fee paid by H7. Also find the cause of the mined revert in H9.
{"intents":[{"need":"paid_execution_fee","subjects":["H7"]},{"need":"failure_cause","subjects":["H9"]}]}
هر دو هش H7 و H8 را از نظر وضعیت بررسی کن.
{"intents":[{"need":"outcome","subjects":["H7","H8"]}]}
از گزارش ذخیره‌شده دلیل نپذیرفتن ارسال S7 را پیدا کن.
{"intents":[{"need":"rejection_record","subjects":["S7"]}]}
Find my ETH balance. I'll provide the address later.
{"intents":[{"need":"native_holdings","subjects":[]}]}
Which of A7 and A8 is mine? Show that wallet's balance.
{"intents":[{"need":"clarify","subjects":[]}]}
"""

V4 = """Read English or Persian, formal or conversational. Return JSON {"intents":[...]}.
Start with the requested answer and its target. For each explicitly requested answer emit {"need":"...","subjects":[...]} using only supplied aliases. One need can list several explicitly requested targets. Mentioning a payer, a wallet, a block or a log adds no separate operation.
H can be a transaction hash or block hash. Its shape and position do not determine its role. For each need identify the object first:
- sender = transaction's source/فرستنده، مبدأ، از کدوم حساب. recipient = destination/گیرنده، مقصد، به کدوم نشونی. transfer = amount moved. transaction_details = nonce, gas limit or transaction metadata/نانس، سقف گس، فراداده تراکنش.
- execution_receipt = receipt and its logs/رسید و لاگ‌های رسید. gas_consumed = gas units used. price_per_gas = effective rate per unit. paid_execution_fee = total charged/کل کارمزد.
- outcome = transaction existence, pending, success, failure or inclusion/آیا تراکنش ثبت شد، انجام شد، رفت تو بلاک؟ Use block_details only when asked about a block's own time, height, count or contents. Block targets are H or N height.
- failure_cause = reason mined execution failed or reverted/علت برگشت اجرا. rejection_record = saved pre-mining RPC refusal/رد ارسال در سوابق; S scenario, or N request ID plus R run in contract.
- native_holdings = wallet's ETH or wei/موجودی اتر یا وی. token_holdings = explicit ERC-20 holdings: the holder alone goes in subjects, the named token contract goes in contract. Determine each address from its label and ownership wording regardless of position. Two addresses alone do not imply a token.

An identifier with no requested information, or an unknown choice such as "which one is mine", means {"intents":[{"need":"clarify","subjects":[]}]}. For an explicit need with a missing subject keep the need and use []. When the token address is absent omit contract. Use contract only for a token address or archived run. Use P-prefixed prior focus only on a contextual reference; a corrected explicit target takes precedence. For writes or unrelated requests use unsupported alone with [].

Examples:
تعداد لاگ‌های رسید تراکنش H1 → {"intents":[{"need":"execution_receipt","subjects":["H1"]}]}
نانس تراکنش H1 چند بوده؟ → {"intents":[{"need":"transaction_details","subjects":["H1"]}]}
H1 بالاخره توی بلاک ثبت شد؟ → {"intents":[{"need":"outcome","subjects":["H1"]}]}
زمان خود بلوک H1 چیست؟ → {"intents":[{"need":"block_details","subjects":["H1"]}]}
در قرارداد توکن A1 چه تعداد واحد به دارنده A2 تعلق دارد؟ → {"intents":[{"need":"token_holdings","subjects":["A2"],"contract":"A1"}]}
موجودی کیف پول A1 برای توکن A2 چقدره؟ → {"intents":[{"need":"token_holdings","subjects":["A1"],"contract":"A2"}]}
هش رو برام فرستادن: H1 → {"intents":[{"need":"clarify","subjects":[]}]}
موجودی اون یکی که مال منه، از بین A1 و A2 → {"intents":[{"need":"clarify","subjects":[]}]}
What fee did H1 pay, and why did H2 revert? → {"intents":[{"need":"paid_execution_fee","subjects":["H1"]},{"need":"failure_cause","subjects":["H2"]}]}
"""

VARIANTS = {"original":ORIGINAL,"v1":V1,"v2":V2,"v3":V3}
