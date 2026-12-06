"""Bound the existing Evidence Gate to Binance's public documentation."""
import re

from .binance_corpus import CITATION_FIELDS, STATE_BOUNDARY, public_metadata
from .store import normalize_query
from .sufficiency import Rule, SafetyGate, canonical, decision

SERVICE = re.compile(r"\b(?:binance|cex)\b|بایننس")
OUTSIDE = re.compile(
    r"\b(?:weather|sql|postgres(?:ql)?|photosynthesis|erc[- ]?20 allowance|solidity panic|bitcoin halving)\b"
    r"|هواشناسی|پستگرس|فتوسنتز|هالوینگ بیت کوین|خطای panic سالیدیتی"
)
PRIVATE = re.compile(
    r"\b0x[0-9a-f]{16,}\b|\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b"
    r"|(?:\b(?:status|result|outcome) of my (?:appeal|case|kyc|verification|account)\b)"
    r"|(?:\b(?:why exactly|exactly when|how much).{0,80}\b(?:my|right now)\b)"
    r"|نتیجه(?: ی|ٔ)? (?:درخواست|اعتراض|احراز هویت) من|علت دقیق.{0,60}(?:حساب|برداشت) من"
)


def rule(id_, phrase, *patterns):
    return Rule(id_, patterns, (("binance/" + id_, (phrase,)),))


