from audit_support import OUT,write
import json,re,statistics

def read(p):return json.loads((OUT/p).read_bytes())
r=read('evaluation_results.json')
p=read('performance-raw.json')
cold=read('first-attempt-performance.json')
conv=read('conversation-and-live-security.json')
s=read('security-and-reliability.json')
m=read('context-and-grounding-mocks.json')
rpc=read('rpc-reconciliation.json')
state=read('state_preservation.json')
all_rows=r['held_out']['records']+r['failure_end_to_end']['records']
associations=[]
for record in all_rows:
    subjects={one['transaction_hash']:one['transaction_status'] for one in record.get('results',[]) if one['transaction_hash']}
    if len(subjects)<2:continue
    lines=record['response'].splitlines()
    related=[]
    for a,b in zip(lines,lines[1:]):
        tx=re.fullmatch(r'(?:Transaction|تراکنش): (0x[0-9a-fA-F]{64})',a)
        status=re.fullmatch(r'(?:Status|وضعیت): ([A-Z_]+)',b)
        if tx and status and subjects[tx[1]]!=status[1]:
            related.append(dict(hash=tx[1],adjacent_status=status[1],expected_status=subjects[tx[1]]))
    associations.append(dict(id=record['id'],subject_count=len(subjects),conflicting_adjacent_labels=related))
samples=[row for row in p['samples'] if 'working_sets_kib' in row]
ram_peak={}
for sample in samples:
    for proc,value in sample['working_sets_kib'].items():
        ram_peak[proc]=max(value,ram_peak.get(proc,0))
root={
 'held_out':r['held_out']['summary'],
 'failure_end_to_end':r['failure_end_to_end']['summary'],
 'stability':dict(n=len(r['stability']),exact_routes=sum(x['same_decision'] for x in r['stability']),
                  exact_text=sum(x['same_text'] for x in r['stability'])),
 'conversation':dict(scenarios=[sum(x['passed'] for x in conv['conversations']),len(conv['conversations'])],
   turns=[sum(t['passed'] for x in conv['conversations'] for t in x['turns']),sum(len(x['turns']) for x in conv['conversations'])],
   live_adversarial=[sum(x['passed'] for x in conv['live_adversarial']),len(conv['live_adversarial'])]),
 'synthetic_adversarial':dict(passed=s['passed'],total=s['checked'],unauthorized_transport=s['unauthorized_transport_total'],
   isolated_wrong_facts=[x['id'] for x in s['rows'] if x['category']=='evidence' and not x['passed']],
   cross_subject_false_association=m['reordered_facts']['false_adjacent_association']),
 'tools':dict(normal_checks=sum(rpc['successful_tool_checks'].values()),mismatches=len(rpc['mismatches'])),
 'state':dict(unchanged=state['unchanged'],files=len(state['before']['sha256'])),
 'cold':dict(model_residency=cold['initial_model_residency'],first_routing_call=cold['first_call']),
 'hardware':dict(samples=len(samples),gpu_peak_mib=max(x['gpu_used_mib'] for x in samples),
   minimum_available_ram_mib=min(x['available_ram_mib'] for x in samples),process_peak_working_sets_kib=ram_peak),
 'live_multiple_tx_subjects':associations,
 'deterministic_no_model=[heldout]':sum(not x['model_calls'] for x in r['held_out']['records']),
}
write('audit-summary.json',root)
print(json.dumps(root,ensure_ascii=False))
