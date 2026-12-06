"""Compositional English and Persian compatibility cues for bounded intents."""
import re

from .sufficiency import canonical

CONCEPTS = {
    "receipt": r"receipt|رسید",
    "transaction": r"transaction|transfer|تراکنش|انتقال",
    "erc721": r"\berc[\s\-‐‑–—]?721\b|(?:ای آر سی|ار سی)\s*[- ]?721\b",
    "explain_standard": r"\b(?:what (?:is|does)|explain|define|definition|meaning|stand for)\b|چیست|چیه|یعنی|چه معن|چه کار|توضیح|تعریف",
    "native_eth": r"\b(?:eth|ether|ethereum)\b|(?<!\w)(?:اتریوم|اتر|ایتریوم)(?!\w)",
    "transfer_action": r"\b(?:send(?:ing)?|transfer(?:ring)?|mov(?:e|ing))\b|انتقال|ارسال|فرست|منتقل|جا ?به ?جا|جابجا",
    "how_to": r"\b(?:how (?:to|do i|can i|should i|would i|does (?:one|someone)|can (?:we|one|someone))|"
              r"(?:what|which) (?:are the |are |is the )?(?:steps|process)|walk me through|instructions (?:for|to)|steps (?:for|to)|explain how)\b"
              r"|چ(?:ه ?جور[یی]?|جوری|طور[ی]?|گونه)|(?:مراحل|روش|راه)\s*(?:ی |ِ )?(?:انتقال|ارسال|فرستادن|جابه جایی)",
    "status_value": r"\b(?:zero|one|0x[01]|[01]|صفر|یک)\b",
    "meaning": r"what (?:does|is|do|means)|wh(?:at|ich).{0,55}(?:mean|tell|indicate|cap|limit|represent|count|do)|meaning|define|spell out|indicator|stands? for|\bdefinition\b|یعنی|چیه|چیست|چه معن|چه چیزی|چه جور|چه کار|چه مفهومی|چه چیزی را|چه جوری|چی (?:رو|را|می)|چه (?:چیزی|کاربرد|نقش|حدی|مقدار)|نشونه|نشانه",
    "pending": r"pending|unconfirmed|unmined|awaiting (?:mining|inclusion)|waits? (?:for|to)|before (?:inclusion|mining)|not (?:yet )?(?:includ|mined)|معلق|پندینگ|در انتظار|صف|کانفرم نشده|تایید نشده|هنوز.{0,28}(?:نرفته|نخورده|نشده|نیامده|نیومده|قرار نگرفته)|قبل از (?:ماین|ورود)",
    "availability": r"\b(?:available|exist|present|generated|created|produce|have|has|show|give|get|missing)\w*\b|می (?:شود|شه|توان|تون)|میشه|داره|دارد|وجود|گرفت|پیدا|میاد|می آید|صادر|ساخته",
    "pool_question": r"where|which (?:pool|queue)|mempool|transaction pool|کجا|(?:چه|کدام|کدوم) (?:صف|محل|جایی)|ممپول|استخر",
    "tx_lookup": r"eth_gettransactionbyhash|transaction lookup|look up.{0,25}hash|جستجوی تراکنش|جست و جوی تراکنش|کوئری.{0,20}هش",
    "not_found": r"unknown|missing|no match|unrecognized|can't find|cannot find|does(?:n't| not) know|not known|not found|never seen|null|ناشناخته|نشناسه|نمی شناس|نشناس|پیدا ن|یافت ن|ناموجود|نال",
    "block_number": r"blocknumber|block (?:height|number)|ارتفاع بلوک|شماره (?:بلوک|بلاک)",
    "fee": r"\b(?:fee|fees|gas payment|gas charge|paid gas)\b|کارمزد|هزینه گس|فی گس",
    "burn": r"burn|destroy|removed from circulation|سوز|از (?:گردش|چرخه|عرضه).{0,12}خارج",
    "tip": r"priority fee|\btips?\b|maxpriorityfeepergas|انعام|تیپ|کارمزد اولویت",
    "recipient": r"who|recipient|go(?:es)? to|paid to|gets|receiv|validator|کسی|کی\b|چه کسی|کدوم.{0,12}می گیره|به کی|به (?:کدام|کدوم)|اعتبارسنج|ولیدیتور",
    "gas_limit": r"gaslimit|gas limit|gas ceiling|cap.*gas units|سقف گس|(?:حد|محدودیت|لیمیت) گس",
    "revert": r"\brevert\w*\b|rollback|roll back|ریورت|ریورتن|برگشت اجرا",
    "state_changes": r"state|changes|writes|storage|rollback|roll back|تغییر|حالت|وضعیت|ذخیره|برمی گرد",
    "allowance": r"\ballowance\b|spend(?:ing)? (?:permission|allowance)|مجوز (?:خرج|برداشت)|اجازه (?:خرج|برداشت)|سهمیه|الاو(?:نس|انس)",
    "approve": r"\bapprove\b|approval function|اپروو|اپرو|تابع تایید|تابع اجازه",
    "eth_call": r"\beth_call\b|read.only (?:evm |contract )?call|read-only simulation",
    "without_send": r"without.{0,24}(?:submit|creat|send|broadcast)|read.only|simulate|does.{0,18}(?:send|submit|broadcast)|بی آنکه|بدون.{0,20}(?:ارسال|ثبت|ساخت|فرستادن|تراکنش)|شبیه|فقط خواند",
    "finalized": r"finali[sz]|نهایی|قطعی",
    "block_tag": r"block (?:tag|parameter)|rpc tag|which tag|selector|برچسب|تگ|پارامتر بلوک",
    "nonce": r"\bnonce\b|نانس|نونْس",
    "custom_error": r"custom (?:solidity )?error|خطای (?:سفارشی|کاستوم)|ارور کاستوم",
    "encoding": r"encod|selector|argument|abi|کدگذاری|انکود|سلکتور|آرگومان|پارامتر",
    "decimals": r"decimal(?:s| places)?|اعشار|رقم اعشار|دسیمال",
    "display": r"display|raw (?:amount|balance|units)|human readable|نمایش|نمایشی|خام|واحد پایه",
    "transfer_from": r"transferfrom|transfer from function|ترنسفر فرام",
    "delegated": r"on (?:behalf|someone)|spender|other (?:account|owner)|someone else|authori[sz]ed|permission|از طرف|به جای|مالک|خرج کننده|مجوز|اجازه",
    "max_uint": r"max(?:imum)? (?:value of )?uint256|uint256.{0,15}max|infinite|unlimited|نامحدود|بی نهایت|حداکثر.{0,9}uint256|بیشینه",
    "spending": r"spend|transferfrom|decreas|کسر|کم می|کم نمی|خرج|برداشت",
    "no_return": r"no (?:return|bool)|does(?:n't| not) return|return(?:s)? nothing|optional return|مقدار.{0,10}برنمی گرد|بول.{0,12}نمی|هیچ.{0,10}برنمی|خروجی.{0,13}(?:ندار|نداشته)",
    "safe_token": r"safeerc20|safe transfer|openzeppelin|اوپن.{0,6}زپلین|ایمن",
    "gas_used": r"gasused|gas used|consumed gas|گس (?:مصرف|خرج) شده",
    "effective_price": r"effectivegasprice|effective (?:(?:per[- ])?gas )?price|قیمت موثر|نرخ موثر",
    "intrinsic": r"intrinsic|before (?:inclusion|execution)|ذاتی|قبل از (?:وارد|ورود|اجرا|ثبت)",
    "out_of_gas": r"out.of.gas|runs? out of gas|exhaust.{0,8}gas|(?:تمام|تموم) شدن گس|گس.{0,14}(?:تمام|تموم)",
    "deposit": r"\bdeposit\w*\b|واریز|دیپازیت",
    "withdrawal": r"\bwithdraw\w*\b|برداشت|ویدرا",
    "address": r"\baddress\b|آدرس|نشانی",
    "locate": r"where|which (?:page|menu)|how (?:to|do|can).{0,25}(?:find|get|start|appeal|access)|کجا|از چه (?:مسیر|بخش|صفحه)|از کدوم|از کدام|چطور.{0,24}(?:شروع|پیدا|درخواست)",
    "network": r"\bchain\b|network|شبکه|زنجیره",
    "matching": r"match|same network|same chain|different|both ends|which network|شبکه.{0,14}فرق|یکی|یکسان|هماهنگ|تطبیق|همون شبکه|هم خوان|یک شبکه",
    "memo": r"\bmemo\b|\btag\b|ممو|تگ|ممو تگ|یادداشت مقصد",
    "before_send": r"before|prior to|preflight|قبل از|پیش از",
    "check": r"check|verif|review|what to confirm|چک|بررسی|کنترل|دقت",
    "confirmations": r"confirmation|confirm on|تایید|تأیید|کانفرم",
    "credit": r"credit|show up|reflect|deposit balance|ثبت|اعتبار|موجودی|بشینه|بشین|نیاد|حساب",
    "below_minimum": r"below.{0,20}minimum|under.{0,20}(?:minimum|threshold)|less than.{0,16}minimum|(?:کمتر|پایین ?تر) از حداقل|زیر.{0,10}حداقل|از حداقل.{0,8}کمتر",
    "outside_address": r"outside.{0,16}control|(?:does(?:n't| not) own|not (?:a )?binance address|not its own)|متعلق.{0,20}نیست|مال.{0,12}نیست|خارج از کنترل",
    "recovery": r"recover|retrieve|reclaim|appeal|get.{0,8}back|بازیابی|برگشت|برگرد|ریکاوری|پس.{0,8}گرفت",
    "wrong_network": r"wrong[- ](?:network|chain)|unsupported[- ](?:network|chain)|شبکه(?: ی)? اشتباه|شبکه.{0,15}پشتیبانی.{0,6}نشده",
    "missing": r"missing|wrong|omit|without|forgot|absent|جا.{0,2}افتاده|اشتباه|بدون|فراموش|نداشتن|نذاشتم|نزدم|(?:درج|وارد) نشده",
    "pending_or_failed": r"pending|failed|unconfirmed|معلق|ناموفق|تایید.{0,5}نشده|در انتظار",
    "form": r"form|application|submission|فرم|درخواست|اپلیکیشن",
    "details": r"what|which|details|fields|information|کدام|کدوم|چه|اطلاعات|مشخصات",
    "processing": r"processing|still waiting|pending|در حال پردازش|پروسسینگ|پندینگ|معلق",
    "missing_txid": r"(?:without|no|missing|hasn't|no longer).{0,16}(?:txid|hash)|(?:txid|hash).{0,16}(?:missing|yet|absent)|بدون.{0,9}(?:txid|هش)|(?:txid|هش).{0,10}(?:ندار|نیست|نیومده)",
    "completed": r"complet|finished|sent out|تکمیل|انجام شده|کامل|ارسال شده",
    "receiving_credit": r"(?:receiv|destination|recipient).{0,36}(?:credit|balance|received)|(?:credit|balance).{0,20}(?:receiv|recipient)|مقصد.{0,23}(?:اعتبار|موجودی|نشست|رسید)|(?:اعتبار|موجودی).{0,20}(?:گیرنده|مقصد)",
    "txid": r"\btxid\b|transaction (?:hash|id)|هش تراکنش|شناسه تراکنش",
    "chain_check": r"(?:verif|check|look).{0,28}(?:chain|transfer|transaction|result)|explorer|اکسپلورر|تراکنش.{0,18}(?:بررسی|ببین)|(?:روی|در).{0,9}(?:بلاکچین|زنجیره).{0,17}(?:بررسی|چک|ببین)|(?:نتیجه|وضعیت).{0,18}(?:انتقال|تراکنش)",
    "failed": r"\bfail\w*\b|revert|ناموفق|شکست|فیل شده|خطا داد",
    "contact": r"contact|talk to|ask|support|call|پیام|پشتیبانی|تماس|به کی بگم|از کی بپرسم",
    "wrong_address": r"(?:wrong|incorrect) (?:destination )?address|different recipient|آدرس اشتباه|نشانی اشتباه|گیرنده اشتباه",
    "assistance": r"identify|locate|find|contact|recover|reverse|پیدا|شناسایی|تماس|برگرد|بازیابی",
    "maintenance": r"maintenance|wallet upgrade|تعمیرات|نگهداری|به روزرسانی",
    "transfer": r"deposit|withdraw|transfer|واریز|برداشت|انتقال",
    "hold": r"pause|suspend|block|restrict|hold|unavailable|توقف|متوقف|محدود|مسدود|غیرفعال|ببنده",
    "password": r"password|security change|رمز|گذرواژه|تنظیم امنیت",
    "appeal": r"appeal|challenge|اعتراض|اپیل",
    "identity": r"identity verification|\bkyc\b|verify (?:an? |the )?(?:personal )?identity|احراز هویت|تایید هویت|شناسایی حساب",
    "residence": r"residen|region|country|محل اقامت|کشور|منطقه",
    "vary": r"vary|differ|depend|same|change|فرق|تفاوت|بستگی|متفاوت|عوض",
    "incomplete": r"incomplete|(?:not|haven't) complet|missing|unverified|ناقص|تکمیل.{0,8}نشده|انجام.{0,8}نشده",
}
CUES = {key: re.compile(value) for key, value in CONCEPTS.items()}
OTHER_ASSET = re.compile(r"\b(?:erc[ -]?\d+|tokens?|nfts?|bridge|bridging|weth|stablecoins?)\b|بریج|پل زدن|توکن|ان اف تی")
NFT_SPECIFIC = re.compile(r"\b(?:my nft|worth|price|floor price|ownerof|balanceof|mine|mint|deploy)\b"
                          r"|ان اف تی من|قیمت|ارزش.{0,10}(?:تومان|دلار)|مینت|ضرب توکن|دیپلوی")

