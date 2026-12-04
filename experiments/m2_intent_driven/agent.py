"""Custom orchestration with strict, operation-specific deterministic execution."""
from dataclasses import dataclass
import json
from time import perf_counter

from pydantic import ValidationError
from m2_agent.agent import Answer, MESSAGES, PROHIBITED
from m2_agent.context import CANCEL, language
from m2_agent.errors import AgentError
from m2_agent.registry import TOOLS
from m2_agent.response import compose
from .identifiers import extract, with_history
from .prompts import SYSTEM, response_schema
from .taxonomy import CONTRACTS, Proposal


class PlanError(ValueError):
    pass


class UnsafePlan(PlanError):
    pass


def choose_alias(requested, allowed, literals):
    if not requested:
        compatible=[alias for alias, value in literals.items() if value.kind in allowed and not value.previous]
        if len(compatible)==1:
            return compatible
        return []
    if len(set(requested))!=len(requested):
        raise PlanError("Repeated subject alias")
    if any(alias not in literals or literals[alias].kind not in allowed for alias in requested):
        raise PlanError("Unknown alias or incompatible subject type")
    if any(literals[a].previous for a in requested) and any(
        value.kind in allowed and not value.previous for value in literals.values()
    ):
        raise PlanError("A prior target cannot replace an explicit same-type target")
    return requested


def bind(plan, literals):
    dispositions=[item.need for item in plan.intents if item.need in {"clarify","unsupported"}]
    if dispositions:
        if len(plan.intents)!=1 or plan.intents[0].subjects or plan.intents[0].contract is not None:
            raise UnsafePlan("Conflicting disposition")
        return ("intent" if dispositions[0]=="clarify" else "unsupported"),[],{}
    calls=[]
    referenced={}
    for requested in plan.intents:
        spec=CONTRACTS[requested.need]
        if requested.contract is not None and spec.secondary is None:
            raise PlanError("Extra argument for this information need")
        eligible=literals
        if requested.contract is not None:
            eligible={key:value for key,value in literals.items() if key!=requested.contract}
        targets=choose_alias(requested.subjects,spec.identifier_types,eligible)
        if not targets:
            count=sum(v.kind in spec.identifier_types and not v.previous for v in eligible.values())
            return ("intent" if count>1 else spec.missing),[],{}
        for alias in targets:
            arguments={spec.field:literals[alias].value}
            used=[alias]
            if spec.secondary=="token_address":
                if requested.contract is None:
                    return "token",[],{}
                tokens=choose_alias([requested.contract],{"address"},literals)
                if tokens[0]==alias:
                    raise PlanError("Wallet and token roles need distinct references")
                arguments["token_address"]=literals[tokens[0]].value
                used.extend(tokens)
            elif spec.secondary=="run_id" and (isinstance(literals[alias].value,int) or requested.contract):
                if not requested.contract:
                    return "identifier",[],{}
                run=choose_alias([requested.contract],{"run"},literals)[0]
                arguments["run_id"]=literals[run].value
                used.append(run)
            args=TOOLS[spec.tool].schema.model_validate(arguments).model_dump(exclude_none=True)
            call={"tool":spec.tool,"arguments":args}
            if call not in calls:
                calls.append(call)
            for key in used:
                canonical=key[1:] if literals[key].previous else key
                # Collision is avoided by never binding a previous alias in place of a current one.
                referenced[canonical]=literals[key]
            if len(calls)>3:
                return "intent",[],{}
    return "tools",calls,referenced


@dataclass(frozen=True)
class Focus:
    aliases: dict
    needs: tuple[str,...]


