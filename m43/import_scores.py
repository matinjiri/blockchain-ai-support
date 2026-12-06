"""Validate completed Excel rows and import only explicitly submitted human scores."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from m4.langfuse import Langfuse
from m4.evaluate import pages
from m4.telemetry import ENVIRONMENT

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REVIEW_COLUMNS = {
    "E": "m43_human_factual_correctness",
    "F": "m43_human_answer_completeness",
    "G": "m43_human_language_clarity",
    "H": "m43_human_honesty_grounding",
}
FLAG_NAME = "m43_human_critical_error"


def element(xml, name):
    return xml.find(f"{{{NS}}}{name}")


def worksheet_cells(filename):
    with ZipFile(filename) as archive:
        def part(name):
            item = archive.getinfo(name)
            if item.file_size > 5_000_000:
                raise ValueError(f"Oversized workbook part: {name}")
            return ET.fromstring(archive.read(item))

        workbook = part("xl/workbook.xml")
        sheet = next((node for node in element(workbook, "sheets") if node.get("name") == "Human Scores"), None)
        if sheet is None:
            raise ValueError("The Human Scores tab is missing")
        rel_id = sheet.get(f"{{{REL}}}id")
        target = next(r.get("Target") for r in part("xl/_rels/workbook.xml.rels")
                      if r.get("Id") == rel_id and r.get("TargetMode") != "External")
        target = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        if not re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", str(PurePosixPath(target))):
            raise ValueError("Unexpected Human Scores worksheet path")
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = ["".join(t.text or "" for t in entry.iter(f"{{{NS}}}t"))
                       for entry in part("xl/sharedStrings.xml")]
        for row in element(part(target), "sheetData"):
            index = int(row.get("r"))
            if index < 6:
                continue
            values = {}
            for cell in row:
                column = re.sub(r"[0-9]+$", "", cell.get("r"))
                if column not in {"B", "I", "J", *REVIEW_COLUMNS}:
                    continue
                if element(cell, "f") is not None:
                    raise ValueError(f"Only literal review values are supported in {cell.get('r')}")
                kind = cell.get("t", "n")
                stored = element(cell, "v")
                value = None if stored is None else stored.text
                if kind == "s" and value is not None:
                    value = strings[int(value)]
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter(f"{{{NS}}}t"))
                values[column] = (kind, value)
            yield values


def completed_rows(filename, expected_ids):
    completed = []
    seen = set()
    for row in worksheet_cells(filename):
        case = row.get("B", ("s", None))[1]
        if not case and not any(value is not None for _, value in row.values()):
            continue
        if case in seen or case not in expected_ids:
            raise ValueError("Unknown or duplicate case ID on the Human Scores tab")
        seen.add(case)
        entries = [row.get(col, ("n", None)) for col in REVIEW_COLUMNS]
        flag = row.get("I", ("s", None))[1]
        raw_comment = row.get("J", ("s", None))[1]
        if not any(value not in (None, "") for _, value in entries) and not flag and not raw_comment:
            continue
        if flag not in {"Yes", "No"}:
            raise ValueError(f"{case}: select Yes or No for the critical error flag")
        if flag == "Yes" and not (raw_comment or "").strip():
            raise ValueError(f"{case}: explain the critical error in Reviewer comments")
        if any(kind != "n" or value is None or re.fullmatch(r"[0-5](?:\.0+)?", value) is None
               for kind, value in entries):
            raise ValueError(f"{case}: enter all four scores as whole numbers from 0 to 5")
        scores = {name: int(float(value)) for name, (_, value) in zip(REVIEW_COLUMNS.values(), entries, strict=True)}
        completed.append((case, {**scores, FLAG_NAME: int(flag == "Yes")}))
    if seen != expected_ids:
        raise ValueError("The Human Scores tab omits cases from the frozen review run")
    return completed


def score_configs(client):
    result = {}
    listed = {}
    for page in range(1, 101):
        reply = client.call("/api/public/score-configs", params={"page": page, "limit": 100})
        for item in reply["data"]:
            if not item["isArchived"]:
                listed[item["name"]] = item
        if page >= reply["meta"]["totalPages"]:
            break
    for name in (*REVIEW_COLUMNS.values(), FLAG_NAME):
        expected = {"name": name, "dataType": "BOOLEAN" if name == FLAG_NAME else "NUMERIC"}
        if name != FLAG_NAME:
            expected.update(minValue=0, maxValue=5)
        saved = listed.get(name) or client.call("/api/public/score-configs", {
            **expected, "description": "Manual M4.3 human review of unchanged experimental agent answers.",
        })
        if any(saved.get(key) != value for key, value in expected.items()):
            raise RuntimeError(f"Incompatible existing human score configuration: {name}")
        result[name] = saved["id"]
    return result


def submit(client, completed, answers, reviewer, timestamp):
    configs = score_configs(client)
    review_id = hashlib.sha256(reviewer.encode()).hexdigest()[:16]
    body = []
    for case, values in completed:
        trace = answers[case]
        for name, value in values.items():
            body.append({"id": str(uuid5(NAMESPACE_URL, f"M43:{trace}:{review_id}:{name}")),
                         "traceId": trace, "name": name, "value": value,
                         "configId": configs[name], "source": "ANNOTATION", "timestamp": timestamp,
                         "environment": ENVIRONMENT, "metadata": {"m43_case_id": case, "review_id": review_id}})
    for start in range(0, len(body), 50):
        reply = client.call("/api/public/scores", body[start:start + 50])
        if reply.get("rejected", 0) or reply.get("errors"):
            raise RuntimeError("Langfuse rejected one or more human scores")
    return len(body)


def verify_trace_mapping(client, completed, answers, started):
    seen = {answers[case]: case for case, _ in completed}
    for row in pages(client, "/api/public/v2/observations", fromStartTime=started,
                     environment=ENVIRONMENT, fields="core,metadata"):
        trace = row["traceId"]
        if not row["parentObservationId"] and trace in seen:
            if (row.get("metadata") or {}).get("m43_case_id") != seen[trace]:
                raise ValueError(f"Trace does not belong to case {seen[trace]}")
            del seen[trace]
    if seen:
        raise ValueError(f"Local Langfuse is missing {len(seen)} reviewed traces")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Write annotations to the local Langfuse project")
    parser.add_argument("--reviewer", help="Stable reviewer code for deduplication")
    parser.add_argument("--reviewed-at", help="Review timestamp in ISO 8601 with timezone")
    args = parser.parse_args()
    record = json.loads(args.answers.read_bytes())
    records = record["answers"]
    answers = {r["case_id"]: r["request_id"] for r in records}
    if len(answers) != 60 or len(set(answers.values())) != 60 or any(
        re.fullmatch(r"[0-9a-f]{32}", trace) is None for trace in answers.values()
    ):
        parser.error("Expected the 60-case recorded M4.3 trace mapping")
    completed = completed_rows(args.workbook, set(answers))
    count = 0
    if args.apply and completed:
        if not args.reviewer or not re.fullmatch(r"[A-Za-z0-9_-]{2,40}", args.reviewer) or not args.reviewed_at:
            parser.error("--apply requires a reviewer code and timezone-aware review timestamp")
        reviewed = datetime.fromisoformat(args.reviewed_at)
        if reviewed.utcoffset() is None:
            parser.error("Include a timezone offset in --reviewed-at")
        client = Langfuse()
        verify_trace_mapping(client, completed, answers, record["started_utc"])
        count = submit(client, completed, answers, args.reviewer, reviewed.isoformat())
    print(json.dumps({"completed_cases": len(completed), "annotations_submitted": count}))


if __name__ == "__main__":
    main()