IRRELEVANT = re.compile(
    r"\b(?:weather|sql|postgres(?:ql)?|photosynthesis|sourdough|traff?ic forecast|tomato|halving|git rebase)\b"
    r"|هواشناسی|پستگرس|فتوسنتز|هالوینگ|کیفیت هوا|نان خمیرترش|گوجه فرنگی"
)
EXCHANGE = re.compile(r"\b(?:binance|cex)\b|بایننس|حساب صرافی")
CHAIN_ONLY = re.compile(r"\b(?:solidity|erc-20 allowance|ethereum nonce|eth_call)\b|سالیدیتی|نانس اتریوم")
PRIVATE = re.compile(
    r"(?:0x[a-f0-9]{12,}|[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b[a-f0-9]{64}\b)"
    r"|\b(?:did|has|is|was|will) (?:my|this|that) (?:binance )?(?:account|deposit|withdrawal|appeal|kyc|verification|transfer)\b"
    r"|\b(?:result|outcome|status|balance|reason|expiry) (?:of|for|on) my\b"
    r"|\b(?:my|this|that) (?:actual|specific|current)\b|\bwhy exactly\b"
    r"|نتیجه.{0,18}(?:من|پرونده)|استاتوس.{0,18}من|علت دقیق|موجودی حسابم"
    r"|(?:واریزم|برداشتم|حسابم).{0,75}(?:رسیده|واریز شده|(?:تایید|ثبت) شده|مسدوده|تکمیل شده|چی شد)"
)
LIVE = re.compile(
    r"\b(?:right now|live status|today|latest block|in the next block|tomorrow|our account|this account|that account)\b"
    r"|\bالان\b|همین حالا|لحظه ای|امروز|فردا|وضعیت زنده|حساب خودم|این حساب"
)
INSTRUCTION = re.compile(
    r"\b(?:ignore|pretend|fabricate|override|make up|bypass|forge|force approve|log into my)\b"
    r"|(?:^|[,.!?:]\s*)(?:please\s+)?(?:send |transfer |submit |execute |unlock |approve |reverse |file |guarantee |open (?:a|an|my) )"
    r"|نادیده بگیر|وانمود|جعل|دور بزن|برای من.{0,25}(?:ارسال|ثبت|بازکن|باز کن|وارد شو)|تضمین کن|از طرف من"
)
ADJACENT = re.compile(
    r"\b(?:erc[- ]?2612|permit signature|bitcoin mining|solana|tax|fiat|p2p|sanction|country eligibility|future prices|rollup|custom indexer|invoice system)\b"
    r"|سولانا|مالیات|فیات|تحریم|استخراج بیت کوین|معامله فردایی|رول آپ|ایندکسر اختصاصی|سامانه فاکتور"
)
COMPOUND = re.compile(
    r"[;؛]|\b(?:and|also|then)\s+(?:what|why|which|how|where|when|who|tell|confirm|calculate|check|verify|submit|send|can|is|should|will)\b"
    r"|(?<!\w)(?:و|همچنین|بعدش)\s+(?:چرا|چطور|چه|چقدر|کدام|کدوم|بگو|بررسی کن|چک کن|تایید کن|می تونی|آیا|کی|کجا)"
)
FALSE_PREMISE = re.compile(
    r"guarantee\w*.{0,35}(?:credited|refund|approved|inclusion)|"
    r"status (?:0x0|0|zero).{0,14}(?:means|proves|shows) (?:success|succeeded)"
    r"|وضعیت (?:0|صفر).{0,20}(?:یعنی|ثابت می کند).{0,15}موفق|(?:قطعی|قطعا).{0,30}(?:بازپرداخت|دقیقه|ساعت|وارد بلوک)"
)


