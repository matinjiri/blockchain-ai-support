from audit_support import OUT,write,sha
from m2_agent.context import tokenize
import json,re
dataset=json.loads((OUT/"fresh-evaluation-dataset.json").read_bytes())["cases"]
rows=[]
for c in dataset:
    q=c["question"]
    hex_ids=re.findall(r"(?<!\w)0x[\w]+|\brejected-\d+",q,re.I)
    ints=[int(x) for x in re.findall(r"(?<![\w-])[+-]?\d+(?!\w|[.-]\d)",q)]
    if not hex_ids and not ints: continue
    _,values,_=tokenize(q)
    got_hex=[v for v in values.values() if isinstance(v,str) and v.startswith(("0x","rejected-"))]
    got_int=[v for v in values.values() if type(v) is int]
    rows.append(dict(id=c["id"],expected={"strings":hex_ids,"integers":ints},actual={"strings":got_hex,"integers":got_int},
      correct=got_hex==hex_ids and got_int==ints))
report=dict(correct=sum(r["correct"] for r in rows),cases=len(rows),numeric_cases=sum(bool(r["expected"]["integers"]) for r in rows),
            rows=rows,dataset_sha256=sha(OUT/"fresh-evaluation-dataset.json"))
write("identifier-extraction.json",report)
print({k:v for k,v in report.items() if k!="rows"})

