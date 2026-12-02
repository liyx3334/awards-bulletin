import json, os, re, hashlib, sys, copy
import quality as Q
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urljoin,urlsplit,urlunsplit,urlencode,parse_qs
TZ=ZoneInfo('Asia/Shanghai'); now=datetime.now(TZ); anchor=date(2026,12,6)
p=Path('awards.json'); data=json.loads(p.read_text()); rows=data['awards']; excluded=data.setdefault('excluded',[])
def key(s): return re.sub(r'\s+','',s).strip('。')
def urlkey(s):
 u=urlsplit(s); return urlunsplit((u.scheme,u.netloc,u.path,u.query,''))
def validurl(s): return urlsplit(s).scheme in ('http','https') and bool(urlsplit(s).netloc)
def day(s):
 if not s: return ''
 return date.fromisoformat(s).isoformat()
def stamp(): return datetime.now(TZ).strftime('%Y-%m-%d %H:%M:%S')+' (UTC+8)'
def identity(a): return sorted({urlkey(x['url']) for x in [a]+a.get('sources',[]) if x.get('url')})
def is_test(a): return bool(re.search(r'系统测试|仅用于测试|仅用于系统测试|并非真实奖项',a.get('title','')+' '+a.get('noticeText','')) or urlsplit(a.get('url','')).hostname=='example.com')
def hidden(a): return a.get('hidden',False) or is_test(a)
def blocked(a): return bool(set(identity(a)) & set(data.get('excluded',[]))) or bool(Q.groupkey(a['title']) and Q.groupkey(a['title']) in data.get('excludedGroups',[]))
def next_run():
 d=anchor
 while datetime(d.year,d.month,d.day,8,17,tzinfo=TZ)<=now: d+=timedelta(days=14)
 return d.isoformat()+' 08:17 (UTC+8)'