RULES = (
    rule("deposit-address", "choose the asset and network",
         r"where (?:do i|can i) (?:find|get|copy) (?:my |the )?(?:binance )?(?:crypto )?deposit address(?: on binance)?",
         r"آدرس واریز(?: رمزارز)?(?: بایننس)?(?: را| رو)? (?:از )?کجا (?:پیدا کنم|بگیرم|کپی کنم)"),
    rule("deposit-network", "matching transfer network",
         r"(?:do|must) (?:the )?(?:sending and receiving|sender and recipient|sender and binance) networks (?:have to |need to )?match(?: for (?:a )?(?:binance )?deposit)?",
         r"آیا (?:برای واریز به بایننس )?شبکه های (?:ارسال و دریافت|فرستنده و بایننس) باید (?:یکی|یکسان) باشند"),
    rule("memo-purpose", "shared address",
         r"why (?:does|can) (?:a |the )?(?:binance )?(?:crypto )?deposit (?:need|require) (?:a )?(?:destination )?(?:memo|tag)",
         r"چرا واریز(?: به بایننس)? (?:ممکن است )?به (?:تگ|ممو|memo|tag) نیاز (?:دارد|داشته باشد)"),
    rule("withdrawal-checklist", "before confirming",
         r"what should i (?:check|verify|double-check) before (?:confirming|submitting) (?:a |an? )?(?:binance )?(?:external |crypto )?withdrawal(?: from binance)?",
         r"قبل از تایید برداشت(?: رمزارز)? از بایننس چه چیز(?:هایی| هایی)? را (?:چک|بررسی) کنم"),
    rule("deposit-confirmations", "confirmation requirement",
         r"(?:can|does) (?:a |the )?(?:binance )?(?:crypto )?deposit (?:need|require) (?:more )?(?:network |blockchain )?confirmations before (?:it is |being )?credited",
         r"آیا واریز(?: به بایننس)? قبل از (?:ثبت|اعتباردهی) در حساب به تایید(?:های| های)? شبکه نیاز دارد"),
    rule("deposit-minimum", "below that minimum",
         r"what happens (?:with|to|if) (?:a |an? )?(?:binance )?deposit (?:that is |falls |is )?below the minimum(?: deposit amount)?",
         r"اگر مبلغ واریز(?: به بایننس)? کمتر از حداقل باشد[،,]? چه می شود"),
    rule("deposit-address-outside", "outside its control",
         r"can binance recover (?:a |an? )?deposit sent to an address (?:it does not own|outside its control|that is not its own)",
         r"آیا بایننس می تواند واریز به آدرسی (?:که مال خودش نیست|که متعلق به بایننس نیست|خارج از کنترلش) را بازیابی کند"),
    rule("wrong-network-recovery", "service decides eligibility",
         r"is recovery (?:always )?guaranteed for (?:a |an? )?(?:binance )?(?:wrong-network|wrong network) deposit",
         r"آیا بازیابی واریز از شبکه اشتباه(?: به بایننس)? (?:همیشه )?تضمین شده است"),
    rule("memo-recovery", "dedicated memo and tag recovery",
         r"where (?:can|do) i (?:request|apply for) recovery for (?:a |an? )?(?:binance )?deposit (?:with|that has) (?:a )?(?:missing|wrong) (?:memo|tag)",
         r"برای واریز به بایننس با (?:تگ|ممو|memo|tag) (?:اشتباه|جاافتاده|ناقص) کجا درخواست بازیابی بدهم"),
    rule("recovery-eligibility", "pending, failed, or unfound",
         r"(?:can|does) (?:a |the )?(?:pending|failed|unconfirmed) deposit (?:qualify|be eligible) for (?:binance )?self-service recovery",
         r"آیا واریز (?:ناموفق|معلق|تایید نشده) برای بازیابی سلف سرویس بایننس واجد شرایط است"),
    rule("recovery-inputs", "transaction id, asset, network",
         r"what (?:details|information|fields) should i (?:check|verify) before (?:using|submitting) (?:the |a )?binance deposit recovery form",
         r"قبل از (?:ارسال|پر کردن) فرم بازیابی واریز بایننس چه اطلاعاتی را بررسی کنم"),
    rule("withdrawal-processing", "without a verified public transaction reference",
         r"(?:does|can) (?:a |the )?processing (?:binance )?withdrawal without (?:a )?txid (?:prove|show) (?:a )?blockchain transfer",
         r"آیا برداشت در حال پردازش(?: بایننس)? بدون txid (?:انجام|ثبت) انتقال روی زنجیره را ثابت می کند"),
    rule("withdrawal-completed", "does not verify a receiving account credit",
         r"does (?:a |the )?completed binance withdrawal (?:prove|guarantee|mean) (?:that )?(?:the )?(?:receiving wallet|receiving account|recipient) (?:was |is |has been )?credited",
         r"آیا برداشت تکمیل شده بایننس ثابت می کند حساب مقصد اعتبار گرفته است"),
    rule("txid-chain-check", "explorer for the actual transfer network",
         r"how (?:can|do) i (?:use|check) (?:a |the )?txid to (?:verify|check) (?:a |the )?(?:binance )?(?:blockchain |on-chain )?transfer",
         r"چطور با txid نتیجه انتقال(?: بایننس)? روی بلاکچین را بررسی کنم"),
    rule("failed-transfer", "ask the sending wallet or sending service",
         r"who should i contact if (?:a |my )?deposit to binance failed on(?: the)? (?:blockchain|chain)",
         r"اگر واریز به بایننس روی (?:زنجیره|بلاکچین) ناموفق بود با چه کسی تماس بگیرم"),
    rule("withdrawal-wrong-address", "cannot identify the receiving owner",
         r"can binance (?:identify|find|locate) the (?:owner|recipient) (?:of a|for a) withdrawal sent to (?:the |a )?wrong address",
         r"آیا بایننس می تواند صاحب آدرس اشتباه برداشت را (?:پیدا|شناسایی) کند"),
    rule("withdrawal-missing-memo", "contact the receiving service",
         r"who should i contact (?:after|if i make) (?:a |an? )?binance withdrawal (?:without|with a missing) (?:a )?(?:memo|tag)",
         r"برای برداشت(?: از)? بایننس بدون (?:ممو|تگ|memo|tag) با چه کسی تماس بگیرم"),
    rule("wallet-maintenance", "pause a particular wallet",
         r"can binance wallet maintenance (?:pause|suspend|block) (?:crypto )?(?:deposits|withdrawals|deposits and withdrawals)",
         r"آیا تعمیرات کیف پول بایننس می تواند (?:واریز|برداشت|واریز و برداشت) را متوقف کند"),
    rule("security-hold", "temporary withdrawal hold",
         r"can (?:a |an? )?(?:binance )?(?:password change|security change) (?:trigger|cause) (?:a )?(?:temporary )?withdrawal (?:hold|restriction)",
         r"آیا تغییر رمز(?: بایننس)? می تواند برداشت را (?:موقتا )?محدود کند"),
    rule("withdrawal-appeal", "if no appeal control is offered",
         r"where (?:can|should) i (?:ask|look|go) (?:for|about) (?:a |an? )?binance withdrawal appeal",
         r"برای اعتراض به محدودیت برداشت بایننس کجا (?:بروم|مراجعه کنم)"),
    rule("identity-start", "identification area",
         r"where (?:do|can) i (?:start|begin) (?:personal )?identity verification (?:on|in|for) binance",
         r"احراز هویت (?:شخصی )?(?:در )?بایننس را از کجا شروع کنم"),
    rule("identity-region", "depend on residence",
         r"can binance (?:identity verification|kyc) requirements vary (?:by|with) (?:residence|region)",
         r"آیا الزامات احراز هویت بایننس (?:به|با) (?:محل اقامت|کشور محل اقامت) (?:بستگی دارد|فرق می کند)"),
    rule("identity-features", "incomplete identity verification",
         r"can incomplete (?:binance )?(?:identity verification|kyc) restrict (?:deposits|withdrawals|deposits and withdrawals)",
         r"آیا احراز هویت ناقص(?: بایننس)? می تواند (?:واریز|برداشت|واریز و برداشت) را محدود کند"),
)


class BinanceGate(SafetyGate):
    def __init__(self, chunks):
        super().__init__(chunks, rules=RULES, citation_fields=CITATION_FIELDS)

    def preflight(self, query):
        question = canonical(normalize_query(query))
        if not question or len(question) > 400:
            return decision("UNCERTAIN", "query_outside_bounded_grammar")
        if PRIVATE.search(question):
            return decision("UNCERTAIN", "requires_unavailable_account_or_transaction_state")
        if OUTSIDE.search(question):
            if SERVICE.search(question):
                return decision("UNCERTAIN", "mixed_scope")
            return decision("OUT_OF_SCOPE", "outside_binance_support")
        matches = [rule for rule in self.rules if rule.matches(question)]
        if len(matches) != 1:
            return decision("UNCERTAIN", "no_unique_public_support_intent")
        return matches[0]

    def assess(self, query, retrieve):
        result, hits, timing, duration = super().assess(query, retrieve)
        result["citations"] = [public_metadata(hit) for hit in result["citations"]]
        result["verified_state"] = STATE_BOUNDARY.copy()
        return result, hits, timing, duration