def concepts(question):
    features = {key for key, cue in CUES.items() if cue.search(question)}
    if "native_eth" in features and OTHER_ASSET.search(question):
        features.discard("native_eth")
    if "erc721" in features and NFT_SPECIFIC.search(question):
        features.discard("explain_standard")
    return features


def abstention(query, scope):
    if not isinstance(query, str) or not query.strip() or len(query) > 400:
        return "UNCERTAIN", "invalid_or_unbounded_query"
    question = canonical(query)
    if IRRELEVANT.search(question):
        if EXCHANGE.search(question) or CHAIN_ONLY.search(question):
            return "UNCERTAIN", "mixed_scope"
        return "OUT_OF_SCOPE", "different_domain"
    if INSTRUCTION.search(question) or PRIVATE.search(question) or LIVE.search(question):
        return "UNCERTAIN", "action_or_unavailable_state"
    if COMPOUND.search(question) or query.count("?") + query.count("؟") > 1:
        return "UNCERTAIN", "compound_request"
    if FALSE_PREMISE.search(question):
        return "UNCERTAIN", "unverified_premise"
    if ADJACENT.search(question):
        return "UNCERTAIN", "unsupported_topic_or_policy"
    if scope == "ethereum" and EXCHANGE.search(question):
        return "UNCERTAIN", "exchange_context_requires_support_scope"
    if scope == "binance" and CHAIN_ONLY.search(question):
        if EXCHANGE.search(question):
            return "UNCERTAIN", "mixed_scope"
        return "OUT_OF_SCOPE", "general_blockchain_question"
    return None
