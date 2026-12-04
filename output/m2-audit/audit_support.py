import hashlib,json,sys
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
http=build_opener(ProxyHandler({})); seq=0
READ={'eth_chainId','web3_clientVersion','eth_blockNumber','eth_getBlockByNumber','eth_getBlockByHash','eth_getTransactionByHash','eth_getTransactionReceipt','eth_getBalance','eth_call','debug_traceTransaction'}
class WireError(Exception): pass
def rpc(method,*params,permit_rpc_error=False):
    global seq
    assert method in READ
    seq+=1
    with http.open(Request('http://127.0.0.1:8545',json.dumps(dict(jsonrpc='2.0',id=seq,method=method,params=params)).encode(),{'Content-Type':'application/json'}),timeout=10) as response:
        data=json.load(response)
    assert data.get('id')==seq and data.get('jsonrpc')=='2.0'
    if 'error' in data and not permit_rpc_error: raise WireError(data['error'])
    return data if permit_rpc_error else data['result']
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def snapshot():
    height=int(rpc('eth_blockNumber'),16)
    blocks=[rpc('eth_getBlockByNumber',hex(n),False) for n in range(height+1)]
    files=[p for d in ['m2_agent','m2_tests','scripts','contracts','test','docs','artifacts','output/m1-remediation','output/m2'] for p in (ROOT/d).rglob('*') if p.is_file() and not {'workspace','__pycache__'}.intersection(p.parts)]
    files+=list(Path('D:/AI-Agent-Test').glob('*.*'))
    files+=[ROOT/n for n in ['README.md','AGENTS.md','hardhat.config.ts','package-lock.json','package.json','requirements-m2.txt','.gitignore','output/m1-dataset.json']]
    return dict(chain_id=int(rpc('eth_chainId'),16),height=height,client=rpc('web3_clientVersion'),
        block_hashes=[b['hash'] for b in blocks],mined_hashes=[h for b in blocks for h in b['transactions']],
        pending_hashes=rpc('eth_getBlockByNumber','pending',False)['transactions'],
        sha256={str(p):sha(p) for p in sorted(set(files))})
if __name__=='__main__':
    label=sys.argv[1]; state=snapshot()
    if label=='before':
        write('state-before.json',state)
    elif label=='after':
        before=json.loads((OUT/'state-before.json').read_bytes())
        write('state_preservation.json',dict(unchanged=before==state,before=before,after=state))
        assert before==state
    print(state['chain_id'],state['height'],len(state['mined_hashes']),len(state['pending_hashes']),len(state['sha256']))
