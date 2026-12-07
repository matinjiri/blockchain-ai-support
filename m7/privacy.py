"""Bounded redaction for opt-in diagnostics. Retrieval always uses its scoped corpus."""
import re

SENSITIVE = re.compile(
    r"(?i)\b(?:password|passphrase|private[_ -]?key|seed(?: phrase)?|api[_ -]?key|session[_ -]?key|"
    r"authorization|access[_ -]?token|cookie|secret|رمز عبور|کلید خصوصی|عبارت بازیابی)\s*(?:is|=|:|：)\s*[^\r\n]+"
)
TOKEN = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9_]{16,}|"
                   r"eyJ[A-Za-z0-9._=-]{24,})\b")
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
HEX = re.compile(r"(?<!\w)(?:0x)?[0-9a-fA-F]{40,}(?!\w)")
ACCOUNT_NUMBER = re.compile(r"(?<!\w)\+?\d(?:[ \-().]{0,3}\d){9,18}(?![\w\d])")
URL = re.compile(r"https?://[^\s<>]+", re.I)
SENSITIVE_KEYS = {"password", "private_key", "seed_phrase", "secret", "authorization", "cookie", "api_key", "token"}


def redact(text):
    text = SENSITIVE.sub("[redacted credential]", text)
    text = TOKEN.sub("[redacted token]", text)
    text = EMAIL.sub("[redacted email]", text)
    text = HEX.sub(lambda match: f"{match[0][:6]}…{match[0][-4:]}", text)
    return ACCOUNT_NUMBER.sub("[redacted number]", text)


def retained(value, depth=0):
    if depth > 8:
        return "[nested data omitted]"
    if isinstance(value, dict):
        return {str(key): "[redacted]" if str(key).casefold() in SENSITIVE_KEYS else retained(item, depth+1)
                for key, item in list(value.items())[:20]}
    if isinstance(value, (tuple, list)):
        return [retained(item, depth+1) for item in value[:14]]
    if isinstance(value, str):
        return redact(value)[:3600]
    return value


def safe_query(text):
    return not (redact(text) != text or URL.search(text))
