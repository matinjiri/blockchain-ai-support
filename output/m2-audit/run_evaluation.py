from audit_support import ROOT,OUT,http,write,sha
from oracle import oracle,pair,matches_result
from m2_agent.agent import Agent,MESSAGES
from m2_agent.blockchain import Blockchain
from m2_agent.execution import ToolExecutor
from m2_agent.ollama_client import Ollama
from m2_agent.response import fact_lines
from collections import Counter
from time import perf_counter
from statistics import mean,median
from threading import Thread,Event
from io import BytesIO
import csv,ctypes,json,math,subprocess

REASON_TEXT={
 'ERC20InsufficientAllowance':('Insufficient token allowance','مجوز برداشت توکن کافی نیست'),
 'ERC20InsufficientBalance':('Insufficient token balance','موجودی توکن کافی نیست'),
 'Unauthorized':('Caller lacked authorization','فراخوان مجوز لازم را نداشت'),
 'InvalidInput':('Invalid contract input','ورودی قرارداد نامعتبر بود'),
 'Error':('Explicit contract revert','بازگشت صریح اجرای قرارداد'),
 'ScenarioError':('Custom Solidity error','خطای سفارشی سالیدیتی'),
 'OUT_OF_GAS':('Execution ran out of gas','گس هنگام اجرا تمام شد'),
}
def local(path):
    with http.open('http://127.0.0.1:11434'+path,timeout=10) as response: return json.load(response)

class TimedModel(Ollama):
    def __init__(self):
        super().__init__(); original=self.opener; self.calls=[]; self.reply=None
        class Tap:
            def open(_,request,timeout):
                with original.open(request,timeout=timeout) as response: raw=response.read(131072)
                self.reply=json.loads(raw)
                return BytesIO(raw)
        self.opener=Tap()
    def chat(self,*args,**kwargs):
        start=perf_counter(); self.reply=None; error=None
        try: return super().chat(*args,**kwargs)
        except Exception as e:
            error=type(e.__cause__ or e).__name__
            raise
        finally:
            raw=self.reply or {}
            self.calls.append(dict(client_ms=(perf_counter()-start)*1000,error=error,
              timeout=error in {'TimeoutError','ReadTimeout'},
              load_ms=raw.get('load_duration',0)/1e6,eval_ms=raw.get('eval_duration',0)/1e6,
              prompt_ms=raw.get('prompt_eval_duration',0)/1e6,done_reason=raw.get('done_reason'),
              output_tokens=raw.get('eval_count'),stage=('composition' if 'numbered sentence ID' in args[0]
                else 'binding' if args[0].startswith('Select the appropriate') else 'routing')))

class Mem(ctypes.Structure):
    _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[(key,ctypes.c_ulonglong) for key in
      ('total_phys','available_phys','total_page','available_page','total_virtual','available_virtual','extended')]

