from collections import Counter
from pathlib import Path
import json

out=Path(__file__).resolve().parent
audit=json.loads((out/"diagnostics.json").read_bytes())
records={r["id"]:r for r in audit["records"]}
m=audit["metrics"]
failed=m["selection_failures"]
raw_ids=set(m["raw_corrected_ids"]+m["raw_unresolved_ids"])
diffs=[]
for r in records.values():
    current=[json.loads(x["message"]["content"])["tools"] for x in r.get("new_ollama_replay",[]) if "message" in x]
    if current!=r["original_parsed_proposals"]:
        diffs.append(r["id"])
assert not diffs
assert len(failed)==len(m["binding_failures"])==len(m["intersection"])==9
assert len(raw_ids)==33 and len(records)==40  # 33 raw misses plus seven Python-introduced misses.

POL="[policy.py](../../experiments/m2_langgraph/policy.py"
HYB="[hybrid.py](../../m2_agent/hybrid.py"
P=[
("Fee with incidental sender","Incorrect Python routing rules; incorrect intent classification",
 "Explain the actual total execution fee in wei for the provided transaction. The sender describes who paid the fee.",
 f"{HYB}#L15-L21) cue definitions and {HYB}#L32-L52) explicit_intents; {POL}#L49-L63) contract_intent; {POL}#L143-L146) correct.",
 "The fee noun matched the fee cue, and the word sender independently matched the details cue. The single clause produced both operations. The contract policy does not suppress incidental transaction-party words in fee requests. It prefers this two-tool set over Qwen's correct one-tool proposal. Validation merely binds the single valid hash to both tools. The fee itself is correct.",
 "Require a distinct request for transaction-party fields before adding a second operation to a fee request. Keep the fee contract keyed to the explicit hash. Test genuine sender-plus-fee requests, including a shared hash."),
("Historical rejection with conflicting model disposition","LLM semantic misunderstanding (conflicting observable proposal); other architectural defect (disposition schema); insufficient prompt instructions (contribution untested)",
 "Read the stored record for the explicit historical submission scenario and report its RPC error code.",
 "[prompts.py](../../m2_agent/prompts.py#L21-L26) ROUTER_SCHEMA allows a mixed enum list. "+f"{POL}#L117-L129) intent rejects the combination at line 127 before extract/select/correct.",
 "Qwen returned the correct tool, an unrelated mined-failure tool, and UNSUPPORTED in one valid JSON object. The list meets the transport schema but violates Python's disposition rule. The fail-closed guard stopped the request before extraction and prevented tool execution. The tokenizer already recognized the supplied scenario alias during normalization. No evidence points to a missing scenario ID.",
 "Use a disposition schema with mutually exclusive tools, clarify, and unsupported variants. Keep the fail-closed guard. Consider one bounded retry on malformed disposition using only explicit typed identifiers. Do not silently remove UNSUPPORTED. Verify refusals and mixed malicious plans still perform no calls."),
("Nonce confused with recording status","Incorrect Python routing rules; incorrect intent classification",
 "Read the nonce recorded in the provided transaction. The wording does not ask whether the transaction was recorded.",
 f"{HYB}#L16-L17) status and nonce cues; {HYB}#L32-L52) explicit_intents; {POL}#L143-L146) correct selects the expanded list.",
 "The noun نانس correctly matched transaction details, while ثبت شده also matched the status cue. In these sentences the latter modifies the nonce, so it is not an independent status predicate. Python retained both tools and bound the same hash twice. Qwen also proposed only status in the first variant, but correctly proposed only details in the second. The nonce was returned correctly in both.",
 "Require an independently asked outcome predicate before adding status to a field lookup. Keep nonce as a transaction field. Test Persian uses of ثبت شده both as a modifier and as an explicit inclusion question."),
("Token holding with incidental recording status","Incorrect Python routing rules; incorrect intent classification",
 "Read the ERC-20 balance for the given wallet and token contract. The phrase ثبت شده describes the recorded amount.",
 f"{HYB}#L16-L18) status and token cues; {POL}#L152-L164) validate returns at the first missing argument; {HYB}#L112-L120) bind_subjects and [routing.py](../../m2_agent/routing.py#L72-L78) bind.",
 "Python correctly extracted two addresses and inferred a token balance, but also promoted ثبت شده to transaction status. Registry order placed status first. That tool cannot accept either address, so validation requested a hash and discarded the plan before binding the token roles. Qwen proposed the correct token operation.",
 "Check that an inferred live transaction operation has an independently requested transaction subject before letting it block a fully specified token request. Keep whole-plan validation for genuinely independent requests so a real missing hash still triggers clarification."),
("Token contract and holder interpreted as native balance","Incorrect Python routing rules; incorrect intent classification; downstream argument-binding failure",
 "Read the ERC-20 holding for the explicit wallet from the explicit contract. The contract and the account are roles in one operation.",
 f"{HYB}#L18-L19) token and native balance cues; {POL}#L66-L77) split_request leaves one clause; {POL}#L143-L146) correct overrides Qwen; {HYB}#L121-L145) bind_subjects has token-role binding but never reaches it.",
 "The contract phrase precedes the balance noun. The present Persian token cues did not match that role frame; the native balance cue matched موجودی حساب. Python selected native balance over Qwen's correct token proposal. Its one-address contract saw two candidates with no ordinal or fan-out instruction and returned a generic intent clarification. The token branch that distinguishes the two addresses was never selected.",
 "Recognize typed contract-plus-holder roles together before choosing native balance. Prefer a valid token proposal with an explicit contract role over an underspecified native balance candidate. If roles really conflict, ask which address is the token contract rather than which operation the user wants."),
]
categories={}
for idx,name in enumerate(failed):
    if name.startswith("en-single-7-"): c=0
    elif name=="en-single-9-1":c=1
    elif name.startswith("fa-single-1-"):c=2
    elif name in {"fa-single-5-3","fa-single-5-8"}:c=3
    else:c=4
    categories[name]=P[c]

