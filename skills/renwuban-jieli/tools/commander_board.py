#!/usr/bin/env python3
# 任务板领单工具（租约 + 心跳 + 接力）。不执行任何业务、不建定时任务、不碰凭据。
# 用法见同目录上一级的「安装说明.md」。常用：
#   python commander_board.py --repo . pull
#   python commander_board.py --repo . claim     --task 单号 --owner Win [--ttl 7200] --step "第一步" --next "下一步"
#   python commander_board.py --repo . progress  --task 单号 --owner Win --token 令牌 --step "做到哪"
#   python commander_board.py --repo . complete  --task 单号 --owner Win --token 令牌 --step "结果" [--result blocked]
#   python commander_board.py --repo . takeover  --task 单号 --owner Mac [--ordered "老板原话"]
# 任务板文件：任务板分支上的 指挥中心/任务板.md；租约状态：指挥中心/领单/<单号>.json
"""GitHub-CAS task leases. No business execution, scheduler, credential changes."""
import argparse,copy,datetime as dt,hashlib,json,os,pathlib,re,shlex,shutil,subprocess,sys,tempfile,time,uuid

BOARD='指挥中心/任务板.md'
TTL=1800  # default lease length; legacy leases without a ttl field keep this
MAX_TTL=7200  # 2026-12-08 owner: long role work may hold a 2-hour lease
class Refused(RuntimeError):pass
def lease_ttl(state):return int((state or {}).get('ttl',TTL))
def check_ttl(value):
 if value is None:return None
 value=int(value)
 if not TTL<=value<=MAX_TTL:raise Refused(f'TTL must be between {TTL} and {MAX_TTL} seconds')
 return value
def check_order(text):
 text=(text or '').strip()
 if not text:return ''
 if len(text)>200 or any(c in text for c in '|\r\n<>'):raise Refused('Owner order note must be one plain line under 200 chars')
 return text
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def parsed(t):
 d=dt.datetime.fromisoformat(t)
 if d.tzinfo is None:raise Refused('Timezone required')
 return d
def age(state,now):
 value=(parsed(now)-parsed(state['heartbeat_at'])).total_seconds()
 if value < -300:raise Refused('Clock is ahead by over 5 minutes; do not act')
 return value
def safe_task(task):
 if not re.fullmatch(r'[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*',task):raise Refused('Invalid task ID')
 return task
def safe_path(value):
 p=pathlib.PurePosixPath(value)
 if not value or '\\' in value or p.is_absolute() or any(s in ('..','.git') for s in p.parts):raise Refused('Unsafe artifact path')
 if p.parts[0] not in ('指挥中心','回执','稿件','产物'):raise Refused('Artifact must be in approved artifact directories')
 if p.suffix.lower() in ('.key','.pem','.p12','.pfx','.db','.sqlite','.sqlite3') or p.name=='.env':raise Refused('Credential/database artifact forbidden')
 return p.as_posix()
def token_check(state,owner,token,now):
 if not state or state['status']!='active':raise Refused('No active lease')
 if state['owner']!=owner or not token or state['token']!=token:raise Refused('Lease changed; stop task writes, upload recovery artifacts only')
 if age(state,now)>lease_ttl(state):raise Refused('Lease expired; explicit takeover required even when resuming on the same machine')