def smart_fields(text, url):
 import unicodedata
 text=unicodedata.normalize('NFKC',text).replace('\u200b','').replace('\ufeff','')
 lines=[re.sub(r'\s+',' ',x).strip() for x in text.splitlines() if x.strip()]
 if not lines: raise ValueError('通知全文为空，请确认 notice_text 已填写')
 flat=' '.join(lines)
 # Search within a pasted paragraph, not only complete short lines.
 label=r'(?:标题|通知标题)\s*:\s*'
 boundary=r'(?=\s*(?:各有关|各相关|各会员|各单位|各省|各市|各地|各位|尊敬的|为贯彻|为推动|为做好|根据|主办单位\s*:|发布(?:日期|时间)\s*:|申报范围\s*:|申报对象\s*:|一[、.]|正文\s*:|$))'
 m=re.search(r'(?m)^\s*'+label+r'([^\n]{3,180})$',text) if '\n' in text else None
 if not m: m=re.search(label+r'(.{3,180}?)(?:'+boundary+r'|\n)',text,re.M)
 title=m[1].strip() if m else ''
 if not title:
  m=re.search(r'(关于[^。；!?\n]{3,170}?(?:的通知|的公告|申报通知|提名通知|推荐通知|征集通知|申报指南|申报公告))',flat)
  if m: title=m[1].strip()
 if not title:
  m=re.search(r'([^。；!?\n]{3,120}?(?:申报通知|提名通知|推荐通知|征集通知|申报公告|申报指南))',flat)
  if m: title=m[1].strip()
 if not title:
  title=next((x for x in lines if 5<=len(x)<=180 and re.search('奖|成果评价|成果鉴定|职称|工程师',x) and not re.search(r'^各|^为|^根据|^主办|^发布',x)), '')
 if title and re.search(r'系统测试|仅用于测试',flat) and not re.search(r'系统测试',title): title='【系统测试】'+title
 if not title: title='待核实标题 - '+hashlib.sha256((url+flat).encode()).hexdigest()[:10]
 org='待核实'; level='待核实'
 suffix=r'(?:联合会|促进会|基金会|学会|协会|委员会|科技厅|科学技术厅|科技局|科学技术局|人民政府|研究院|办公室|中心)'
 m=re.search(r'(?:主办单位|主办组织|发布单位|发文单位|发文机构|主办方|组织单位)\s*:\s*([^。；:]{2,100}?'+suffix+r')',flat)
 if m: org=m[1].strip()
 for source in json.loads(Path('sources.json').read_text()):
  if source['org'] in title or (org!='待核实' and source['org'] in org):
   if org=='待核实': org=source['org']
   level=source['level']; break
 if org=='待核实':
  for x in reversed(lines[-15:]):
   if len(x)<60 and re.fullmatch(r'[\u4e00-\u9fff、()·]+'+suffix,x): org=x; break
 if org=='待核实':
  m=re.search(r'([\u4e00-\u9fff()]{2,40}'+suffix+r')\s*(?=20\d{2}\s*年)',flat)
  if m: org=m[1]
 if org=='待核实':
  m=re.search(r'((?:中国|中华|广东省|广州市|佛山市|深圳市)[\u4e00-\u9fff]{2,30}?'+suffix+r')',title)
  if m: org=m[1]
 m=re.search(r'(?:奖励级别|奖项级别|级别)\s*:\s*(国家级|省部级|省级|市级|区县级|社会力量|行业)',flat)
 if m: level=m[1]
 if level=='待核实':
  if re.search('省科技厅|省科学技术厅',org): level='省级'
  elif re.search('市科技局|市科学技术局',org): level='市级'
  elif re.search('学会|协会|联合会|促进会|基金会',org): level='社会力量'
 category='成果鉴定' if re.search('成果鉴定|成果评价',title) else '人才资质' if re.search('人才|职称|创新人物|工程师',title) else '协会奖项' if re.search('学会|协会|联合会|促进会|基金会',org+title) else '科技奖励'
 rx=r'(20\d{2})\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})\s*日?'
 def collect(pattern, target=flat):
  out=set()
  for m in re.finditer(pattern,target):
   try: out.add(date(*map(int,m.groups())).isoformat())
   except ValueError: pass
  return out
 def unique(values): return next(iter(values)) if len(values)==1 else ''
 pubs=collect(r'(?:发布日期|发布时间|发表时间|发布于)\s*:?\s*'+rx)
 if not pubs and org!='待核实': pubs=collect(re.escape(org)+r'\s*'+rx)
 pub=unique(pubs)
 ends=collect(r'(?:申报截止(?:时间|日期)?|截止(?:时间|日期)?|延期至|延长至|最迟于|截至)\s*(?:为|至)?\s*:?\s*'+rx)
 ends |= collect(rx+r'\s*(?:前(?:提交|报送|完成申报|完成|上传)|截止(?!\s*(?:日期|时间|:))|止)')
 ends |= collect(r'(?:申报|提名|推荐|受理|报名)(?:时间|日期|期限)\s*:?\s*20\d{2}\s*[年./-]\s*\d{1,2}\s*[月./-]\s*\d{1,2}\s*日?\s*(?:至|到|—|–|~)\s*'+rx)
 end=unique(ends)
 if len(ends)>1: print('发现多个截止日期，留空待核实:',sorted(ends))
 print('智能识别结果:',json.dumps(dict(title=title,org=org,level=level,category=category,published=pub,deadline=end),ensure_ascii=False))
 return dict(title=title,org=org,level=level,category=category,published=pub,deadline=end,url=url)