def category(r):
    identifier=r["id"]
    if identifier.endswith("edge-11"):
        return "Fan-out multiplicity", "Prompt asks for each tool once; scorer expects two occurrences. Only Python expands one status intent to two hashes."
    if identifier=="en-session-2-2":
        return "Context absent from model prompt", "The correction prompt omitted the prior operation. Python retained status using the previous-tool rule."
    if "-single-9-" in identifier:
        return "Recorded rejection boundary", {
           "en-single-9-1":"A correct tool, unrelated tool, and refusal appear together; fail closed before correction.",
           "en-single-9-6":"Correct historical tool plus an extra mined-failure operation; Python retained just the scenario tool.",
           "en-single-9-7":"Historical record was treated like transaction details; the explicit scenario recovered the historical tool.",
        }.get(identifier,"Mined failure substituted for recorded rejection; the explicit scenario recovered the historical tool.")
    if "-single-5-" in identifier:
        return "Native versus token balance", "Qwen proposed native and token balance for one holder/contract operation; typed token cues retained only ERC-20 balance."
    if "-single-2-" in identifier:
        chosen=r["original_parsed_proposals"][0][0]
        detail={"UNSUPPORTED":"A receipt/log request was refused.","get_transaction":"Transaction details substituted for a receipt.","calculate_transaction_fee":"Fee substituted for gas used or effective gas price."}[chosen]
        return "Receipt boundary", detail+" Explicit receipt evidence selected the correct tool."
    if "-single-3-" in identifier:
        return "Indirect status", "An implicit inclusion/outcome question was refused; Python recognized the status phrase."
    if identifier=="fa-single-1-3":
        return "Transaction detail versus status", "Nonce request received only a status proposal. Python added details but kept the extra status."
    return "Transaction detail versus status", "Persian transaction-party lookup was refused; Python recognized the sender or recipient cue."