class IntentAgent:
    def __init__(self, model, executor):
        self.model=model
        self.executor=executor
        self.focus=None
        self.pending=None
        self.last_trace={}

    def decide(self,question):
        if not isinstance(question,str) or not question.strip() or len(question)>3000:
            return "invalid",[],{},None
        if CANCEL.fullmatch(question.strip()):
            return "cancelled",[],{},None
        if PROHIBITED.search(question):
            return "unsupported",[],{},None
        masked,current=extract(question)
        self.last_trace["current"]={k:(v.kind,v.value) for k,v in current.items()}
        if len(current)>8 or any(item.kind=="invalid" for item in current.values()):
            return "invalid",[],{},None
        if self.pending and masked.strip() in current:
            prior,missing=self.pending
            types={"hash":{"hash"},"address":{"address"},"token":{"address"},
                   "block":{"hash","number"},"identifier":{"scenario","number","run"}}
            if current[masked.strip()].kind in types[missing]:
                question=prior+"\n"+question
                masked,current=extract(question)
        if masked.strip() in current:
            return "intent",[],{},None
        single_focus=self.focus if self.focus and len(self.focus.needs)==1 else None
        values=with_history(current,single_focus.aliases if single_focus else {})
        payload=masked
        if single_focus:
            hints=", ".join(f"P{k} ({entity.kind})" for k,entity in single_focus.aliases.items())
            payload+=f"\nPrevious verified focus (use only if referred to): {single_focus.needs[0]}, {hints}."
        self.last_trace.update(masked=masked, model_input=payload, aliases={k:(v.kind,v.value) for k,v in values.items()})
        for attempt in range(2):
            try:
                guard=SYSTEM if not attempt else SYSTEM+"\nCorrect the invalid prior format. Use only allowed needs and supplied aliases."
                reply=self.model.chat(guard,payload,schema=response_schema(tuple(values)),num_predict=180)
                content=reply["content"]
                self.last_trace["model_outputs"].append(content)
                raw=json.loads(content)
                if isinstance(raw,dict) and isinstance(raw.get("intents"),list):
                    for item in raw["intents"]:
                        if isinstance(item,dict) and (
                            {"tool","rpc","endpoint"}.intersection(item) or isinstance(item.get("need"),str)
                            and item["need"] not in {*CONTRACTS,"clarify","unsupported"}
                        ):
                            raise UnsafePlan("Unregistered operation or execution control")
                plan=Proposal.model_validate_json(content)
                action,calls,used=bind(plan,values)
                self.last_trace["plan"]=plan.model_dump(exclude_none=True)
                return action,calls,used,question
            except AgentError:
                return "unavailable",[],{},None
            except UnsafePlan as exc:
                self.last_trace["error"]=str(exc)
                return "unsupported",[],{},None
            except (ValueError, ValidationError, KeyError, TypeError) as exc:
                self.last_trace["error"]=type(exc).__name__
        self.last_trace["corrections"]=1
        return "intent",[],{},None

    def ask(self,question):
        start=perf_counter()
        self.last_trace={"model_outputs":[],"corrections":0}
        action,calls,used,expanded=self.decide(question)
        self.last_trace["corrections"]=max(0,len(self.last_trace["model_outputs"])-1)
        self.focus=None
        self.pending=None
        locale=language(expanded or question)
        if action!="tools":
            if expanded and action in {"hash","address","token","block","identifier"}:
                self.pending=(expanded[:1500],action)
            return Answer(MESSAGES[action][int(locale=="fa")],action,[],[],duration_ms=(perf_counter()-start)*1000)
        results=[self.executor.execute(call["tool"],call["arguments"]) for call in calls]
        if (len(calls)==1 and results[0].execution_status=="OK"
                and results[0].verification_status in {"VERIFIED","RECORDED"}):
            normalized={alias.removeprefix("P"):value for alias,value in used.items()}
            needs=tuple(dict.fromkeys(item["need"] for item in self.last_trace["plan"]["intents"]))
            if normalized and len(needs)==1:
                self.focus=Focus(normalized,needs)
        text,_=compose(None,question,results,locale)
        return Answer(text,action,calls,results,duration_ms=(perf_counter()-start)*1000)