def manual(op):
 ident=os.environ.get('ITEM_ID','').strip(); old=next((a for a in rows if a['id']==ident or ident in [x.get('id') for x in a.get('sources',[])]),None)
 if op in ('edit','delete') and old is None: raise ValueError('编号不存在')
 if op=='delete':
  excluded.extend(identity(old)); rows.remove(old)
  keys={Q.groupkey(old['title']),*old.get('groupAliases',[])}-{''}
  surviving={k for a in rows for k in [Q.groupkey(a['title']),*a.get('groupAliases',[])]}
  data['excludedGroups']=sorted(set(data.get('excludedGroups',[]))|(keys-surviving))
 else:
  raw={k:os.environ.get('FIELD_'+k.upper(),'').strip() for k in ('title','org','level','category','published','deadline','url')}
  raw={k:('' if v=='清空' and k in ('published','deadline') else v) for k,v in raw.items() if v}
  if op=='smart':
   supplied=raw.copy(); raw=smart_fields(os.environ.get('NOTICE_TEXT',''),raw.get('url','')); pub,end,points=Q.dates(os.environ.get('NOTICE_TEXT','')); raw.update(title=Q.canonical(raw['title']),published=pub,deadline=end); raw.update(supplied)
  allowed={'title','org','level','category','published','deadline','url'}
  if not isinstance(raw,dict) or set(raw)-allowed: raise ValueError('字段无效')
  a=dict(old or {}); a.update(raw)
  for k in ('title','org','level','category','url'):
   if not isinstance(a.get(k),str) or not a[k].strip(): raise ValueError('缺少 '+k)
  if not validurl(a['url']): raise ValueError('原文链接必须为 HTTP/HTTPS')
  if a['category'] not in data['categories'] or a['level'] not in ['国家级','省部级','省级','市级','区县级','社会力量','行业','待核实']: raise ValueError('分类不正确')
  for k in ('published','deadline'): a[k]=day(a.get(k,''))
  if any(set(identity(a)) & set(identity(x)) for x in rows if x is not old): raise ValueError('重复条目')
  a.update(id=old['id'] if old else 'M'+hashlib.sha256(a['url'].encode()).hexdigest()[:10],manual=True,isNew=True if old is None else old.get('isNew',False))
  if op=='smart':
   a['noticeText']=os.environ.get('NOTICE_TEXT','').strip()
   a['needsReview']=True
   a['datePoints']=points
   if Q.rejected(a['title']): raise ValueError('非申报通知')
  if old:
   if a.get('sources'):
    for source in a['sources']:
     if source['url']==old['url']:
      source.update({k:v for k,v in raw.items() if k=='url'})
   if 'deadline' in raw: a['dateConflict']=False; a['dateUnverified']=False
   a['manualFields']=sorted(set(a.get('manualFields',[]))|set(raw))
   if 'title' in raw:
    a['groupProtected']=True; a['groupAliases']=sorted(set(a.get('groupAliases',[]))|{Q.groupkey(old['title']),Q.groupkey(a['title'])})
   excluded.extend(set(identity(old))-set(identity(a))); rows[rows.index(old)]=a
  else: rows.append(a); excluded[:]=[x for x in excluded if x not in identity(a)]
 data['lastManual']=stamp()