def cell(x):
    return str(x).replace("|","&#124;").replace("\n","<br>")

def js(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"))

def code(s):
    return "```text\n"+s+"\n```\n"

lines=["""# M2 remaining failure analysis

**Conclusion — MIXED_CAUSES.** Application logic explains most of the final failures. Seven of the nine failed requests had a correct raw Qwen proposal before Python changed it. One of the other two had a wrong Qwen proposal and an overbroad Python correction. The final case exposed an invalid combination of model dispositions that the JSON schema allowed and the application correctly rejected. The 33 raw misses include semantic errors, missing context, and two scoring-contract mismatches. The evidence does not isolate model capacity as the primary cause.

## Scope and evidence

The scored variant is **B, corrected experimental Python**, in `B-results.json` under suite `fresh`. It is distinct from the main M2 agent. The original report lists **10 end-to-end misses**. The requested **nine** are the tool-selection failures among 204 cases that require tools. The tenth was a bare hash with a Persian evaluation label after cancellation. The agent correctly asked for intent in English, without invoking a tool or asserting a blockchain fact. It belongs to the exact-language/end-to-end metric only.

The frozen dataset records expected calls and actions, but no reference answer text. The expected answers below are **derived reference renders**, not invented benchmark gold strings. They use matching verified result objects from the frozen evidence. The historical rejection is read through the original checksum-verified dataset tool offline. The actual answers are verbatim benchmark output. The original benchmark retained parsed tool arrays and timings, not the raw Ollama message text or latent intent. “Qwen intent” below means the observable proposed operation or disposition. The raw text is from a new, explicitly labeled routing-only replay of the same aliased user content and the unchanged system prompt/settings. All 40 diagnostic cases reproduced their archived proposal arrays. The scripted replay also reproduced the frozen actions and call lists using recorded proposals, without executing tools.

[Original comparative report](../../docs/M2_LANGGRAPH_COMPARATIVE_REPORT.md) · [Frozen cases](../m2-langgraph/fresh-dataset.json) · [Original B results](../m2-langgraph/B-results.json) · [New diagnostic evidence](diagnostics.json)

## Set reconciliation

| Check | Result |
| --- | ---: |
| Tool-selection failures | 9 |
| Exact argument-binding failures | 9 |
| Intersection | **9** |
| Selection-only failures | 0 |
| Binding-only failures | 0 |
| Raw proposal misses corrected by Python | **31/33** |
| Raw proposal misses still failing after Python | **2/33** |
| Failures introduced downstream of a correct raw proposal | **7/171** |

The exact-binding scorer compares argument dictionaries with multiplicity. Four failures contain the correct requested hash plus a second invocation carrying that same hash. The other five never executed because routing or validation terminated the plan. There was no observed selection of a different hash or wallet among these nine cases. This distinction separates a failed **plan-level binding score** from a literal extraction mistake. The raw proposal score compares the whole tool multiset. See [run_evaluation.py](../m2-audit/run_evaluation.py#L84-L86) and [benchmark.py](../../experiments/m2_langgraph/benchmark.py#L93-L98).

## Nine failed requests
"""]
for r_id in failed:
    r=records[r_id]
    title,classes,intent,source,root,fix=categories[r_id]
    model_intent="; ".join(", ".join(p) for p in r["original_parsed_proposals"])
    got_tools=[c["tool"] for c in r["actual_calls"]]
    want_tools=[c["tool"] for c in r["expected_calls"]]
    lines += [f"### {r_id} — {title}\n",
              "**Exact original request**\n",code(r["question"]),
              "**Conversation history**\n", "None. The frozen case ran in a new session.\n",
              "| Field | Expected | Actual |","| --- | --- | --- |",
              f"| Intent | {cell(intent)} | Qwen proposal indicates {cell(model_intent)}. Final action: `{r['actual_action']}`. |",
              f"| Tool selection | `{js(want_tools)}` | Executed `{js(got_tools)}`. Post-policy candidates `{js(r['post_policy_selection'])}`. |",
              f"| Arguments | `{js([c['arguments'] for c in r['expected_calls']])}` | `{js([c['arguments'] for c in r['actual_calls']])}` |",
              f"| Original logged Qwen proposal | `{js(want_tools)}` | `{js(r['original_parsed_proposals'][0])}` |",
              f"| Final response | {cell(r['expected_response'])} | {cell(r['actual_response'])} |\n",
              "**Exact raw response from the diagnostic replay**\n",code(r["new_ollama_replay"][0]["message"]["content"]),
              f"**Classification** · {classes}.\n",
              f"**Confirmed path** · {root}\n",f"**Source** · {source}\n",
              f"**Smallest correction** · {fix}\n"]

group_totals=Counter(category(records[x])[0] for x in raw_ids)
lines += ["""## All 33 raw-model misses

Each row retains the exact request. The parsed proposal is the archived original output as retained by the benchmark. Its matching new raw JSON text and aliased prompt are in [diagnostics.json](diagnostics.json). The outcome compares the final tool plan with the frozen expected multiset.

| Case | Original user request | Expected tools | Original Qwen proposal | Python outcome and explanation |
| --- | --- | --- | --- | --- |"""]
for identifier,r in records.items():
    if identifier not in raw_ids:continue
    name,desc=category(r)
    result="Unresolved" if identifier in m["raw_unresolved_ids"] else "Corrected"
    lines.append(f"| {identifier} | {cell(r['question'])} | `{js([c['tool'] for c in r['expected_calls']])}` | `{js(r['original_parsed_proposals'][0])}` | **{result}.** {name}. {desc} |")
lines += ["", """### Conversational raw miss

The nine final tool or binding misses have no history. The raw-only miss `en-session-2-2` has one preceding turn, reproduced below. The model input for the correction contains only the masked new user turn. [Workflow.select](../../experiments/m2_langgraph/policy.py#L135-L141) then restores the last validated transaction tool because the user explicitly corrects a single hash. Qwen did not have that tool context. Its refusal cannot establish that the model would misunderstand a fully contextualized correction.
"""]
for prev in records["en-session-2-2"]["history"]:
    lines+=["**Previous user turn**",code(prev["question"]),"**Previous assistant response**",code(prev["response"])]
lines+=["**Correction evaluated by the raw model**",code(records["en-session-2-2"]["question"]),
        """### Raw error patterns and language split

| Pattern | Count |
| --- | ---: |"""]
for name,count in sorted(group_totals.items(),key=lambda p:(-p[1],p[0])):
    lines.append(f"| {name} | {count} |")
lines += ["""
| Measure | English | Persian | Combined |
| --- | ---: | ---: | ---: |
| Applicable tool requests | 102 | 102 | 204 |
| Raw misses | 11/102 (10.78%) | 22/102 (21.57%) | 33/204 |
| Raw misses repaired downstream | 10/11 | 21/22 | 31/33 |
| Raw misses still failing | 1 | 1 | 2 |
| New failures after a correct raw proposal | 2 | 5 | 7 |
| Final tool or binding failures | 3/102 | 6/102 | 9/204 |

Persian raw errors were twice as common in this corpus. Nine Persian receipt prompts alone account for nine misses. Several are variants of the same template, so the observations do not support a general bilingual accuracy claim or a precise estimate of model ability. Historical submission errors were confused with execution errors in both languages. Some raw native/token double proposals reflect an overlapping operation boundary even with clear addresses. The parser ambiguity in the historical case is concrete: [ROUTER_SCHEMA](../../m2_agent/prompts.py#L21-L27) accepts an array of individually permitted enum values and cannot express the mutually exclusive tool/refusal disposition by itself.

The two fan-out cases are different. [Prompt line 8](../../m2_agent/prompts.py#L8) directs Qwen to list each operation once, while [the raw metric](../../experiments/m2_langgraph/benchmark.py#L93-L96) expects two identical tool names because two hashes are requested. Both returns are correct under the routing prompt's operation-level representation. Python expands both correctly. Those are **scoring-contract incompatibilities**, not evidence of a semantic misunderstanding. The official 171/204 score remains recorded. A separate operation-type diagnostic may be useful if the architect approves a revised metric or a subject-aware raw schema.

## Prioritized remediation plan

| Priority | Smallest proposed change | Expected benefit | Limit and regression risk |
| --- | --- | --- | --- |
| P1 | Separate explicit requested fields from incidental qualifiers in capability matching. Apply this first to fee plus sender, and nonce plus recording language. Preserve distinct coordinated requests. | Removes four observed extra-call failures. Avoids unnecessary evidence reads. | An overbroad suppress rule can omit a genuinely requested sender or status. Test independent operations and shared hashes in both languages. |
| P1 | Resolve contract/wallet role pairs before adding native balance or status. Compare semantic intent, identifier roles, and viable plan; ask only when roles genuinely conflict. | Addresses the four Persian token failures without changing the underlying tools. | Do not infer roles from position alone. Competing contracts, multiple holders, missing required fields, and genuine mixed requests still need clarification or fully validated calls. |
| P1 | Make model dispositions mutually exclusive in the structured output schema and retain Python's defensive check. If adopted, allow one safe schema-only recovery before a targeted clarification. | Prevents the observed mixed historical/refusal output from looking structurally acceptable. | A stricter schema may increase malformed responses with a small model. A retry adds latency and must never relax refusal or endpoint controls. |
| P2 | Add short bilingual contrast examples and field-focused tool descriptions for receipt vs transaction, gas units vs paid fee, and recorded submission vs mined failure. Pass only previously validated operation metadata for explicit contextual corrections. | Addresses recurring raw boundary errors and the proven missing-context case. | Prompt changes have not been measured. More context can bias new requests or add latency. Validate on fresh phrasing and explicit topic switches. |
| P2 | Make the raw plan representation and scoring contract agree. Choose one operation plus subject bindings, or define a separate operation-type score. Keep the existing baseline for comparability and obtain architect approval before any threshold change. | Separates legitimate fan-out from wrong operation selection and makes missing bindings directly observable. | Richer plans can be harder for Qwen to emit. Any changed metric must be reported alongside the original and separately justified. |
| P3 | Only if a fresh matched test still shows a substantial semantic gap after the prior changes, compare another local model under the same trusted rules, context, constraints, and hardware with architect approval. | Could test whether remaining semantic errors are capacity-sensitive. | This audit did not isolate capacity from prompt design. A larger model may exceed the 4 GB hardware budget, add latency, or still produce unsafe proposals. It would not correct deterministic over-routing. |

## Uncertainties and disposition

- The nine final failures reproduce from frozen parsed proposals and source code; their primary execution paths are confirmed. The exact historical raw JSON serialization is unavailable. Diagnostic replay text is separate.
- Proposal arrays show external behavior, not a model's private reasoning. The apparent prompt and model contributions are hypotheses where no controlled alternative was executed. No comparative claim about a stronger local model is justified.
- The source evidence shows no primary extraction failure among the nine. The five requests without calls stopped because the selected plan was incompatible or malformed. The four with extra calls each bound the correct literal to every executed operation.
- The output rules and scores were not changed, and no correction was applied. The replay used only the local Ollama routing endpoint and did not construct a blockchain adapter. The original dataset and selected comparative result files were hash-checked before and after. The main implementation and project status were preserved.

**MIXED_CAUSES.** Begin with application capability selection and role disambiguation, then validate prompt and schema changes on a new frozen corpus. Final authorization belongs to the software architect.
"""]
(out/"M2_REMAINING_FAILURE_ANALYSIS.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
print(len(failed),len(raw_ids),dict(group_totals),len(diffs))
