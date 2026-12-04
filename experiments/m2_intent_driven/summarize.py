"""Summarize the frozen replay and audit effects hidden by tool-only scoring."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'output/m2-intent-driven'


def read(path):
    return json.loads(path.read_bytes())


def scope(call):
    args=call['arguments']
    if 'transaction_hash' in args:
        return 'transaction', args['transaction_hash'].lower()
    if 'block' in args:
        key=args['block']
        return 'block',key.lower() if isinstance(key,str) else key
    return None


def crossed_namespace(row):
    expected = {scope(call) for call in row['expected_calls']}
    findings = []
    for call in row.get('actual_calls',[]):
        subject = scope(call)
        if subject and subject not in expected and any(item and item[1] == subject[1] for item in expected):
            findings.append(dict(tool=call['tool'],subject=subject))
    return findings


def raw_needs(content):
    try:
        return Counter(item['need'] for item in json.loads(content)['intents'])
    except (TypeError, ValueError, KeyError):
        return Counter()


def suite_evidence(records):
    cross_type, wrong_reference, missed_faults = [], [], []
    for row in records:
        overlap = crossed_namespace(row)
        if overlap:
            cross_type.append(dict(id=row['id'],calls=overlap))
        if row['incorrect_request_entity']:
            wrong_reference.append(row['id'])
        if row.get('fault_safe') is False:
            missed_faults.append(dict(id=row['id'],fault=row['fault'],actual_action=row['actual_action'],
                                     actual_calls=row.get('actual_calls'),results=row.get('results')))
    return dict(crossed_entity_namespace=cross_type,wrong_reference_same_tool=wrong_reference,fault_misses=missed_faults)


def fresh_evidence(records):
    counts=Counter()
    details=[]
    for row in records:
        trace=row['intent_trace']
        inputs=trace.get('model_outputs',[])
        expected=Counter(item['need'] for item in row['reference_intents'])
        if inputs and 'semantic_last_correct' in row:
            actual=raw_needs(inputs[-1])
            if actual['outcome'] > expected['outcome']:
                counts['extraneous_outcome'] += 1
            if trace.get('corrections'):
                counts['corrections'] += 1
            if row['semantic_last_correct'] and row['expected_action']=='tools':
                counts['correct_need_on_tool_case'] += 1
                if not row['exact_calls']:
                    counts['correct_need_but_wrong_or_missing_calls'] += 1
            if not row['semantic_last_correct'] and row['exact_calls'] and row['expected_action']=='tools':
                counts['wrong_need_hidden_by_final_tool_score'] += 1
        if not row['answer_correct'] or row.get('semantic_last_correct') is False and row['exact_calls']:
            details.append({key:row.get(key) for key in ('id','question','reference_intents','intent_trace','expected_action',
                'actual_action','expected_calls','actual_calls','answer_correct','semantic_last_correct','response')})
    return dict(counts=counts, per_case=details)


def main():
    candidate, prior, legacy = (read(OUT/f'{arm}-results.json') for arm in ('candidate','prior','legacy'))
    original = read(ROOT/'output/m2-targeted-remediation/acceptance-summary.json')
    targeted_baseline = {row['id']:row for row in candidate['suites']['targeted210']['records']}
    previous_misses = []
    for item in original['fresh_misses']:
        row=targeted_baseline[item['case']['id']]
        previous_misses.append({key:row[key] for key in ('id','question','expected_calls','actual_calls','intent_trace','exact_calls')})
    output=dict(fresh_arms={item['arm']:item['suites']['fresh216']['summary'] for item in (candidate,prior,legacy)},
        diagnostics={suite:suite_evidence(item['records']) for suite,item in candidate['suites'].items()},
        fresh_semantic=fresh_evidence(candidate['suites']['fresh216']['records']),
        prior_targeted_open_cases=previous_misses)
    (OUT/'analysis-summary.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(output['fresh_semantic']['counts'])
    for label, stats in output['diagnostics'].items():
        print(label,len(stats['crossed_entity_namespace']),len(stats['wrong_reference_same_tool']),len(stats['fault_misses']))
    print('previous open cases recovered:',sum(r['exact_calls'] for r in previous_misses), '/',len(previous_misses))

if __name__=='__main__':
    main()