def admin_manage(op):
 import copy
 ids=[x for x in re.split(r'[,，、;；\s]+',os.environ.get('ITEM_ID','').strip()) if x]
 def find(i):
  hits=[a for a in rows if a['id']==i]
  if len(hits)!=1: raise ValueError('奖项编号不存在或不唯一: '+i)
  return hits[0]
 def sources(a): return copy.deepcopy(a.get('sources') or [Q.snapshot(a)])
 def raw_fields():
  r={k:os.environ.get('FIELD_'+k.upper(),'').strip() for k in ('title','org','level','category','published','deadline')}
  r={k:('' if v=='清空' and k in ('published','deadline') else v) for k,v in r.items() if v}
  for k in ('published','deadline'):
   if k in r: r[k]=day(r[k])
  if 'category' in r and r['category'] not in data['categories']: raise ValueError('类别无效')
  if 'level' in r and r['level'] not in ['国家级','省部级','省级','市级','区县级','社会力量','行业','待核实']: raise ValueError('级别无效')
  return r
 def protect(a):
  a['manual']=True; a['groupProtected']=True
  a['groupAliases']=sorted(set(a.get('groupAliases',[]))|{Q.groupkey(t) for t in [a['title']]+[s.get('title','') for s in a['sources']] if Q.groupkey(t)})
 def refresh(a,raw,force=False):
  ss=a['sources']; a['url']=ss[0]['url']
  # Explicit award-level corrections survive source edits and automatic updates.
  locks=set(a.get('manualFields',[]))
  for k in ('published','deadline'):
   if k in raw: locks.add(k)
   elif k not in locks:
    vals=sorted({x[k] for x in ss if x.get(k)})
    a[k]=(vals[-1] if k=='published' else vals[0] if len(vals)==1 else '') if vals else ''
  a.update(raw); locks.update(raw); a['manualFields']=sorted(locks)
  ds=sorted({x['deadline'] for x in ss if x.get('deadline')}); a['deadlineCandidates']=ds
  a['dateConflict']=len(ds)>1 and 'deadline' not in locks
  if 'deadline' in locks: a['dateUnverified']=False
  if a.get('noticeText') and not any(x.get('noticeText')==a['noticeText'] for x in ss): a.pop('noticeText',None)
  a['updated']=True; protect(a)
 if not ids: raise ValueError('请填写 item_id')
 raw=raw_fields(); url=os.environ.get('FIELD_URL','').strip()
 if op=='merge':
  if len(set(ids))<2: raise ValueError('合并至少需要两个不同奖项编号')
  selected=[find(i) for i in dict.fromkeys(ids)]; a=selected[0]; combined=[]; seen=set()
  if len({hidden(b) for b in selected})>1: raise ValueError('不能合并公开与隐藏奖项，请先统一可见状态')
  for b in selected:
   for source in sources(b):
    if urlkey(source['url']) not in seen: combined.append(source); seen.add(urlkey(source['url']))
  a['sources']=combined
  a['groupAliases']=sorted({k for b in selected for k in b.get('groupAliases',[])}|{Q.groupkey(b['title']) for b in selected if Q.groupkey(b['title'])})
  for b in selected[1:]: rows.remove(b)
  refresh(a,raw)
 else:
  if len(ids)!=1: raise ValueError('此操作只允许一个奖项编号')
  a=find(ids[0]); a['sources']=sources(a)
  matches=[x for x in a['sources'] if url and urlkey(x['url'])==urlkey(url)]
  if len(matches)!=1: raise ValueError('来源链接不存在或不唯一，请复制来源的原文链接')
  source=matches[0]
  if op in ('split','delete_source') and len(a['sources'])<2: raise ValueError('最后一个来源不能拆分或删除，请使用 delete 删除整个奖项')
  if op=='edit_source':
   source.update(raw); source['manual']=True
   if 'title' in raw: source['originalTitle']=raw['title']
   if 'deadline' in raw: source.pop('datePoints',None); source['dateUnverified']=False
   refresh(a,{})
  else:
   a['sources'].remove(source); refresh(a,{})
   if op=='delete_source': excluded.append(urlkey(source['url']))
   else:
    b={k:copy.deepcopy(a[k]) for k in ('org','level','category') if k in a}; b.update(source); b.update(raw)
    b['id']='M'+hashlib.sha256(('split:'+source['url']).encode()).hexdigest()[:10]
    if any(x['id']==b['id'] for x in rows): raise ValueError('拆分编号冲突')
    b['hidden']=hidden(a); b['sources']=[source]; b['manualFields']=list(raw); b['isNew']=False
    refresh(b,raw); rows.append(b)
 data['lastManual']=stamp(); print('管理操作成功:',op,ids)

