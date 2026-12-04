"""Reconcile the fixed M1 evidence through this candidate and the independent oracle."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'output/m2-intent-driven'
sys.path[:0] = [str(ROOT),str(ROOT/'output/m2-audit')]
import audit_support
import oracle
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from .agent import IntentAgent


class ReferenceModel:
    def __init__(self, need):
        self.need = need

    def chat(self, *args, **kwargs):
        return {'content':json.dumps({'intents':[{'need':self.need,'subjects':[]}]})}


def main():
    # Redirect the reused independent harness's output in this process only.
    audit_support.OUT = OUT
    oracle.main()
    reconciliation = json.loads((OUT/'rpc-reconciliation.json').read_bytes())
    assert not reconciliation['mismatches']
    executor = ToolExecutor(Blockchain())
    assert executor.chain.verify_chain() == 31337
    totals, reasons, records, discrepancies = Counter(), Counter(), [], []

    def check(question, need, tool, args):
        answer = IntentAgent(ReferenceModel(need),executor).ask(question)
        if answer.calls != [{'tool':tool,'arguments':args}] or len(answer.results)!=1:
            return None
        result = answer.results[0]
        return result if oracle.matches_result(result,tool,args) else None

    for scenario in oracle.DATA['rows']:
        scenario_id,h = scenario['scenarioId'],scenario['transactionHash']
        expected = scenario['observedOutcome']
        args = {'transaction_hash':h}
        if expected == 'REJECTED':
            result = check(f'Find the recorded submission rejection for {scenario_id}.','rejection_record',
                           'get_rejected_attempt',{'identifier':scenario_id})
        elif expected == 'FAILED':
            result = check(f'Which error caused the mined revert of {h}?','failure_cause',
                           'analyze_transaction_failure',args)
        else:
            result = check(f'Did {h} complete?','outcome','get_transaction_status',args)
        valid = result is not None and result.transaction_status == expected
        record = {'id':scenario_id,'status_expected':expected,'status_observed':result.transaction_status if result else None,
                  'scenario_matches':valid}
        totals['scenarios'] += int(valid)
        if expected == 'FAILED':
            name,abi_args = oracle.trace_reason(h)
            reason_match = valid and name==scenario['verifiedFailureReason']['name']
            totals['reasons'] += int(reason_match)
            reasons[name] += int(reason_match)
            record.update(reason_matches=reason_match,independent_reason=name,independent_abi_arguments=abi_args)
        if expected in {'SUCCESS','FAILED'}:
            fee = check(f'What total fee was paid on {h}?','paid_execution_fee','calculate_transaction_fee',args)
            match = fee is not None and fee.facts.get('fee_wei')==scenario['transactionFeeWei']
            totals['fees'] += int(match)
            record.update(fee_matches=match,fee_wei=fee.facts.get('fee_wei') if fee else None)
        if not valid or record.get('reason_matches') is False or record.get('fee_matches') is False:
            discrepancies.append(scenario_id)
        records.append(record)
    audit_support.write('scenario-sweep.json',{'counts':dict(totals),'reason_breakdown':dict(reasons),
                        'discrepancies':discrepancies,'records':records})
    print(dict(totals),dict(reasons),discrepancies,flush=True)
    assert totals == {'scenarios':240,'reasons':100,'fees':200} and not discrepancies


if __name__ == '__main__':
    main()