def transition(old,action,owner,token,now,event,step='',artifacts=(),next_step='',result='done',ttl=None,ordered=''):
 state=copy.deepcopy(old);ttl=check_ttl(ttl);ordered=check_order(ordered)
 if ordered and action!='takeover':raise Refused('Owner order note only applies to takeover')
 if action in ('claim','takeover'):
  if action=='claim' and state is not None:raise Refused('Already has lease history; do not silently reclaim')
  if action=='takeover':
   if not state:raise Refused('Takeover requires an existing lease; use claim for a new task')
   if state['status']!='active':raise Refused('Task lease is '+state['status']+' (closed); takeover refused - reopen or use a new task ID')
   held=age(state,now)
   if held<=lease_ttl(state) and not ordered:raise Refused(f'Takeover requires heartbeat strictly older than {lease_ttl(state)//60} minutes (now {int(held//60)} minutes), unless the owner directly ordered it (--ordered)')
  state={'schema':1,'owner':owner,'token':str(uuid.uuid4()),'epoch':1 if old is None else old['epoch']+1,'status':'active','started_at':now,'heartbeat_at':now,'step':step or (old or {}).get('step','已领单'),'artifacts':list(dict.fromkeys(list((old or {}).get('artifacts',[]))+list(artifacts))),'next':next_step or (old or {}).get('next',''),'last_event':event,'ttl':ttl or lease_ttl(old)}
  if old:state['previous_owner']=old['owner']
  if ordered:state['owner_order']=ordered
 else:
  token_check(state,owner,token,now)
  state.update(heartbeat_at=now,last_event=event)
  if ttl:state['ttl']=ttl
  if step:state['step']=step
  if next_step:state['next']=next_step
  state['artifacts']=list(dict.fromkeys(state.get('artifacts',[])+list(artifacts)))
  if action=='complete':state['status']=result
 return state
def update_row(board,task,state,action,now):
 lines=board.splitlines(keepends=True)
 pattern=re.compile(r'^\|\s*'+re.escape(task)+r'\s*\|')
 indexes=[i for i,line in enumerate(lines) if pattern.match(line)]
 if len(indexes)!=1:raise Refused('Task row must exist exactly once: '+task)
 label={'claim':'执行中','takeover':'接力','heartbeat':'心跳','progress':'进度','complete':'已完成' if state['status']=='done' else '受阻'}[action]
 # Clear only our previous live-state badge. All previous human receipts remain.
 i=indexes[0];line=re.sub(r'<span data-sync1="lease">.*?</span>','',lines[i])
 badge=f'<span data-sync1="lease">{state["status"]}／{state["owner"]}／epoch {state["epoch"]}／心跳 {now}</span>'
 detail=f'{label}｜{state["owner"]}｜开始 {state["started_at"]}｜心跳 {now}；步骤：{state["step"]}'
 if action=='takeover' and state.get('owner_order'):detail+='；老板直接指令接手：'+state['owner_order']
 if state.get('next'):detail+='；下一步：'+state['next']
 if state.get('artifacts'):detail+='；产物：'+'、'.join(state['artifacts'])
 detail=detail.replace('|','｜').replace('\r',' ').replace('\n',' ').replace('<','&lt;').replace('>','&gt;')
 at=line.rfind('|')
 if at<1:raise Refused('Malformed board row')
 lines[i]=line[:at].rstrip()+f'<br>{badge}<br>{now} {detail} '+line[at:]
 return ''.join(lines)

