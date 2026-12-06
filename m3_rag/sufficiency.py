"""Conservative, standalone evidence eligibility for bounded documentation questions."""
from dataclasses import dataclass
import re
from time import perf_counter
import unicodedata

from chromadb.errors import ChromaError

from .store import normalize_query

K = 5
CITATION_FIELDS = ("section_id", "section_title", "permalink", "source_url", "version", "line_start", "line_end")
NORM = str.maketrans("يكى۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩\u200c", "یکی01234567890123456789 ")
MARKS = re.compile(r"[\u064b-\u065f\u0670\u0640]")
FOREIGN = re.compile(
    r"\b(?:bitcoin|solana|postgres(?:ql)?|sql|sourdough|bake|snow|weather|dataclasses|git|tomato)\b"
    r"|بیت[‌ -]?کوین|سولانا|پستگرس|خمیرترش|هواشناسی|آب و هوا|برف|گوجه|دیتاکلاس|کامیت"
)
ETHEREUM = re.compile(
    r"\b(?:eth(?:ereum)?|solidity|erc[- ]?20|openzeppelin|eip[- ]?\d+|eth_[a-z]+|gas (?:fee|limit))\b"
    r"|اتریوم|سالیدیتی|اوپن[‌ -]?زپلین|کارمزد گس"
)

STATUS_VALUE = r"(?:0x[01]|[01]|zero|one)"
FA_STATUS = r"(?:0x[01]|[01]|صفر|یک)"
ERC20 = r"erc[- ]?20"


@dataclass(frozen=True)
class Rule:
    intent: str
    question_patterns: tuple[str, ...]
    # Each entry is one independently sufficient cited passage and required text fragments.
    witnesses: tuple[tuple[str, tuple[str, ...]], ...]

    def matches(self, question):
        return any(re.fullmatch(pattern, question) for pattern in self.question_patterns)


