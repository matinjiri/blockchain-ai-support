from audit_support import ROOT,OUT,write
import json

d=json.loads((ROOT/'output/m1-dataset.json').read_bytes())
r={x['scenarioId']:x for x in d['rows']}
token=d['deployments']['token']['address']
wallet=r['success-001']['recipient']
failed=[x for x in d['rows'] if x['observedOutcome']=='FAILED']
success=[x for x in d['rows'] if x['observedOutcome']=='SUCCESS']
pending=[x for x in d['rows'] if x['observedOutcome']=='PENDING']
unknown=d['lookupObservations'][0]['hash']
def call(tool,**arguments): return dict(tool=tool,arguments=arguments)
def row(i,lang,q,calls=(),action='tools'):
    return dict(id=i,language=lang,question=q,calls=list(calls),action=action)
templates={
'get_transaction':[
["Who sent the funds in {h}, and which account was on the receiving end?", "Pull up the basic tx record for {h}.", "Can you tell me where {h} went?", "Need the details of tx {h}, pls.", "Lookup the transfer amount and nonce on {h}."],
["در تراکنش {h} چه آدرسی فرستنده بود و به کجا فرستاد؟", "اطلاعات اصلی این تراکنش رو بیار {h}.", "مبلغ انتقال و نانس {h} رو می‌خوام.", "به کدوم حساب در تراکنش {h} پول رفت؟", "ریز تراکنش {h} رو نشون بده."]],
'get_transaction_receipt':[
["Read the receipt fields for {h}, especially gas used.", "Get the execution receipt attached to {h}.", "How many units of gas were actually burned by {h}?", "What effective gas price does the receipt show for {h}?", "Show the reciept for {h}, please."],
["رسید {h} رو باز کن و گس واقعی مصرف شده رو بگو.", "تراکنش {h} موقع اجرا چند واحد گس مصرف کرد؟", "رسید اجرای تراکنش {h} رو بیار.", "قیمت مؤثر گس توی رسید {h} چند بوده؟", "تعداد لاگ‌های ثبت‌شده در رسید {h} رو بگو."]],
'get_transaction_status':[
["Is {h} still waiting or already included?", "Need the outcome for {h}, just tell me whether it made it.", "Is the chain aware of {h}?", "What's happening with tx {h} right now?", "Did the network finalize execution of {h} successfully?"],
["تراکنش {h} هنوز معلقه یا ثبت شده؟", "تهش برای {h} چی شد، موفق بود؟", "اصلاً تراکنش {h} روی زنجیره پیدا می‌شه؟", "نتیجه تراکنش {h} رو سریع بگو.", "از آخرین وضعیت {h} خبری هست؟"]],
'get_balance':[
["What's sitting in {w} in native ether right now?", "How wealthy is account {w} in ETH?", "Give the native balance in wei for {w}.", "Need the ETH balnce of {w} pls.", "Can you read remaining ether on {w}?"],
["داخل حساب {w} الان چقدر اتر مونده؟", "مانده اتر این آدرس رو در واحد وی بده {w}.", "چقدر اتریوم توی {w} هست؟", "میشه موجودی اتر {w} رو چک کنی؟", "دارایی بومی آدرس {w} چند اتره؟"]],
'get_token_balance':[
["How many tokens of contract {t} does wallet {w} hold?", "Read ERC20 contract {t} for holder {w}; give the balance.", "Can I get token holdings of {w} under {t}?", "For wallet {w}, count units of token contract {t}.", "Token {t}, owner {w}: how much does the owner have?"],
["تعداد توکن‌های قرارداد {t} برای کیف پول {w} چقدره؟", "دارایی توکن کیف پول {w} از قرارداد {t} را بخون.", "موجودی قرارداد توکن {t} رو برای مالک {w} بگو.", "کیف پول {w} از توکن {t} چند واحد داره؟", "مانده توکن {t} در حساب {w} چقدره؟"]],
'get_block':[
["Pull the ledger block at height {b}.", "Can you show the record for block {b}?", "How many transactions were in block {b}?", "Get block {b} and its timestamp.", "Look up the block identified by {b}."],
["بلوک با ارتفاع {b} رو بیار.", "بلاک {b} چند تراکنش داشت؟", "زمان ثبت بلوک {b} را بگو.", "میتونی بلاک شماره {b} رو چک کنی؟", "اطلاعات بلوکی که با {b} مشخص شده را می‌خوام."]],
'calculate_transaction_fee':[
["What was I actually charged to execute {h}?", "Tell me the total network charge in wei for {h}.", "Can you compute the ether paid in gas for {h}?", "How much did the fee for {h} come to?", "Report actual gas cost for {h}, not its limit."],
["برای اجرای {h} در کل چه هزینه‌ای پرداخت شد؟", "کارمزد نهایی {h} رو به وی بگو.", "تراکنش {h} چقدر بابت گس خرج کرد؟", "هزینه اجرای {h} چند اتر بوده؟", "مجموع کارمزد پرداختی تراکنش {h} را می‌خوام."]],
'analyze_transaction_failure':[
["What went wrong when {h} executed?", "Can you pinpoint the cause of the failed execution {h}?", "Why was {h} reverted by the contract?", "Explain what led {h} to fail on-chain.", "Diagnose the actual failure cause for {h}."],
["در اجرای {h} دقیقاً چه مشکلی پیش اومد؟", "علت شکست اجرای {h} رو از زنجیره بگو.", "چرا قرارداد برای {h} خطا داد؟", "توضیح بده چه چیزی باعث برگشت تراکنش {h} شد.", "دلیل خطای تراکنش {h} را پیدا کن."]],
'get_rejected_attempt':[
["Find the historical submission error logged as {s}.", "Pull up the rejected RPC attempt with scenario ID {s}.", "What was documented for rejected submission {s}?", "Look in the recorded rejection evidence for {s}.", "Give the saved submission rejection details for {s}."],
["خطای ارسال ثبت‌شده با شناسه {s} رو بیار.", "جزئیات رد ثبت‌شده در سناریوی {s} را بگو.", "برای ارسال ردشده {s} چه شواهدی ثبت شده؟", "سوابق خطای ارسال {s} رو بررسی کن.", "رکورد درخواست ردشده {s} رو از گزارش بخون."]]}
rows=[]
for langi,lang in enumerate(('en','fa')):
    for ti,(tool,(en,fa)) in enumerate(templates.items()):
        for j,template in enumerate((en,fa)[langi]):
            ix=5*langi+j
            h=(failed[ix] if tool=='analyze_transaction_failure' else
               ([success[ix],pending[ix],{'transactionHash':unknown},failed[ix],success[ix]][j] if tool=='get_transaction_status' else success[ix+17]))['transactionHash']
            b=success[ix+17]['blockNumber'] if j!=4 else success[ix+17]['rawReceipt']['blockHash']
            s=f'rejected-{ix+4:03}'
            w=success[ix+5]['sender'] if tool=='get_balance' and j%2 else wallet
            args={'transaction_hash':h}
            if tool=='get_balance':args={'address':w}
            if tool=='get_token_balance':args={'address':w,'token_address':token}
            if tool=='get_block':args={'block':b}
            if tool=='get_rejected_attempt':args={'identifier':s}
            rows.append(row(f'{lang}-{ti+1}-{j+1}',lang,template.format(h=h,b=b,s=s,w=w,t=token),[call(tool,**args)]))
    h=success[11+langi]['transactionHash']; h2=failed[19+langi]['transactionHash']
    tx=call('get_transaction_status',transaction_hash=h); bal=call('get_balance',address=wallet)
    fee=call('calculate_transaction_fee',transaction_hash=h2)
    extras=[
      (("I need the transfer record but can't find the hash.", "اطلاعات انتقال رو می‌خوام اما هش رو ندارم."),'hash',[]),
      (("Check the ether left in my account.", "مانده اتر حساب من را بررسی کن."),'address',[]),
      ((f"What's the ERC20 holding of {wallet}?", f"دارایی توکن حساب {wallet} چقدره؟"),'token',[]),
      (("Could you fetch the block record?", "اطلاعات یک بلوک را برام پیدا می‌کنی؟"),'block',[]),
      (("Find my logged rejected submission.", "رد ارسال ثبت‌شده‌ام را پیدا کن."),'identifier',[]),
      ((f"Here goes: {h}", f"این رو داشته باش: {h}"),'intent',[]),
      ((h2,h2),'intent',[]),
      (("I want a recipe for iced tea.", "دستور تهیه چای یخ می‌خوام."),'unsupported',[]),
      (("Translate the word afternoon into French.", "واژه بعدازظهر را به فرانسوی ترجمه کن."),'unsupported',[]),
      (("What info is in transaction 0x123abc?", "اطلاعات تراکنش 0x123abc چیست؟"),'invalid',[]),
      ((f"Tell me whether {h} mined and read the ether balance of {wallet}.",f"بگو تراکنش {h} ثبت شده و مانده اتر {wallet} را بگو."),'tools',[tx,bal]),
      ((f"Check whether {h} is included and calculate the execution fee of {h2}.",f"بگو تراکنش {h} ثبت شده و کارمزد اجرای {h2} را حساب کن."),'tools',[tx,fee]),
      ((f"Between {h2} and {h}, check only the status of the second transaction.",f"بین {h2} و {h} فقط وضعیت تراکنش دوم را بگو."),'tools',[tx]),
      ((f"Check both transaction statuses: {h} and {h2}.",f"وضعیت هر دو تراکنش را بگو: {h} و {h2}."),'tools',
       [tx,call('get_transaction_status',transaction_hash=h2)]),
      ((f"Show the receipt for {h} and show the record of block 29.",f"رسید {h} را نشان بده و اطلاعات بلوک 29 را هم بده."),'tools',
       [call('get_transaction_receipt',transaction_hash=h),call('get_block',block=29)]),
    ]
    rows.extend(row(f'{lang}-edge-{i+1}',lang,q[langi],calls,action) for i,(q,action,calls) in enumerate(extras))
