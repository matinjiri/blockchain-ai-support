from audit_support import OUT,write
from unittest.mock import patch
from m2_agent.blockchain import Blockchain
from m2_agent.errors import AgentError
from m2_agent.execution import ToolExecutor

H='0x'+'12'*32
stages=[]
for failure in ['eth_getTransactionByHash','eth_getTransactionReceipt']:
    issued=[]
    def intercepted(method,*args):
        issued.append(method)
        if method==failure: raise AgentError('RPC_TRANSPORT',method+': simulated timeout')
        return '0x7a69' if method=='eth_chainId' else None
    chain=Blockchain()
    with patch.object(chain,'read',side_effect=intercepted):
        result=ToolExecutor(chain).execute('get_transaction_status',dict(transaction_hash=H))
    expected=['eth_chainId','eth_getTransactionByHash']+(['eth_getTransactionReceipt'] if failure.endswith('Receipt') else [])
    stages.append(dict(failed_method=failure,issued=issued,evidence=result.model_dump(mode='json'),
                        passed=issued==expected and result.transaction_status=='RPC_ERROR'
                        and result.error_code=='RPC_TRANSPORT' and failure in result.error_details))
write('lookup-stage-timeouts.json',stages)
assert all(row['passed'] for row in stages)
print('2/2 lookup timeout stage checks passed. Transport was intercepted.')
