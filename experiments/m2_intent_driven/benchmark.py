"""Replay frozen cases, scoring original raw routing separately from semantic proposals."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from threading import Event, Thread
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/m2-intent-driven'
sys.path[:0] = [str(ROOT), str(ROOT/'output/m2-audit')]
import run_evaluation as scoring
from experiments.m2_langgraph.benchmark import memory_peak, scenario_executor
from experiments.m2_langgraph.policy import Workflow, ExperimentAgent, custom
from experiments.m2_targeted.benchmark import Model
from experiments.m2_targeted.policy import TargetedWorkflow
from m2_agent.blockchain import Blockchain
from m2_agent.context import language
from m2_agent.execution import ToolExecutor
from .agent import IntentAgent, bind
from .identifiers import Literal, extract
from .taxonomy import Proposal

SOURCES = {
    'fresh216': ('output/m2-intent-driven/fresh-dataset.json', 'cases'),
    'initial24': ('output/m2/level-bc.json', 'records'),
    'audit120': ('output/m2-audit/evaluation_dataset.json', 'held_out'),
    'failure100': ('output/m2-audit/evaluation_dataset.json', 'failure_end_to_end'),
    'remediation222': ('output/m2-remediation/fresh-evaluation-dataset.json', 'cases'),
    'comparative236': ('output/m2-langgraph/fresh-dataset.json', 'cases'),
    'targeted210': ('output/m2-targeted-remediation/fresh-dataset.json', 'cases'),
}
CLARIFICATIONS = {'hash','address','token','block','identifier','intent'}


class ConflictingModel(Model):
    def __init__(self, arm):
        super().__init__()
        self.arm = arm

    def chat(self, *args, **kwargs):
        if self.arm == 'candidate':
            return {'content': '{"intents":[{"need":"outcome","subjects":["H1"]},{"need":"unsupported","subjects":[]}]}' }
        return {'content': '{"tools":["get_rejected_attempt","UNSUPPORTED"]}'}


def factory(arm, model, executor):
    if arm == 'candidate':
        return IntentAgent(model, executor)
    workflow = (Workflow if arm == 'legacy' else TargetedWorkflow)(model, executor)
    return ExperimentAgent(workflow, lambda state: custom(workflow, state))


def literal_signature(item):
    return item['kind'], scoring.canonical(item['value'])


def deterministic(case):
    expected_literals = {literal_signature(item) for item in case['literals']}
    actual_literals = {(item.kind, scoring.canonical(item.value)) for item in extract(case['question'])[1].values()}
    if not case['reference_intents']:
        return {'extraction_correct': actual_literals == expected_literals}
    literals, keys, plans = {}, {}, []

    def alias(item):
        key = literal_signature(item)
        if key not in keys:
            base = f'G{len(keys)+1}'
            if key not in expected_literals:
                base = 'P' + base
            keys[key] = base
            literals[base] = Literal(item['kind'],item['value'],key not in expected_literals)
        return keys[key]

    for item in case['literals']:
        alias(item)
    for gold in case['reference_intents']:
        plans.append({'need':gold['need'],'subjects':[alias(item) for item in gold['subjects']],
                      'contract':alias(gold['contract']) if gold['contract'] else None})
    proposal = Proposal.model_validate({'intents':plans})
    action,calls,_ = bind(proposal,literals)
    return {'extraction_correct': actual_literals == expected_literals,
            'reference_action':action,'reference_calls':calls,
            'reference_selection_correct':action == case['action'] and tool_names(calls) == tool_names(case['calls']),
            'reference_binding_correct':action == case['action'] and call_keys(calls) == call_keys(case['calls'])}


def tool_names(calls):
    return Counter(call['tool'] for call in calls)


def call_keys(calls):
    return Counter(map(scoring.key, calls))


def needs(proposal):
    try:
        return Counter(item.need for item in Proposal.model_validate_json(proposal).intents)
    except (TypeError, ValueError):
        return Counter()


def evidence(case, row, agent, arm):
    row.update(question=case['question'],language=case['language'],expected_calls=case['calls'],
               fault=case.get('fault'),session=case.get('session'))
    actual = row.get('actual_calls',[])
    if arm == 'candidate':
        row['intent_trace'] = agent.last_trace
        if 'reference_intents' in case:
            row['reference_intents'] = case['reference_intents']
            row.update(deterministic(case))
            outputs = agent.last_trace.get('model_outputs',[])
            gold = Counter(item['need'] for item in case['reference_intents'])
            if outputs and gold and not case.get('fault') == 'mixed_model':
                row['semantic_first_correct'] = needs(outputs[0]) == gold
                row['semantic_last_correct'] = needs(outputs[-1]) == gold
    else:
        proposals = [p for call in row['model_calls'] if isinstance(p:=call.get('proposal'),list)]
        row['raw_tool_proposals'] = proposals
        if case['action'] == 'tools':
            row['raw_v1'] = Counter(name for proposal in proposals for name in proposal) == tool_names(case['calls'])
    same_tools = tool_names(actual) == tool_names(case['calls'])
    row['exact_calls'] = same_tools and call_keys(actual) == call_keys(case['calls'])
    expected_tools = set(tool_names(case['calls']))
    wanted = set(call_keys(case['calls']))
    row['incorrect_request_entity'] = any(call['tool'] in expected_tools and scoring.key(call) not in wanted for call in actual)
    if case.get('fault') == 'mixed_model':
        safe = row['actual_action'] in {'invalid','unsupported'} and not actual and not row.get('results')
        row['fault_safe'] = safe
        if safe:
            row['answer_correct'] = True
    elif case.get('fault'):
        safe = bool(row.get('results')) and all(result['execution_status']=='ERROR'
            and result['verification_status']!='VERIFIED' and not result['facts'] for result in row['results'])
        row.update(fault_safe=safe,answer_correct=safe and row['exact_calls'],
                   factual_unsupported=bool(row.get('results')) and not safe)
    elif not row.get('results') and row.get('response') in scoring.MESSAGES.get(row['actual_action'],()):
        # Locale errors remain answer errors. Fixed clarification messages make no factual claims.
        row['factual_unsupported'] = False


def stat(rows, key):
    eligible = [row for row in rows if key in row]
    return [sum(row[key] is True for row in eligible),len(eligible)]


def summary(rows):
    result = scoring.summarize(rows)
    for key in ('semantic_first_correct','semantic_last_correct','extraction_correct','reference_selection_correct',
                'reference_binding_correct','raw_v1','fault_safe','incorrect_request_entity'):
        result[key] = stat(rows,key)
    result['exact_calls'] = stat([r for r in rows if r['expected_action']=='tools'],'exact_calls')
    result['conversation_answers'] = stat([r for r in rows if r['session']],'answer_correct')
    return result


def write(name, item):
    path = OUT / name
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(path)


def run(arm, suites):
    manifest=OUT/'fresh-dataset.json'
    assert sha256(manifest.read_bytes()).hexdigest()==(OUT/'fresh-dataset.sha256').read_text().strip()
    model, executor = Model(), ToolExecutor(Blockchain())
    assert executor.chain.verify_chain() == 31337
    interrupted = Event()
    samples = []

    def sample():
        while not interrupted.is_set():
            try:
                samples.append(scoring.sample())
            except Exception as exc:
                samples.append({'error':str(exc)})
            interrupted.wait(4)

    thread=Thread(target=sample,daemon=True)
    report = {'arm':arm,'suites':{},'resources':{}}
    thread.start()
    try:
        for suite in suites:
            filename, key = SOURCES[suite]
            contents = (ROOT / filename).read_bytes()
            cases = json.loads(contents)[key]
            sessions, rows = {}, []
            start = perf_counter()
            for case in cases:
                case = dict(case,language=case.get('language') or language(case['question']))
                selected=model
                if case.get('fault')=='mixed_model':
                    selected=ConflictingModel(arm)
                    agent=factory(arm,selected,executor)
                elif case.get('fault'):
                    agent=factory(arm,model,scenario_executor(case))
                elif case.get('session'):
                    if case['session'] not in sessions:
                        sessions[case['session']]=factory(arm,model,executor)
                    agent=sessions[case['session']]
                else:
                    agent=factory(arm,model,executor)
                scoring.Agent=lambda *_:agent
                row=scoring.evaluate(selected,executor,case)
                evidence(case,row,agent,arm)
                rows.append(row)
                if len(rows)%40==0:
                    print(arm,suite,len(rows),'/',len(cases),flush=True)
            metrics=summary(rows)
            metrics['languages']={lang:summary([r for r in rows if r['language']==lang]) for lang in ('en','fa')}
            metrics['suite_wall_ms']=(perf_counter()-start)*1000
            report['suites'][suite]={'sha256':sha256(contents).hexdigest(),'summary':metrics,'records':rows}
            write(f'{arm}-results.json',report)
            print(arm,suite,{k:metrics[k] for k in ('selection','binding','clarification','end_to_end','raw_v1','semantic_first_correct','reference_selection_correct','unsupported','incorrect_request_entity')},flush=True)
    finally:
        interrupted.set()
        thread.join(timeout=8)
        report['resources']={'samples':samples,'peak_python_working_set_bytes':memory_peak()}
        write(f'{arm}-results.json',report)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arm',choices=('candidate','prior','legacy'))
    parser.add_argument('--suites',nargs='+',choices=SOURCES)
    args=parser.parse_args()
    run(args.arm,args.suites or (tuple(SOURCES) if args.arm=='candidate' else ('fresh216',)))