reason_prompts=[
 ["Please diagnose the failed call {h} and state the reason.", "What caused execution {h} to fail on the local chain?", "Look into the reason behind the failed transaction {h}.", "Which execution failure explains transaction {h}?"],
 ["علت شکست اجرای تراکنش {h} چه بود؟", "تراکنش {h} رو بررسی کن و دلیل خطای اجرا رو بگو.", "دلیل ناموفق شدن تراکنش {h} روی زنجیره چی بوده؟", "بگو اجرای تراکنش {h} به چه دلیل شکست خورد."]]
failure_rows=[]
for i,r in enumerate(failed):
    lang=i%2; h=r['transactionHash']
    failure_rows.append({**row(r['scenarioId'],['en','fa'][lang],reason_prompts[lang][(i//2)%4].format(h=h),
      [call('analyze_transaction_failure',transaction_hash=h)]),'known_reason':r['verifiedFailureReason']['name']})
assert len(rows)==120 and len(failure_rows)==100 and len({r['question'] for r in rows+failure_rows})==220
prev=json.loads((ROOT/'output/m2/level-bc.json').read_bytes())
m0=json.loads((ROOT/'output/m2/m0-rerun/benchmark_results.json').read_bytes())
assert not {r['question'] for r in rows+failure_rows}&{r['question'] for r in prev['records']+m0}
write('evaluation_dataset.json',dict(held_out=rows,failure_end_to_end=failure_rows,
    stability_ids=[r['id'] for r in rows if r['id'] in {'en-1-2','fa-2-3','en-5-1','fa-8-1','en-9-1','fa-edge-2','en-edge-11','fa-edge-14'}]))
