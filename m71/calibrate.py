"""Compare cosine-only cutoffs with semantic support on a small calibration set."""

import json
from pathlib import Path
from sys import argv
from time import perf_counter

from .agent import Gemma
from .corpus import ExpandedDocuments, ROOT
from .relevance import TOP_K, relevant

CASES = [
    ("en", "What is the ordinary Binance Spot commission when I pay it in BNB?", ["spot-standard-rate"]),
    ("fa", "در قرارداد دائمی بایننس وقتی فاندینگ مثبت باشد پول رو چه کسی می‌دهد؟",
     ["futures-funding-direction"]),
    ("en", "Does a Binance Spot stop-limit fill immediately once the stop triggers?", ["spot-stop-limit"]),
    ("fa", "کد ضد فیشینگ بایننس در پیام‌های واقعی برای چیست؟", ["security-anti-phishing"]),
    ("en", "What does Binance require the sending wallet and deposit network to match?", ["deposit-network"]),
    ("fa", "در چه وضعیتی واریز گم‌شده من برای درخواست بازیابی در بایننس واجد شرایط است؟",
     ["recovery-eligibility", "crypto-recovery-details"]),
    ("en", "What is the Binance Options maker fee for my institutional account today?", []),
    ("fa", "بیننس پس از لیکویید شدن این قرارداد دقیقا چند درصد صندوق بیمه می‌گیرد؟", []),
    ("en", "Does the Binance merchant chargeback appeal allow debit card refunds to a different card?", []),
    ("fa", "برداشت حساب دوست من در صرافی بایننس دقیقا در چه ساعت و دقیقه تایید می‌شود؟", []),
]
THRESHOLDS = (.35, .45, .50, .55, .60, .65, .70)


def tally(records, accept):
    tp = fp = fn = leaked = 0
    for row in records:
        selected = set(accept(row))
        expected = set(row["expected"])
        tp += len(selected & expected)
        fp += len(selected - expected)
        fn += len(expected - selected)
        leaked += bool(selected) and not expected
    return {"true_positives": tp, "false_positives": fp, "false_negatives": fn,
            "missing_evidence_questions_returning_hits": leaked,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None}


def run():
    model, docs = Gemma(), ExpandedDocuments(ROOT)
    records = []
    for language, question, gold in CASES:
        deadline = perf_counter() + 30
        results = docs.search(question, deadline, scope="binance", k=TOP_K, include_scores=True, prefix="m71")
        start = perf_counter()
        semantic = relevant(model, {"question": question, "earlier_user_turns": []}, results, deadline)
        records.append({"language": language, "question": question, "expected": [f"binance/{key}" for key in gold],
                        "candidates": [{"section": row["section_id"], "cosine": round(row["cosine_similarity"], 5)}
                                       for row in results], "semantic": [row["section_id"] for row in semantic],
                        "semantic_ms": round((perf_counter() - start) * 1000)})
    scores = {str(cut): tally(records, lambda row: [item["section"] for item in row["candidates"]
                                                     if item["cosine"] >= cut]) for cut in THRESHOLDS}
    return {"cosine_only": scores, "semantic": tally(records, lambda row: row["semantic"]), "records": records}


if __name__ == "__main__":
    path = Path(argv[1])
    with path.open("x", encoding="utf-8") as handle:
        json.dump(run(), handle, ensure_ascii=False, indent=2)
        handle.write("\n")
