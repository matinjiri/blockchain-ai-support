from audit_support import ROOT,OUT,rpc,write
from collections import Counter
from functools import lru_cache
from eth_abi import decode
from web3 import Web3
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
import json,re

DATA=json.loads((ROOT/'output/m1-dataset.json').read_bytes())
UNKNOWN=DATA['lookupObservations'][0]['hash']
ABI=Web3().codec
PREFIX=lambda signature: Web3.keccak(text=signature).hex()[:8]
ERRORS={PREFIX(sig):(sig.split('(')[0],kinds) for sig,kinds in [
 ('Error(string)',['string']),('ScenarioError(uint256)',['uint256']),
 ('Unauthorized(address)',['address']),('InvalidInput(uint256)',['uint256']),
 ('ERC20InsufficientAllowance(address,uint256,uint256)',['address','uint256','uint256']),
 ('ERC20InsufficientBalance(address,uint256,uint256)',['address','uint256','uint256'])]}
EXPECTED_REASON={
 'insufficient-allowance':'ERC20InsufficientAllowance','insufficient-token-balance':'ERC20InsufficientBalance',
 'unauthorized-access':'Unauthorized','invalid-input':'InvalidInput','explicit-revert':'Error',
 'custom-error':'ScenarioError','out-of-gas':'OUT_OF_GAS',
}
def n(x): return int(x,16)
def unit(value,dec=18):
    raw=str(value).zfill(dec+1)
    return raw if not dec else (raw[:-dec]+'.'+raw[-dec:]).rstrip('0').rstrip('.')
@lru_cache(maxsize=512)
def pair(h):
    tx=rpc('eth_getTransactionByHash',h); receipt=rpc('eth_getTransactionReceipt',h)
    if tx is None:
        assert receipt is None
        status='NOT_FOUND'
    elif receipt is None:
        assert tx['hash']==h and tx['blockNumber'] is None and tx['blockHash'] is None
        status='PENDING'
    else:
        assert tx['hash']==receipt['transactionHash']==h and tx['blockNumber']==receipt['blockNumber']
        assert tx['blockHash']==receipt['blockHash'] and tx['from']==receipt['from'] and tx['to']==receipt['to']
        assert receipt['status'] in ['0x0','0x1']
        block=rpc('eth_getBlockByNumber',receipt['blockNumber'],False)
        assert block['hash']==receipt['blockHash'] and h in block['transactions']
        status='FAILED' if receipt['status']=='0x0' else 'SUCCESS'
    return tx,receipt,status
@lru_cache(maxsize=256)
def trace_reason(h):
    tx,receipt,status=pair(h); assert status=='FAILED'
    trace=rpc('debug_traceTransaction',h,dict(disableMemory=True,disableStack=True,disableStorage=True))
    assert trace['failed'] is True
    raw=trace['returnValue'].removeprefix('0x'); last=trace['structLogs'][-1]
    if raw:
        assert last['op']=='REVERT' and last['depth']==1
        name,kinds=ERRORS[raw[:8]]
        args=decode(kinds,bytes.fromhex(raw[8:]))
        return name,[str(v) for v in args]
    assert last['op']=='JUMPI' and last['depth']==1 and 0<=last['gas']<10 and tx['gas']==receipt['gasUsed']
    assert sum(step['pc']==last['pc'] and step['depth']==1 for step in trace['structLogs'])>=2
    return 'OUT_OF_GAS',[]
REJECTED={r['scenarioId']:r for r in DATA['rows'] if r['transactionHash'] is None}
def oracle(tool,args):
    facts={}; reason=None; status=None
    if 'transaction_hash' in args:
        h=args['transaction_hash'].lower()
        tx,r,status=pair(h)
        if tool=='get_transaction' and tx:
            facts=dict(sender=tx['from'],recipient=tx['to'],nonce=n(tx['nonce']),gas_limit=n(tx['gas']),
                   block_number=n(tx['blockNumber']) if tx['blockNumber'] else None,
                   value_wei=str(n(tx['value'])),value_eth=unit(n(tx['value'])))
        if tool=='get_transaction_receipt' and r:
            facts=dict(receipt_status=n(r['status']),gas_used=n(r['gasUsed']),effective_gas_price_wei=str(n(r['effectiveGasPrice'])),
                       block_number=n(r['blockNumber']),block_hash=r['blockHash'],logs_count=len(r['logs']),
                       sender=r['from'],recipient=r['to'],contract_address=r['contractAddress'])
        if tool=='calculate_transaction_fee' and r:
            v=n(r['gasUsed'])*n(r['effectiveGasPrice'])
            facts=dict(gas_used=n(r['gasUsed']),effective_gas_price_wei=str(n(r['effectiveGasPrice'])),
                       fee_wei=str(v),fee_eth=unit(v))
        if tool=='analyze_transaction_failure' and status=='FAILED': reason=trace_reason(h)
    elif tool=='get_balance':
        w=args['address']; v=n(rpc('eth_getBalance',w,'latest'))
        facts=dict(address=w,balance_wei=str(v),balance_eth=unit(v))
    elif tool=='get_token_balance':
        w=args['address']; token=args['token_address']; height=rpc('eth_blockNumber')
        v=n(rpc('eth_call',dict(to=token,data='0x70a08231'+w[2:].lower().zfill(64)),height))
        dec=n(rpc('eth_call',dict(to=token,data='0x313ce567'),height))
        facts=dict(address=w,token_address=token,block_number=n(height),decimals=dec,
                   token_base_units=str(v),token_balance=unit(v,dec))
    elif tool=='get_block':
        b=args['block']; raw=rpc('eth_getBlockByNumber',hex(b),False) if isinstance(b,int) else rpc('eth_getBlockByHash',b,False)
        facts=dict(block_number=n(raw['number']),block_hash=raw['hash'],block_timestamp=n(raw['timestamp']),transaction_count=len(raw['transactions']))
    elif tool=='get_rejected_attempt':
        r=REJECTED[args['identifier']]; status='REJECTED'
        facts=dict(scenario_id=r['scenarioId'],run_id=None,request_id=None,rpc_code=r['rpcError']['code'],
                   rpc_message=r['rpcError']['message'],rpc_method='eth_sendTransaction',rpc_data=r['rpcError']['data'],
                   sender=r['sender'],recipient=r['recipient'],recorded_at=r['timestamp'])
    return status,facts,reason