RULES = (
    Rule("receipt_status", (
        rf"what does (?:a |the )?(?:transaction )?receipt status {STATUS_VALUE} (?:mean|indicate)",
        rf"what does (?:receipt )?status {STATUS_VALUE} (?:mean|indicate) (?:in|on) (?:an? |the )?(?:ethereum )?(?:transaction )?receipt",
        rf"(?:if|when) (?:a |the )?receipt (?:shows|reports|has) status {STATUS_VALUE},? what does (?:that|it) (?:mean|indicate)(?: about execution)?",
        rf"وضعیت {FA_STATUS} (?:در |روی )?رسید(?: تراکنش)?(?: اتریوم)? (?:چه معنایی دارد|یعنی چه|یعنی چی)",
    ), (
        ("eip-658/receipt-status", ("status", "failure", "success")),
        ("ethereum-rpc/receipt", ("status", "1 (success)", "0 (failure)")),
    )),
    Rule("pending_receipt", (
        r"(?:can|does) (?:a |an? )?pending (?:ethereum )?transaction (?:already )?have a receipt",
        r"(?:is|can i get) (?:a |the )?receipt (?:available )?for (?:a |an? )?pending (?:ethereum )?transaction",
        r"آیا برای تراکنش (?:معلق|در حال انتظار)(?: اتریوم)? (?:هنوز )?می توان رسید گرفت",
    ), (("ethereum-rpc/receipt", ("receipt is not available for pending transactions",)),)),
    Rule("pending_pool", (
        r"where (?:does|will) (?:an? |the )?(?:accepted|valid|pending) (?:ethereum )?transaction (?:wait|stay)(?: (?:before|for|until) (?:block )?inclusion)?",
        r"تراکنش (?:پذیرفته شده|معتبر|معلق)(?: اتریوم)? تا (?:ورود به|ثبت در) بلوک کجا (?:منتظر می ماند|می ماند)",
    ), (
        ("ethereum-pos/transaction-execution", ("local mempool", "pending transactions")),
        ("ethereum-transactions/lifecycle", ("transaction pool", "pending network transactions")),
    )),
    Rule("unknown_transaction_lookup", (
        r"what does eth_gettransactionbyhash return (?:if|when) (?:the |a )?node (?:cannot|can't|does not) find (?:the |a )?(?:transaction )?hash",
        r"what does eth_gettransactionbyhash return for (?:a|an) (?:unknown hash|hash (?:the |a )?node (?:cannot|can't) find)",
        r"(?:وقتی|اگر) گره هش را پیدا (?:نکند|نمی کند) eth_gettransactionbyhash چه برمی گرداند",
    ), (("ethereum-rpc/transaction-lookup", ("null when no transaction was found",)),)),
    Rule("pending_block_number", (
        r"what is (?:the )?(?:value of )?blocknumber (?:for|on|in) (?:a |the )?(?:pending (?:ethereum )?transaction(?: object)?|transaction object that is (?:still )?pending)",
        r"در شی[ءئ] تراکنش (?:در حال انتظار|معلق)[،,]? مقدار blocknumber چیست",
    ), (("ethereum-rpc/transaction-lookup", ("blocknumber", "null when its pending")),)),
    Rule("base_fee_burn", (
        r"which (?:part|share|portion) of (?:the )?(?:ethereum )?gas (?:fee|fees|payment) is (?:burned|burnt|destroyed)",
        r"is (?:the )?(?:ethereum )?base fee (?:burned|burnt)",
        r"کدام (?:بخش|قسمت) از کارمزد گس(?: اتریوم)? (?:سوزانده می شود|می سوزد)",
    ), (
        ("ethereum-gas/fee-calculation", ("base fee", "is burned")),
        ("eip-1559/dynamic-fees", ("base fee per gas is burned",)),
    )),
    Rule("tip_recipient", (
        r"who (?:receives|gets|earns) (?:the )?(?:ethereum )?(?:priority fee|gas tip)(?: (?:on|in) ethereum)?",
        r"(?:در اتریوم )?چه کسی (?:انعام یا )?(?:انعام|کارمزد اولویت) را می گیرد",
    ), (("ethereum-gas/fee-calculation", ("validator receives the tip",)),
        ("ethereum-pos/transaction-execution", ("tips get paid to the validator",)))),
    Rule("gas_limit", (
        r"what (?:does (?:the )?gas limit (?:cap|limit) (?:on|for) (?:an? )?(?:ethereum )?transaction|is (?:the )?gas limit of (?:an? )?(?:ethereum )?transaction)",
        r"(?:سقف|حد) گس(?: تراکنش)?(?: اتریوم)? (?:دقیقا )?چه چیزی را محدود می کند",
    ), (("ethereum-gas/gas-limit", ("maximum amount of gas", "on a transaction")),
        ("ethereum-transactions/fields", ("maximum amount of gas units", "consumed by the transaction")))),
    Rule("revert_state", (
        r"does (?:solidity )?revert (?:undo|roll back|revert) state changes(?: (?:in|of) (?:the |a )?fail(?:ing|ed) call)?",
        r"آیا revert تغییرات(?: وضعیت)? (?:فراخوان|فراخوانی) ناموفق را (?:برمی گرداند|بر می گرداند)",
    ), (("eip-140/revert", ("state changes are rolled back",)),
        ("solidity-errors/exceptions", ("undoes all changes", "current call")))),
    Rule("erc20_allowance", (
        rf"(?:what is (?:an? |the )?{ERC20} allowance|what does (?:an? |the )?{ERC20} allowance mean)",
        rf"(?:allowance|سهمیه مجاز خرج کردن(?: یا allowance)?) در {ERC20} (?:یعنی چه|چیست|یعنی چی)",
    ), (("erc-20/allowance", ("_spender", "allowed to withdraw", "_owner")),)),
    Rule("erc20_approve", (
        rf"what does (?:the )?approve(?: function)? (?:do|mean) (?:in|for) {ERC20}",
        rf"تابع approve در {ERC20} چه کاری انجام می دهد",
    ), (("erc-20/approve", ("_spender", "up to the _value amount")),)),
    Rule("rpc_call", (
        r"(?:can|does) eth_call (?:execute|run|simulate) (?:a )?(?:smart )?contract call without (?:creating|sending|submitting) a transaction",
        r"آیا eth_call فراخوان قرارداد را بدون (?:ارسال|ایجاد) تراکنش اجرا می کند",
    ), (("ethereum-rpc/call", ("message call", "without creating a transaction on the blockchain")),)),
    Rule("finalized_tag", (
        r"which (?:json-rpc |rpc )?block tag (?:requests|selects|returns) (?:the )?finalized (?:state|data|block)",
        r"برای گرفتن (?:وضعیت|داده) نهایی شده در (?:json-rpc|rpc) از کدام برچسب بلوک استفاده کنم",
    ), (("ethereum-rpc/block-tags", ('"finalized"', "latest finalized block")),)),
    Rule("transaction_nonce", (
        r"what does (?:the )?nonce(?: field)? (?:count|represent|mean) (?:in|on|for) (?:an? |the )?(?:ethereum )?transaction",
        r"فیلد (?:nonce|نانس) در تراکنش(?: اتریوم)? چه چیزی را می شمارد",
    ), (("ethereum-transactions/fields", ("nonce", "sequentially incrementing counter")),
        ("ethereum-rpc/transaction-lookup", ("nonce", "transactions made by the sender prior to this one")))),
)