class GitBoard:
 def __init__(self,repo,git='git',remote='origin',branch='commander-sync',ssh_key=None,retries=3):
  self.repo=str(repo);self.git=git;self.remote=remote;self.branch=branch;self.retries=retries
  self.env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never')
  if ssh_key:
   ssh='C:/Windows/System32/OpenSSH/ssh.exe' if os.name=='nt' else 'ssh'
   self.env['GIT_SSH_COMMAND']=shlex.join([ssh,'-i',str(ssh_key).replace('\\','/'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=15'])
 def g(self,*args,data=None,env=None,check=True):
  p=subprocess.run([self.git,'-C',self.repo,*args],input=data,capture_output=True,env=env or self.env,timeout=55)
  if check and p.returncode:raise Refused('git '+args[0]+': '+p.stderr.decode('utf-8','replace').strip())
  return p
 def latest(self):
  self.g('fetch','--no-tags','--no-write-fetch-head',self.remote,'refs/heads/'+self.branch)
  # Resolve via ls-remote then fetch that exact commit; don't use shared FETCH_HEAD.
  out=self.g('ls-remote',self.remote,'refs/heads/'+self.branch).stdout.decode().split()
  if len(out)!=2:raise Refused('Remote branch unavailable')
  sha=out[0];self.g('fetch','--no-tags','--no-write-fetch-head',self.remote,sha)
  return sha
 def read(self,commit,path):
  p=self.g('show',commit+':'+path,check=False)
  return None if p.returncode else p.stdout
 def state(self,commit,task):
  b=self.read(commit,'指挥中心/领单/'+task+'.json')
  return json.loads(b.decode('utf-8-sig')) if b else None
 def commit(self,parent,files,message):
  with tempfile.TemporaryDirectory(prefix='commander-index-') as folder:
   env=dict(self.env,GIT_INDEX_FILE=str(pathlib.Path(folder)/'index'))
   self.g('read-tree',parent,env=env)
   for path,b in files.items():
    blob=self.g('hash-object','-w','--stdin',data=b,env=env).stdout.decode().strip()
    self.g('update-index','--add','--cacheinfo','100644',blob,path,env=env)
   tree=self.g('write-tree',env=env).stdout.decode().strip()
   return self.g('commit-tree',tree,'-p',parent,data=message.encode(),env=env).stdout.decode().strip()
 def transact(self,task,action,owner,token=None,step='',next_step='',artifacts=None,result='done',event=None,ttl=None,ordered=''):
  safe_task(task);event=event or str(uuid.uuid4())
  if not re.fullmatch(r'[A-Za-z0-9-]{1,100}',event):raise Refused('Invalid event ID')
  event_path='指挥中心/事件/'+task+'/'+event+'.json'
  prepared={}
  for dest,src in (artifacts or {}).items():
   dest=safe_path(dest);b=pathlib.Path(src).read_bytes()
   if len(b)>10*1024*1024:raise Refused('File exceeds 10MiB; use approved Releases/netdisk and link')
   prepared[dest]=b
  for attempt in range(self.retries):
   parent=self.latest()
   previous=self.read(parent,event_path)
   if previous:
    out=json.loads(previous);state=self.state(parent,task)
    if out['owner']!=owner or out['action']!=action or out.get('step','')!=step:raise Refused('Event ID reused for a different operation')
    if out.get('artifacts',{})!={d:hashlib.sha256(b).hexdigest() for d,b in prepared.items()}:raise Refused('Event artifact payload changed')
    if action!='upload':
     if not state or state['owner']!=owner or state['epoch']!=out['epoch']:raise Refused('Idempotent event was superseded; stop task actions')
     if action not in ('claim','takeover') and state['token']!=token:raise Refused('Idempotent lease token no longer matches')
     if action!='complete':token_check(state,owner,state['token'],stamp())
    return {'ok':True,'idempotent':True,'commit':parent,'event':out,'state':state}
   now=stamp();old=self.state(parent,task);files={}
   board=self.read(parent,BOARD)
   if not board:raise Refused('Authoritative board missing')
   if action=='upload':
    # A former owner may upload only new namespaced files; never edit task/lease.
    if not old or not prepared:raise Refused('Recovery upload requires lease history and artifacts')
    if any(not d.startswith('指挥中心/恢复产物/'+task+'/'+owner+'/'+event+'/') for d in prepared):raise Refused('Recovery upload must be namespaced by task/owner/event')
    new=old
   else:
    new=transition(old,action,owner,token,now,event,step,prepared.keys(),next_step,result,ttl,ordered)
    new['task']=task
    files[BOARD]=update_row(board.decode('utf-8-sig'),task,new,action,now).encode()
    files['指挥中心/领单/'+task+'.json']=(json.dumps(new,ensure_ascii=False,indent=2)+'\n').encode()
   for dest,b in prepared.items():
    existing=self.read(parent,dest)
    if existing is not None and existing!=b:raise Refused('Artifact already exists with different content; use a new versioned path: '+dest)
    files[dest]=b
   record={'schema':1,'id':event,'task':task,'action':action,'owner':owner,'at':now,'epoch':new['epoch'],'step':step,'artifacts':{d:hashlib.sha256(b).hexdigest() for d,b in prepared.items()}}
   if ordered:record['owner_order']=ordered
   if ttl:record['ttl']=ttl
   files[event_path]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
   commit=self.commit(parent,files,'commander '+action+' '+task+' '+owner+' '+event+'\n')
   try:push=self.g('push',self.remote,commit+':refs/heads/'+self.branch,check=False)
   except subprocess.TimeoutExpired:push=None
   try:
    current=self.latest();seen=self.read(current,event_path)
   except (Refused,subprocess.TimeoutExpired) as e:raise Refused('Push outcome uncertain; stop task actions. Reuse event ID '+event+' after connectivity recovers') from e
   if seen:
    current_state=self.state(current,task)
    if action!='upload' and (not current_state or current_state.get('token')!=new['token']):raise Refused('Commit landed but lease already superseded; stop')
    return {'ok':True,'commit':commit,'observed_head':current,'event':record,'state':current_state}
   if push is not None and push.returncode==0:raise Refused('Push returned success but event absent; stop')
   # Includes non-fast-forward and transient failure: fresh state is revalidated.
   if attempt+1<self.retries:time.sleep(min(2**attempt,4))
  raise Refused('Push failed after bounded retries; retain local artifact and event ID '+event)
 def inspect(self,task=None,owner=None,token=None):
  commit=self.latest();board=self.read(commit,BOARD)
  if not board:raise Refused('Authoritative board missing')
  state=self.state(commit,task) if task else None
  if owner:token_check(state,owner,token,stamp())
  return {'ok':True,'commit':commit,'board':board.decode('utf-8-sig'),'state':state}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--repo',required=True);p.add_argument('--git',default=shutil.which('git') or 'git');p.add_argument('--remote',default='origin');p.add_argument('--ssh-key')
 p.add_argument('action',choices=['pull','check','claim','takeover','heartbeat','progress','complete','upload'])
 p.add_argument('--task');p.add_argument('--owner',choices=['Mac','Win']);p.add_argument('--token');p.add_argument('--step',default='');p.add_argument('--next',default='');p.add_argument('--result',choices=['done','blocked'],default='done');p.add_argument('--event-id');p.add_argument('--ttl',type=int,help='lease seconds, 1800-7200; long role work uses 7200');p.add_argument('--ordered',default='',help='takeover only: owner directly ordered this handoff (quote the order); skips the age wait');p.add_argument('--artifact',action='append',default=[],metavar='DEST=SOURCE')
 a=p.parse_args();client=GitBoard(a.repo,a.git,a.remote,ssh_key=a.ssh_key)
 try:
  if a.action=='pull':out=client.inspect()
  elif a.action=='check':
   if not a.task or not a.owner:raise Refused('Task and owner required')
   out=client.inspect(safe_task(a.task),a.owner,a.token)
  else:
   if not a.task or not a.owner:raise Refused('Task and owner required')
   files={}
   for value in a.artifact:
    if '=' not in value:raise Refused('Artifact must be DEST=SOURCE')
    dest,src=value.split('=',1)
    if dest in files:raise Refused('Duplicate artifact destination')
    files[dest]=src
   out=client.transact(a.task,a.action,a.owner,a.token,a.step,a.next,files,a.result,a.event_id,a.ttl,a.ordered)
  print(json.dumps(out,ensure_ascii=False,indent=2))
 except (Refused,subprocess.TimeoutExpired,OSError,ValueError) as e:
  print(json.dumps({'ok':False,'error':str(e)},ensure_ascii=False),file=sys.stderr);return 2
 return 0
if __name__=='__main__':sys.exit(main())