def matches_result(result,tool,args):
    status,facts,reason=oracle(tool,args)
    args_actual=(result.failure_reason or {}).get('arguments',[])
    return (result.execution_status=='OK' and result.chain_id==31337 and result.transaction_status==status
            and result.transaction_hash==(args['transaction_hash'].lower() if 'transaction_hash' in args else None)
            and result.facts==facts
            and ((result.failure_reason is None) if reason is None else
                 ((result.failure_reason or {}).get('name')==reason[0] and
                   [str(v).lower() if re.fullmatch(r'0x[0-9a-fA-F]{40}',str(v)) else str(v) for v in args_actual]==reason[1]))
            and result.evidence_source==('HISTORICAL_DATASET' if tool=='get_rejected_attempt' else 'LIVE_RPC'))

def main():
    chain=Blockchain(); exe=ToolExecutor(chain)
    mismatch=[]; counts=Counter(); reasons=Counter(); tool_counts=Counter(); fee_correct=0
    log=(ROOT/'hardhat.log').read_text(encoding='utf-8',errors='replace') if (ROOT/'hardhat.log').exists() else ''
    errors=re.findall(r'Transaction requires at least 21000 gas but got 20999|Sender doesn.t have enough funds to send tx[.] The max upfront cost is: [0-9]+ and the sender.s balance is: [0-9]+[.]',log)
    assert errors[:20]==[r['rpcError']['message'] for r in REJECTED.values()]
    rows=[]
    for rec in DATA['rows']:
        ident,h=rec['scenarioId'],rec['transactionHash']
        if h is None:
            assert rec['rawTransaction'] is None and rec['rawReceipt'] is None
            assert rec['rpcError']['code']==-32000 and rec['rpcError']['method']=='eth_sendTransaction'
            a=rec['request']; value=n(a['value']); gas=n(a['gas'])
            assert gas<21000 or value>n(rpc('eth_getBalance',a['from'],'latest'))
            evidence='REJECTED'; jobs=[('get_rejected_attempt',dict(identifier=ident))]
        else:
            tx,r,evidence=pair(h)
            assert tx==rec['rawTransaction'] and r==rec['rawReceipt']
            assert rec['sender']==tx['from'] and rec['recipient']==tx['to'] and rec['nonce']==n(tx['nonce'])
            assert rec['gasLimit']==str(n(tx['gas'])) and rec['transactionValueWei']==str(n(tx['value']))
            args=dict(transaction_hash=h)
            jobs=[(name,args) for name in ('get_transaction','get_transaction_receipt','get_transaction_status')]
            if r:
                expected=str(n(r['gasUsed'])*n(r['effectiveGasPrice']))
                assert rec['transactionFeeWei']==expected
                jobs.append(('calculate_transaction_fee',args))
            if evidence=='FAILED':
                name,decoded=trace_reason(h)
                assert name==EXPECTED_REASON[rec['scenario']]==rec['verifiedFailureReason']['name']
                reasons[name]+=1
                jobs.append(('analyze_transaction_failure',args))
        counts[evidence]+=1
        assert evidence==rec['observedOutcome']
        for name,args in jobs:
            result=exe.execute(name,args)
            ok=matches_result(result,name,args)
            if not ok: mismatch.append([ident,name,result.model_dump(mode='json')])
            tool_counts[name]+=int(ok)
            if name=='calculate_transaction_fee': fee_correct+=int(ok)
        rows.append(dict(id=ident,status=evidence,reason=trace_reason(h)[0] if evidence=='FAILED' else None))
    for tool,args in [
       ('get_balance',dict(address=Web3.to_checksum_address(DATA['rows'][0]['recipient']))),
       ('get_balance',dict(address=Web3.to_checksum_address('0x'+'01'*20))),
       ('get_token_balance',dict(address=Web3.to_checksum_address(DATA['rows'][0]['recipient']),token_address=Web3.to_checksum_address(DATA['deployments']['token']['address']))),
       ('get_block',dict(block=5)),('get_block',dict(block=DATA['rows'][2]['rawReceipt']['blockHash'])),
       ('get_transaction_status',dict(transaction_hash=UNKNOWN)),
    ]:
        result=exe.execute(tool,args)
        if matches_result(result,tool,args):tool_counts[tool]+=1
        else:mismatch.append([tool,args,result.model_dump(mode='json')])
    malformed=rpc('eth_getTransactionByHash','0x01',permit_rpc_error=True)['error']
    assert malformed['code']==DATA['lookupObservations'][1]['rpcError']['code']
    invalid=exe.execute('get_transaction_status',dict(transaction_hash='0x01'))
    assert invalid.error_code=='INVALID_ARGUMENTS'
    report=dict(scenarios=dict(counts),verified_reasons=dict(reasons),fee_matches=fee_correct,successful_tool_checks=dict(tool_counts),
                mismatches=mismatch,lookup=dict(not_found=True,malformed_rpc_error=malformed,invalid_tool_input_rejected=True),
                historical_rejections_log_matched=20,records=rows)
    write('rpc-reconciliation.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='records'}))
if __name__=='__main__': main()