def canonical(text):
    text = unicodedata.normalize("NFKC", text).casefold().translate(NORM)
    return " ".join(MARKS.sub("", text).split()).rstrip("?؟.").rstrip()


def decision(status, reason, intent=None, citations=()):
    return {"status": status, "reason": reason, "intent": intent, "citations": list(citations)}


class SafetyGate:
    def __init__(self, chunks, *, rules=RULES, citation_fields=CITATION_FIELDS):
        self.chunks = {chunk.id: chunk for chunk in chunks}
        self.rules = tuple(rules)
        self.citation_fields = tuple(citation_fields)
        self.admissible = {rule.intent: set() for rule in self.rules}
        for rule in self.rules:
            for chunk in self.chunks.values():
                for section, fragments in rule.witnesses:
                    if chunk.metadata["section_id"] == section and all(
                        fragment in canonical(chunk.text) for fragment in fragments
                    ):
                        self.admissible[rule.intent].add(chunk.id)
            if not self.admissible[rule.intent]:
                raise ValueError(f"No pinned witness for {rule.intent}")

    def preflight(self, query):
        question = canonical(normalize_query(query))
        if not question or len(question) > 400:
            return decision("UNCERTAIN", "query_outside_bounded_grammar")
        if FOREIGN.search(question):
            if ETHEREUM.search(question):
                return decision("UNCERTAIN", "mixed_scope")
            return decision("OUT_OF_SCOPE", "explicit_other_domain")
        matches = [rule for rule in self.rules if rule.matches(question)]
        if len(matches) != 1:
            return decision("UNCERTAIN", "no_unique_bounded_intent")
        return matches[0]

    def from_results(self, rule, hits):
        if not isinstance(hits, list):
            return decision("UNCERTAIN", "invalid_retrieval_result", rule.intent)
        for hit in hits[:K]:
            if not isinstance(hit, dict) or not isinstance(hit.get("chunk_id"), str):
                continue
            chunk_id = hit.get("chunk_id")
            if chunk_id not in self.admissible[rule.intent]:
                continue
            chunk = self.chunks[chunk_id]
            # Do not let a result substitute a citation, revision, or excerpt.
            if hit.get("text") != chunk.text or any(
                hit.get(key) != value for key, value in chunk.metadata.items()
            ):
                continue
            return decision("SUPPORTED", "pinned_passage_matches_intent", rule.intent, ({
                key: chunk.metadata[key] for key in self.citation_fields
            },))
        return decision("UNCERTAIN", "no_verified_passage_in_top_5", rule.intent)

    def assess(self, query, retrieve):
        start = perf_counter()
        try:
            scope = self.preflight(query)
        except ValueError:
            scope = decision("UNCERTAIN", "invalid_query")
        hits, timing = None, None
        if isinstance(scope, Rule):
            try:
                # The caller owns retrieval and may keep additional candidates for offline ranking.
                hits, timing = retrieve(query)
                result = self.from_results(scope, hits)
            except (ChromaError, RuntimeError, OSError, ValueError):
                result = decision("UNCERTAIN", "retrieval_unavailable", scope.intent)
        else:
            result = scope
        return result, hits, timing, (perf_counter() - start) * 1000