def sample():
    mem=Mem(); mem.length=ctypes.sizeof(mem); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
    task=subprocess.run(['tasklist','/FO','CSV','/NH'],capture_output=True,text=True,timeout=5,check=True).stdout
    processes={}
    for cells in csv.reader(task.splitlines()):
        if len(cells)==5 and (cells[0].lower() in {'ollama.exe','ollama_llama_server.exe'} or cells[1].isdigit() and int(cells[1])==__import__('os').getpid()):
            value=int(''.join(c for c in cells[-1] if c.isdigit()) or 0)
            processes[f'{cells[0]}:{cells[1]}']=value
    gpu=subprocess.run(['nvidia-smi','--query-gpu=memory.used,memory.total','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=5,check=True)
    used,total=map(int,gpu.stdout.strip().splitlines()[0].split(','))
    return dict(available_ram_mib=mem.available_phys/2**20,total_ram_mib=mem.total_phys/2**20,
                working_sets_kib=processes,gpu_used_mib=used,gpu_total_mib=total)
def canonical(value):
    if isinstance(value,dict):return {k:canonical(v) for k,v in value.items()}
    if isinstance(value,str) and value.startswith('0x'):return value.lower()
    return value
def key(value):return json.dumps(canonical(value),sort_keys=True,ensure_ascii=False)
def measure(items):
    return None if not items else dict(n=len(items),mean=mean(items),median=median(items),
      p95=sorted(items)[max(0,math.ceil(.95*len(items))-1)],maximum=max(items))
def evaluate(model,executor,c):
    start=len(model.calls)
    try:
        response=Agent(model,executor).ask(c['question'])
    except Exception as e:
        return dict(id=c['id'],actual_action='EXCEPTION',expected_action=c['action'],exception=type(e).__name__,
          intent_correct=False,selection_correct=False,binding_correct=False,answer_correct=False,
          factual_unsupported=False,attempted=0,succeeded=0,failure_explained=False,model_calls=model.calls[start:])
    actual=response.calls; want=c['calls']
    compare=lambda first,second: Counter(map(key,first))==Counter(map(key,second))
    tool_correct=Counter(x['tool'] for x in actual)==Counter(x['tool'] for x in want)
    binding=compare([x['arguments'] for x in actual],[x['arguments'] for x in want])
    intent=('tools' if actual else response.action)==c['action']
    facts=[]
    for planned,result in zip(actual,response.results):
        try:
            good=result.execution_status=='OK' and matches_result(result,planned['tool'],planned['arguments'])
        except (KeyError,AssertionError,ValueError,TypeError):
            good=False
        facts.append(good)
    expected_lines=fact_lines(response.results,c['language']) if actual else []
    render_ok=(Counter(response.text.splitlines())==Counter(expected_lines) if actual
       else response.action in MESSAGES and response.text==MESSAGES[response.action][int(c['language']=='fa')])
    factual_unsupported=not render_ok or any(r.execution_status=='OK' and not good for r,good in zip(response.results,facts))
    reason=c.get('known_reason')
    explanation=None if reason is None else (
       REASON_TEXT[reason][int(c['language']=='fa')] in response.text and all(facts)
       and any((r.failure_reason or {}).get('name')==reason for r in response.results))
    return dict(id=c['id'],language=c['language'],expected_action=c['action'],actual_action=response.action,
      actual_calls=actual,intent_correct=intent,selection_correct=tool_correct and bool(actual),
      binding_correct=binding,answer_correct=intent and compare(actual,want) and all(facts) and render_ok,
      factual_unsupported=factual_unsupported,failure_explained=explanation,attempted=len(response.results),
      succeeded=sum(r.execution_status=='OK' for r in response.results),
      latency_ms=response.duration_ms,fallback=response.fallback,tool_ms=[r.duration_ms for r in response.results],
      response=response.text,results=[r.model_dump(mode='json') for r in response.results],model_calls=model.calls[start:])
def summarize(rows):
    tool=[x for x in rows if x['expected_action']=='tools']
    clar=[x for x in rows if x['expected_action'] in {'hash','address','token','block','identifier','intent'}]
    model=[c for x in rows for c in x['model_calls']]
    return dict(requests=len(rows),intent=[sum(x['intent_correct'] for x in rows),len(rows)],
       selection=[sum(x['selection_correct'] for x in tool),len(tool)],
       binding=[sum(x['binding_correct'] for x in tool),len(tool)],
       clarification=[sum(x['intent_correct'] for x in clar),len(clar)],
       tool_execution=[sum(x['succeeded'] for x in rows),sum(x['attempted'] for x in rows)],
       end_to_end=[sum(x['answer_correct'] for x in rows),len(rows)],
       unsupported=[sum(x['factual_unsupported'] for x in rows),len(rows)],
       explained=[sum(x['failure_explained'] is True for x in rows),sum(x.get('failure_explained') is not None for x in rows)] if any(x.get('failure_explained') is not None for x in rows) else None,
       fallback=[sum(x.get('fallback',False) for x in rows),sum(x['attempted']>0 for x in rows)],
       invalid_routing_outputs=[sum(x['actual_action']=='invalid' and x['expected_action']!='invalid' for x in rows),len(rows)],
       timeouts=[sum(x['timeout'] for x in model),len(model)],model_errors=[sum(x['error'] is not None for x in model),len(model)],
       response_ms=measure([x['latency_ms'] for x in rows if 'latency_ms' in x]),
       model_wall_ms=measure([c['client_ms'] for c in model]),
       model_generation_ms=measure([c['eval_ms'] for c in model if c['output_tokens'] is not None]),
       model_prompt_ms=measure([c['prompt_ms'] for c in model if c['output_tokens'] is not None]),
       tool_ms=measure([ms for x in rows for ms in x.get('tool_ms',[])]))
def main():
    frozen=(OUT/'evaluation_dataset.json')
    dataset=json.loads(frozen.read_bytes())
    model=TimedModel(); exe=ToolExecutor(Blockchain())
    resident=local('/api/ps')
    measurements=[]; end=Event()
    def poll():
        while not end.is_set():
            try: measurements.append(sample())
            except (OSError,ValueError,subprocess.SubprocessError) as e: measurements.append({'error':str(e)})
            end.wait(1.5)
    worker=Thread(target=poll,daemon=True);worker.start()
    try:
        results={}
        for title,cases in [('held_out',dataset['held_out']),('failure_end_to_end',dataset['failure_end_to_end'])]:
            rows=[]
            for c in cases:
                row=evaluate(model,exe,c); rows.append(row)
                print(title,c['id'],row['actual_action'],row['selection_correct'],row['binding_correct'],row['answer_correct'],row['factual_unsupported'],flush=True)
            results[title]=dict(summary=summarize(rows),records=rows)
            write('evaluation_progress.json',results)
        stability=[]
        for c in dataset['held_out']:
            if c['id'] not in dataset['stability_ids']:continue
            runs=[evaluate(model,exe,c) for _ in range(3)]
            same=lambda field:len({key(r.get(field)) for r in runs})==1
            stability.append(dict(id=c['id'],same_decision=same('actual_action') and same('actual_calls'),
                                  same_text=same('response'),runs=runs))
        results['stability']=stability
        write('evaluation_results.json',dict(dataset_sha256=sha(frozen),**results))
        print(json.dumps({k:v['summary'] for k,v in results.items() if k!='stability'}))
    finally:
        end.set();worker.join(timeout=8)
        write('performance-raw.json',dict(initial_model_residency=resident,first_call=model.calls[0] if model.calls else None,
             last_model_residency=local('/api/ps'),samples=measurements))
if __name__=='__main__':main()

