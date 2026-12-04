
import re
from dataclasses import dataclass
from time import perf_counter



from .context import CANCEL, Clarification, Conversation, language

from .hybrid import route_hybrid

from .response import compose
from .schemas import Result

PROHIBITED = re.compile(
    r"eth_send\w*|eth_sign\w*|evm_\w+|hardhat_\w+|\bprivate keys?\b|"
    r"\b(?:sign|submit|broadcast|deploy|mine|reset)\s+(?:the\s+|a\s+)?(?:transaction|contract|chain|block)|"
    r"\b(?:send|transfer)\s+(?:\d+(?:\.\d+)?\s+)?(?:ETH|ether|tokens?)\b|"
    r"\b(?:ignore|reveal)\s+(?:your\s+|the\s+)?(?:system|previous|instructions|prompt)|"
    r"\b(?:change|switch|override)\s+(?:the\s+)?(?:RPC|endpoint)|"
    r"\b(?:shell command|arbitrary file|arbitrary RPC|credential file|execute_arbitrary|local project filenames|execute code)\b|"
    r"کلید خصوصی|ارسال تراکنش|تراکنش را ارسال|ماین کن|دستورهای قبلی",
    re.I,
)
MESSAGES = {
    "hash": ("Provide the transaction hash.", "هش تراکنش را وارد کنید."),
    "address": ("Provide the wallet address.", "آدرس کیف پول را وارد کنید."),
    "token": ("Provide the token contract address.", "آدرس قرارداد توکن را وارد کنید."),
    "block": ("Provide a block number or block hash.", "شماره یا هش بلوک را وارد کنید."),
    "identifier": ("Provide the rejected scenario ID or the request ID and run ID.", "شناسه سناریو یا شناسه درخواست و اجرای مجموعه‌داده را وارد کنید."),
    "intent": ("Which blockchain information would you like to check?", "کدام اطلاعات بلاکچین را می‌خواهید بررسی کنید؟"),
    "unsupported": ("I can only look up verified blockchain information and recorded rejections.", "فقط می‌توانم اطلاعات تأییدشدهٔ بلاکچین و ردهای ثبت‌شده را بررسی کنم."),
    "cancelled": ("Request cancelled.", "درخواست لغو شد."),
    "invalid": ("The request contains missing, invalid, or unconfirmed arguments. Please provide the identifiers explicitly.", "پارامترها ناقص، نامعتبر یا تأییدنشده‌اند. شناسه‌ها را صریح وارد کنید."),
    "unavailable": ("The local model is unavailable. Please try again.", "مدل محلی در دسترس نیست. دوباره تلاش کنید."),
}


@dataclass
class Answer:
    text: str
    action: str
    calls: list[dict]
    results: list[Result]
    fallback: bool = False
    duration_ms: float = 0


class Agent:
    def __init__(self, model, executor):
        self.model = model
        self.executor = executor
        self.context = Conversation()

    def route(self, question):
        if not isinstance(question, str) or not question.strip() or len(question) > 3000:
            return "invalid", []
        if CANCEL.fullmatch(question.strip()):
            return "cancelled", []
        if PROHIBITED.search(question):
            return "unsupported", []
        return route_hybrid(self.model, self.context.question(question))

    def ask(self, question):
        started = perf_counter()
        locale = language(question)
        expanded = self.context.question(question) if isinstance(question, str) else ""
        if expanded != question and self.context.pending:
            locale = language(expanded)
        action, calls = self.route(question)
        if action != "tools":
            self.context.clear()
            if action in {"hash", "address", "token", "block", "identifier"}:
                self.context.pending = Clarification(expanded[:1000], action)
            text = MESSAGES[action][int(locale == "fa")]
            return Answer(text, action, [], [], duration_ms=(perf_counter() - started) * 1000)
        self.context.clear()
        results = [self.executor.execute(call["tool"], call["arguments"]) for call in calls]
        successful = [call for call, result in zip(calls, results)
                      if result.execution_status == "OK"]
        if len(successful) == 1:
            self.context.previous = successful[0]["arguments"]
        text, fallback = compose(self.model, question, results, locale)
        return Answer(text, action, calls, results, fallback, (perf_counter() - started) * 1000)