def crawl():
 import requests
 from bs4 import BeautifulSoup
 session=requests.Session(); session.headers['User-Agent']='Mozilla/5.0 (compatible; AwardsBulletin/2.0; public notice indexing)'
 def fetch(url):
  r=session.get(url,timeout=18); r.raise_for_status(); return BeautifulSoup(r.content,'html.parser')
 pattern=re.compile(r'(科技|科学技术|技术进步|科技成果|成果鉴定|成果评价|人才|工程师|职称|专利|创新).{0,35}(奖|申报|提名|推荐|认定|评价|鉴定)|(?:申报|提名|推荐).{0,45}(?:奖|成果|人才|职称)')
 date_rx=r'(20\d{2})\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})\s*日?'
 def date_match(m):
  try: return date(*map(int,m.groups())).isoformat()
  except ValueError: return ''
 def dates(text):
  # Only use dates with an explicit label, not arbitrary article dates.
  pub=re.search(r'(?:发布时间|发布日期|发表时间|发布于|时间)\s*[:：]?\s*'+date_rx,text)
  end=re.search(r'(?:截止(?:时间|日期)?(?:为)?|截至|最迟|延期至|延长至)\s*[:：]?\s*'+date_rx+r'(?:\s*(?:前|截止|止))?',text)
  if not end: end=re.search(date_rx+r'\s*(?:前提交|前报送|前完成申报|截止|止)',text)
  return date_match(pub) if pub else '',date_match(end) if end else ''
 seen={v for a in rows for v in identity(a)}|set(excluded); fresh=[]; success=0; failures=[]
 for s in json.loads(Path('sources.json').read_text()):
  try: page=fetch(s['url']); success+=1
  except Exception as e: failures.append(s['org']); print('来源失败',s['org'],str(e)); continue
  candidates=[]
  for link in page.find_all('a',href=True):
   title=' '.join(link.stripped_strings) or link.get('title',''); url=urljoin(s['url'],link['href'])
   if len(title)<12 or len(title)>180 or not pattern.search(title) or not validurl(url) or urlsplit(url).netloc!=urlsplit(s['url']).netloc or urlkey(url) in seen: continue
   if Q.rejected(title): continue
   candidates.append((title,url,Q.listing_date(link)))
  print('官网扫描',s['org'],'链接数',len(page.find_all('a',href=True)),'候选数',len(candidates))
  for title,url,listing_pub in list(dict.fromkeys(candidates))[:25]:
   try:
    a=Q.extract(fetch(url),title,url,smart_fields,listing_pub)
    if a['published'] and date.fromisoformat(a['published'])<now.date()-timedelta(days=180): continue
    if a['published'] and date.fromisoformat(a['published'])>now.date(): continue
    a.update(id='A'+hashlib.sha256(url.encode()).hexdigest()[:10],isNew=True)
    if blocked(a) or is_test(a): continue
    fresh.append(a); seen.update(identity(a))
   except Exception as e: print('详情失败',url,str(e))
 # Public search interfaces, best effort. No credentials or anti-bot bypass.
 search_report={}
 config=json.loads(Path('keywords.json').read_text(encoding='utf-8'))
 lookback=int(config.get('lookback_days',180))
 engines=config['engines']; topics=config['topics']
 # Cover every topic and both years; rotate the secondary engine by biweekly cycle.
 cycle=max(0,(now.date()-anchor).days//14)
 plan={e:[] for e in engines}
 for i,t in enumerate(topics):
  for j,y in enumerate((now.year,now.year+1)):
   e=engines[(i+j+cycle)%len(engines)]
   plan[e].append(t['query']+' '+str(y))
   if t['priority']=='core': plan[engines[(i+j+cycle+1)%len(engines)]].append(t['query']+' '+str(y))
 print('搜索计划',len(topics),'主题',sum(map(len,plan.values())),'查询',flush=True)

 def search_links(engine,q):
  from xml.etree import ElementTree as ET
  client=requests.Session(); client.headers.update(session.headers)
  if engine=='Bing RSS':
   r=client.get('https://www.bing.com/search',params={'q':q,'format':'rss'},timeout=10); r.raise_for_status()
   root=ET.fromstring(r.content)
   return [(x.findtext('title',''),x.findtext('link','')) for x in root.findall('.//item')]
  endpoint,selector={'百度':('https://www.baidu.com/s','h3 a'),'Google':('https://www.google.com/search','a:has(h3)'),'DuckDuckGo':('https://html.duckduckgo.com/html/','a.result__a')}[engine]
  r=client.get(endpoint,params={('wd' if engine=='百度' else 'q'):q},timeout=10); r.raise_for_status(); page=BeautifulSoup(r.content,'html.parser'); out=[]
  for a in page.select(selector):
   u=urljoin(endpoint,a.get('href','')); parsed=urlsplit(u); params=parse_qs(parsed.query)
   if engine=='Google' and parsed.path=='/url': u=(params.get('q') or params.get('url') or [''])[0]
   if engine=='DuckDuckGo' and 'uddg' in params: u=params['uddg'][0]
   # Skip opaque redirect links rather than attempting to circumvent blocks.
   if not validurl(u) or any(x in urlsplit(u).netloc.lower() for x in ('google.','baidu.','bing.','duckduckgo.')): continue
   out.append((' '.join(a.stripped_strings),u))
  return out
 pending=[]
 from concurrent.futures import ThreadPoolExecutor
 from collections import deque
 # Each engine runs sequentially; different engines can run in parallel.
 # On repeated access errors, stop using that engine and report missed queries.
 def run_engine(engine,queries):
  stats=dict(planned=len(queries),queries=0,results=0,added=0,errors=0,empty=0,skipped=0); found=[]; consecutive=0
  for q in queries:
   try:
    links=search_links(engine,q); stats['queries']+=1; stats['results']+=len(links); consecutive=0
    if not links: stats['empty']+=1
    found.extend((engine,title,url) for title,url in links[:10])
   except Exception as e:
    stats['errors']+=1; consecutive+=1; print('搜索失败',engine,q,str(e),flush=True)
    if consecutive>=3: break
  stats['skipped']=stats['planned']-stats['queries']-stats['errors']
  return engine,stats,found
 with ThreadPoolExecutor(max_workers=len(engines)) as pool:
  for engine,stats,found in pool.map(lambda e:run_engine(e,plan[e]),engines):
   search_report[engine]=stats; pending.extend(found)
 print('搜索候选总数',len(pending),flush=True)
 attempted=set()
 for engine,title,url in pending:
    stats=search_report[engine]
    title=title.strip()
    if not validurl(url) or not pattern.search(title) or not re.search('申报|提名|推荐|征集|认定',title) or Q.rejected(title) or urlkey(url) in seen: continue
    if urlkey(url) in attempted: continue
    attempted.add(urlkey(url))
    try:
     a=Q.extract(fetch(url),title,url,smart_fields)
     if a['published'] and not now.date()-timedelta(days=lookback)<=date.fromisoformat(a['published'])<=now.date(): continue
     a.update(id='A'+hashlib.sha256(url.encode()).hexdigest()[:10],isNew=True)
     if blocked(a) or is_test(a): continue
     fresh.append(a); seen.update(identity(a)); stats['added']+=1
    except Exception as e: print('搜索详情跳过',url,str(e))
 for engine,stats in search_report.items(): print('搜索统计',engine,stats,flush=True)
 if not success and not any(x['results'] for x in search_report.values()): raise RuntimeError('全部来源访问失败，保留旧数据')
 for a in rows: a['isNew']=False
 rows.extend(fresh); data['lastCrawl']=stamp(); data['crawlReport']=dict(success=success,failed=failures,added=len(fresh),search=search_report); print(data['crawlReport'])

def clean_history():
 import requests
 from bs4 import BeautifulSoup
 from concurrent.futures import ThreadPoolExecutor
 historical={}
 for backup in data.get('cleanupBackups',[]):
  for item in backup.get('awards',[]):
   for source in item.get('sources') or [item]:
    if not source.get('url'): continue
    record=historical.setdefault(urlkey(source['url']),{})
    for field in ('published','deadline'):
     if source.get(field): record[field]=source[field]
 def check(a):
  a=dict(a)
  if not a.get('manual'):
   for field,value in historical.get(urlkey(a['url']),{}).items():
    if not a.get(field): a[field]=value; a['dateUnverified']=True
  if a.get('manual') or hidden(a):
   # Never overwrite explicit manual corrections. Fill missing dates only.
   b=dict(a)
   if a.get('noticeText'):
    pub,end,points=Q.dates(a['noticeText'],a.get('published',''))
    if not b.get('published') and 'published' not in b.get('manualFields',[]): b['published']=pub
    if not b.get('deadline') and 'deadline' not in b.get('manualFields',[]): b['deadline']=end
    if points and not b.get('datePoints'): b['datePoints']=points
   return b,None
  if Q.rejected(a['title']): return None,'非申报通知'
  try:
   r=requests.get(a['url'],timeout=15,headers={'User-Agent':'Mozilla/5.0'}); r.raise_for_status()
   b=Q.extract(BeautifulSoup(r.content,'html.parser'),a['title'],a['url'],smart_fields)
   b.update(id=a['id'],isNew=a.get('isNew',False))
   for field in ('published','deadline'):
    if not b.get(field) and a.get(field):
     b[field]=a[field]; b['dateUnverified']=True; b['needsReview']=True; b['reviewReason']='部分日期沿用历史记录，未从原文核实'
   return b,None
  except Exception as e:
   # Archive rather than delete unverifiable notices; no invented dates.
   if Q.eligible(a['title']) and not re.search(r'\.\.\.|…',a['title']):
    b=dict(a); b.update(needsReview=True,reviewReason='原文未能重新核实，保留历史记录日期',dateUnverified=True); return b,str(e)
   return None,str(e)
 old=[]
 for a in rows:
  if a.get('manual') or hidden(a) or not a.get('sources'): old.append(a); continue
  for source in a['sources']:
   b=dict(a); b.pop('sources',None); b.update(source); old.append(b)
 data.setdefault('cleanupBackups',[]).append({'time':stamp(),'awards':rows.copy()})
 with ThreadPoolExecutor(max_workers=5) as pool: results=list(pool.map(check,old))
 rows[:]=[a for a,reason in results if a is not None]
 data['reviewQueue']=[dict(item=a,reason=reason) for a,(b,reason) in zip(old,results) if reason and reason!='非申报通知']
 data['lastCleanup']=stamp(); print('历史清洗:',len(old),'保留',len(rows),'待复核',len(data['reviewQueue']))

def require(ok,msg):
 if not ok: raise RuntimeError('操作校验失败: '+msg)

def execute(op):
 global excluded
 before=copy.deepcopy(rows)
 ids=list(dict.fromkeys(x for x in re.split(r'[,，、;；\s]+',os.environ.get('ITEM_ID','').strip()) if x))
 url=os.environ.get('FIELD_URL','').strip()
 print('操作:',op,'编号:',ids,flush=True)
 if op=='crawl': crawl()
 elif op=='clean': clean_history()
 elif op in ('add','edit','delete','smart'): manual(op)
 elif op in ('merge','split','edit_source','delete_source'): admin_manage(op)
 elif op in ('hide','unhide'):
  if len(ids)!=1: raise ValueError('请填写一个奖项编号')
  hits=[a for a in rows if a['id']==ids[0]]
  if len(hits)!=1: raise ValueError('编号不存在或不唯一: '+ids[0])
  if op=='unhide' and is_test(hits[0]): raise ValueError('系统测试条目禁止公开展示')
  hits[0]['hidden']=op=='hide'; hits[0]['manual']=True; data['lastManual']=stamp()
 elif op!='publish': raise ValueError('未知操作')
 # Manual actions and publish never run automatic grouping a second time.
 if op in ('crawl','clean'):
  private=[a for a in rows if hidden(a)]
  rows[:]=Q.merge([a for a in rows if not hidden(a)])+private
 elif op in ('add','smart'):
  # Group new public additions only; preserve existing IDs for admin operations.
  new=[a for a in rows if a['id'] not in {b['id'] for b in before}]
  for a in new:
   if is_test(a): a['hidden']=True
   elif not a.get('hidden'):
    matches=[b for b in before if not hidden(b) and Q.groupkey(a['title']) and Q.groupkey(a['title']) in {Q.groupkey(b['title']),*b.get('groupAliases',[])}]
    if len(matches)==1:
     target=next(b for b in rows if b['id']==matches[0]['id']); target.setdefault('sources',[Q.snapshot(target)])
     target['sources'].extend(x for x in a.get('sources',[Q.snapshot(a)]) if x['url'] not in {y['url'] for y in target['sources']}); target['updated']=True; rows.remove(a)
 for a in rows:
  if is_test(a): a['hidden']=True
 byid={a['id']:a for a in rows}
 if len(byid)!=len(rows): raise ValueError('数据库存在重复编号，停止发布')
 oldby={a['id']:a for a in before}
 if op=='merge':
  require(ids[0] in byid and all(i not in byid for i in ids[1:]),'合并后的编号不正确')
  require(set().union(*(set(identity(oldby[i])) for i in ids)) <= set(identity(byid[ids[0]])),'来源丢失')
  require(len(rows)==len(before)-len(ids)+1,'合并数量不正确')
 elif op=='delete':
  require(ids and ids[0] not in byid,'删除条目仍存在')
  target=oldby.get(ids[0]) or next((a for a in before if ids[0] in [x.get('id') for x in a.get('sources',[])]),None)
  require(target is not None and target['id'] not in byid,'删除目标仍存在')
  require(set(identity(target))<=set(excluded),'未排除全部来源')
 elif op=='split':
  require(len(rows)==len(before)+1 and urlkey(url) not in identity(byid[ids[0]]),'拆分未成功')
  require(any(urlkey(url) in identity(a) for a in rows if a['id'] not in oldby),'拆分来源丢失')
 elif op=='delete_source':
  require(urlkey(url) not in identity(byid[ids[0]]) and urlkey(url) in excluded,'来源删除未成功')
 elif op in ('edit','edit_source','merge'):
  pass
 if op in ('edit','edit_source','merge'):
  target=byid.get(ids[0]) or next((a for a in rows if ids[0] in [x.get('id') for x in a.get('sources',[])]),None)
  require(target is not None,'修改目标丢失')
  if op=='edit_source': target=next(x for x in target['sources'] if urlkey(x['url'])==urlkey(url))
  for field in ('title','org','level','category','published','deadline'):
   value=os.environ.get('FIELD_'+field.upper(),'').strip()
   if value: require(target.get(field)==('' if value=='清空' and field in ('published','deadline') else value),field+' 未保存')
 if op in ('hide','unhide'): require(hidden(byid[ids[0]])==(op=='hide'),'可见状态错误')

 print('单项校验通过:',op,'操作前:',len(before),'操作后:',len(rows),flush=True)

 # Keep shared exclusion references consistent after manual additions.
 excluded=data.setdefault('excluded',[])

op=os.environ.get('OP','publish').strip(); event=os.environ.get('GITHUB_EVENT_NAME','')
if event=='schedule':
 op='crawl' if (now.date()-anchor).days>=0 and (now.date()-anchor).days%14==0 else 'publish'
for a in rows:
 if is_test(a): a['hidden']=True
before=copy.deepcopy(rows)
if op=='batch':
 import batch_ops
 batch_ops.run(data, rows, execute, stamp)
else:
 execute(op)
data['awards']=rows; data['excluded']=sorted(set(data.get('excluded',[]))); data['nextRun']=next_run(); data['repository']=os.environ.get('GITHUB_REPOSITORY',data.get('repository',''))
data['dataVersion']=os.environ.get('GITHUB_RUN_ID','local')+'-'+os.environ.get('GITHUB_RUN_ATTEMPT','1')+'-'+hashlib.sha256(json.dumps(rows,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:12]
public={k:data[k] for k in ('siteName','org','updateCycle','notice','categories','portals','lastCrawl','lastManual','lastCleanup','nextRun','repository','dataVersion') if k in data}
public['awards']=[a for a in rows if not hidden(a)]
require(not any(hidden(a) for a in public['awards']),'隐藏记录进入公开数据')
# Also reject test records nested in a source of a public award.
for a in public['awards']:
 if a.get('sources'): a_copy=copy.deepcopy(a); a_copy['sources']=[x for x in a['sources'] if not hidden(x)]; public['awards'][public['awards'].index(a)]=a_copy
serialized=json.dumps(public,ensure_ascii=False,indent=2)
p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
Path('awards.js').write_text('window.AWARDS_DATA = '+serialized+';\n',encoding='utf-8')
require(json.loads(p.read_text(encoding='utf-8'))['awards']==rows,'数据库写入验证失败')
require(json.loads(Path('awards.js').read_text(encoding='utf-8').removeprefix('window.AWARDS_DATA = ').strip().removesuffix(';'))==public,'展示数据写入验证失败')
print('操作校验通过:',op,'操作前:',len(before),'操作后:',len(rows),'公开:',len(public['awards']),'隐藏:',len(rows)-len(public['awards']),'版本:',data['dataVersion'],flush=True)
