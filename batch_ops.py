"""Batch administration: parse and validate all requests before any disk write."""
import os, json, re, copy
OPS={'merge','delete','edit','hide','unhide','split','edit_source','delete_source','add','smart'}
CN={'合并':'merge','删除':'delete','修改':'edit','编辑':'edit','隐藏':'hide','恢复':'unhide','拆分':'split','编辑来源':'edit_source','删除来源':'delete_source','新增':'add','智能新增':'smart'}
FIELDS={'标题':'title','主办单位':'org','级别':'level','类别':'category','发布日期':'published','截止日期':'deadline','链接':'url','原文链接':'url','通知全文':'notice_text'}
ALLOWED=set(FIELDS.values())
MULTI={'delete','hide','unhide','edit'}
def parse(text):
 text=text.strip()
 if not text: raise ValueError('请在 notice_text 粘贴批量指令')
 if text.startswith(('[','{')):
  payload=json.loads(text)
  if isinstance(payload,list): return None,payload
  if not isinstance(payload,dict) or set(payload)-{'version','operations'}: raise ValueError('批量 JSON 格式错误')
  return payload.get('version'),payload.get('operations')
 # Recognize labeled Chinese commands even if the browser flattens newlines.
 labels=sorted([*CN,*FIELDS],key=len,reverse=True)
 rx=re.compile(r'(?:^|[\s；;])('+ '|'.join(map(re.escape,labels))+r')\s*[:：]')
 matches=list(rx.finditer(text))
 if not matches or text[:matches[0].start()].strip(): raise ValueError('无法识别中文批量指令')
 commands=[]
 for i,m in enumerate(matches):
  label=m[1]; val=text[m.end():matches[i+1].start() if i+1<len(matches) else len(text)].strip(' \r\n;；')
  if label in CN: commands.append({'op':CN[label],'ids':val})
  else:
   if not commands: raise ValueError('字段前缺少操作')
   f=FIELDS[label]
   if f in commands[-1]: raise ValueError('同一操作重复字段: '+label)
   commands[-1][f]=val
 return None,commands

def normalize(commands):
 if not isinstance(commands,list) or not commands or len(commands)>200: raise ValueError('批量操作数量必须在1至200组之间')
 out=[]
 for i,c in enumerate(commands,1):
  if not isinstance(c,dict) or set(c)-({'op','ids'}|ALLOWED): raise ValueError(f'第{i}组字段不合法')
  op=c.get('op'); ids=c.get('ids',[])
  if op not in OPS: raise ValueError(f'第{i}组操作类型错误')
  if isinstance(ids,str): ids=[x for x in re.split(r'[,，、;；\s]+',ids.strip()) if x]
  if not isinstance(ids,list) or any(not isinstance(x,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',x) for x in ids): raise ValueError(f'第{i}组编号格式错误')
  if len(ids)!=len(set(ids)): raise ValueError(f'第{i}组存在重复编号')
  fields={k:v for k,v in c.items() if k in ALLOWED}
  if any(not isinstance(v,str) for v in fields.values()): raise ValueError(f'第{i}组字段必须为文本')
  fields={k:v.strip() for k,v in fields.items() if v.strip()}
  allowed={'edit':ALLOWED-{'notice_text'},'merge':ALLOWED-{'url','notice_text'},'split':ALLOWED-{'notice_text'},'edit_source':ALLOWED-{'notice_text'},'delete_source':{'url'},'add':ALLOWED-{'notice_text'},'smart':ALLOWED}.get(op,set())
  if set(fields)-allowed: raise ValueError(f'第{i}组有不适用字段')
  if op in {'add','smart'}:
   if ids: raise ValueError(f'第{i}组新增不应填写编号')
   if not fields.get('url') or (op=='smart' and not fields.get('notice_text')): raise ValueError(f'第{i}组缺少链接或通知全文')
   out.append((op,'',fields)); continue
  if not ids: raise ValueError(f'第{i}组缺少编号')
  if op=='merge' and len(ids)<2: raise ValueError(f'第{i}组合并至少需要两个编号')
  if op in {'split','edit_source','delete_source'} and (len(ids)!=1 or not fields.get('url')): raise ValueError(f'第{i}组需要一个编号和来源链接')
  if op=='edit' and not fields: raise ValueError(f'第{i}组未填写修改字段')
  if op=='edit_source' and set(fields)=={'url'}: raise ValueError(f'第{i}组未填写修改字段')
  if op in MULTI: out.extend((op,x,fields) for x in ids)
  else: out.append((op,','.join(ids),fields))
 if len(out)>500: raise ValueError('一次最多执行500个单项操作')
 return out

def run(data,rows,execute,stamp):
 version,commands=parse(os.environ.get('NOTICE_TEXT',''))
 if version is not None and version!=data.get('dataVersion',''): raise ValueError('数据版本已变化，请刷新管理页面重新生成指令')
 tasks=normalize(commands)
 backup=copy.deepcopy(data); backup.pop('batchBackups',None); backup.pop('cleanupBackups',None)
 envkeys=['ITEM_ID','NOTICE_TEXT']+['FIELD_'+x.upper() for x in ALLOWED if x!='notice_text']
 original={k:os.environ.get(k) for k in envkeys}
 print('批量开始，共',len(tasks),'项；全部通过后才保存',flush=True)
 try:
  for i,(op,ids,fields) in enumerate(tasks,1):
   for k in envkeys: os.environ[k]=''
   os.environ['ITEM_ID']=ids
   for k,v in fields.items(): os.environ['NOTICE_TEXT' if k=='notice_text' else 'FIELD_'+k.upper()]=v
   print(f'批量 {i}/{len(tasks)}: {op} {ids}',flush=True)
   try: execute(op)
   except Exception as e: raise RuntimeError(f'批量第{i}项失败：{op} {ids}；整批未提交：{e}') from e
 finally:
  for k,v in original.items():
   if v is None: os.environ.pop(k,None)
   else: os.environ[k]=v
 data['batchBackups']=(data.get('batchBackups',[])+[{'time':stamp(),'data':backup}])[-3:]
 data['lastManual']=stamp()
 print('批量全部校验通过:',len(tasks),'项；准备统一保存与发布',flush=True)
