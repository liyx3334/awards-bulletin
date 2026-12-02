import json, os, re, hashlib, sys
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
def identity(a): return [key(a['title']),urlkey(a['url'])]
def next_run():
 d=anchor
 while datetime(d.year,d.month,d.day,8,17,tzinfo=TZ)<=now: d+=timedelta(days=14)
 return d.isoformat()+' 08:17 (UTC+8)'
def smart_fields(text, url):
 lines=[re.sub(r'\s+',' ',x).strip() for x in text.splitlines() if x.strip()]
 if not lines: raise ValueError('请粘贴通知全文')
 title=next((re.sub(r'^(?:标题|通知标题)\s*[:：]\s*','',x) for x in lines if re.search(r'^(?:标题|通知标题)\s*[:：]|关于.{2,150}(?:通知|公告|申报|提名|推荐)|^.{3,100}(?:申报通知|提名通知|申报公告)$',x) and len(x)<200), '')
 if not title: raise ValueError('无法识别标题，请在全文第一行加“标题：实际标题”')
 org='待核实'; level='待核实'
 for x in lines:
  m=re.match(r'(?:主办单位|主办组织|发布单位|发文单位|发文机构|主办方)\s*[:：]\s*(.+)',x)
  if m: org=m[1]; break
 for source in json.loads(Path('sources.json').read_text()):
  if source['org'] in title or (org!='待核实' and source['org'] in org):
   if org=='待核实': org=source['org']
   level=source['level']; break
 if org=='待核实':
  for x in reversed(lines[-15:]):
   if len(x)<60 and re.fullmatch(r'[\u4e00-\u9fff、（）()]+(?:学会|协会|联合会|科技厅|科技局|委员会|促进会|基金会|人民政府)',x): org=x; break
 for x in lines:
  m=re.match(r'(?:奖励级别|奖项级别|级别)\s*[:：]\s*(国家级|省部级|省级|市级|区县级|社会力量|行业)',x)
  if m: level=m[1]; break
 if level=='待核实':
  if re.search('省科技厅|省科学技术厅',org): level='省级'
  elif re.search('市科技局|市科学技术局',org): level='市级'
  elif re.search('学会|协会|联合会|促进会|基金会',org): level='社会力量'
 category='成果鉴定' if re.search('成果鉴定|成果评价',title) else '人才资质' if re.search('人才|职称|创新人物|工程师',title) else '协会奖项' if re.search('学会|协会|联合会|促进会|基金会',org+title) else '科技奖励'
 rx=r'(20\d{2})\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})\s*日?'
 def collect(pattern):
  out=set()
  for m in re.finditer(pattern,text):
   try: out.add(date(*map(int,m.groups())).isoformat())
   except ValueError: pass
  return next(iter(out)) if len(out)==1 else ''
 pub=collect(r'(?:发布日期|发布时间|发表时间|发布于)\s*[:：]?\s*'+rx)
 end=collect(r'(?:申报截止(?:时间|日期)?|截止(?:时间|日期)?|延期至|延长至|最迟于|截至)\s*(?:为|至)?\s*[:：]?\s*'+rx)
 if not end:
  end=collect(rx+r'\s*(?:前提交|前报送|前完成申报|前完成|截止|止)')
 return dict(title=title,org=org,level=level,category=category,published=pub,deadline=end,url=url)

def manual(op):
 ident=os.environ.get('ITEM_ID','').strip(); old=next((a for a in rows if a['id']==ident),None)
 if op in ('edit','delete') and old is None: raise ValueError('编号不存在')
 if op=='delete':
  excluded.extend(identity(old)); rows.remove(old)
 else:
  raw={k:os.environ.get('FIELD_'+k.upper(),'').strip() for k in ('title','org','level','category','published','deadline','url')}
  raw={k:('' if v=='清空' and k in ('published','deadline') else v) for k,v in raw.items() if v}
  if op=='smart': raw=smart_fields(os.environ.get('NOTICE_TEXT',''),raw.get('url',''))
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
  if old: excluded.extend(set(identity(old))-set(identity(a))); rows[rows.index(old)]=a
  else: rows.append(a); data['excluded']=[x for x in excluded if x not in identity(a)]
 data['lastManual']=stamp()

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
   if len(title)<12 or len(title)>180 or not pattern.search(title) or not validurl(url) or urlsplit(url).netloc!=urlsplit(s['url']).netloc or key(title) in seen or urlkey(url) in seen: continue
   if re.search('公示|获奖名单|表彰决定|颁奖|结果公布',title) and not re.search('申报|提名|推荐',title): continue
   candidates.append((title,url))
  print('官网扫描',s['org'],'链接数',len(page.find_all('a',href=True)),'候选数',len(candidates))
  for title,url in list(dict.fromkeys(candidates))[:25]:
   try:
    doc=fetch(url); text=' '.join(doc.stripped_strings); pub,end=dates(text)
    if pub and date.fromisoformat(pub)<now.date()-timedelta(days=365): continue
    if key(title) in seen or urlkey(url) in seen: continue
    cat='成果鉴定' if re.search('成果鉴定|成果评价',title) else '人才资质' if re.search('人才|职称|创新人物',title) else '科技奖励' if s['level'] in ('国家级','省级','省部级','市级','区县级') else '协会奖项'
    a=dict(id='A'+hashlib.sha256(url.encode()).hexdigest()[:10],title=title,org=s['org'],level=s['level'],category=cat,published=pub,deadline=end,url=url,isNew=True)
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
    if not validurl(url) or not pattern.search(title) or not re.search('申报|提名|推荐|征集|认定',title) or re.search('获奖名单|结果公示|受理项目|拟获奖|颁奖',title) or key(title) in seen or urlkey(url) in seen: continue
    if urlkey(url) in attempted: continue
    attempted.add(urlkey(url))
    try:
     doc=fetch(url); heading=doc.find('h1'); title=heading.get_text(' ',strip=True) if heading and pattern.search(heading.get_text(' ',strip=True)) else title
     text='\n'.join(doc.stripped_strings); pub,end=dates(text)
     if not pub or date.fromisoformat(pub)<now.date()-timedelta(days=lookback) or date.fromisoformat(pub)>now.date(): continue
     if end and date.fromisoformat(end)<now.date(): continue
     a=smart_fields('标题：'+title+'\n'+text,url); a.update(published=pub,deadline=end)
     if key(title) in seen or urlkey(url) in seen: continue
     a.update(id='A'+hashlib.sha256(url.encode()).hexdigest()[:10],isNew=True,needsReview=True)
     fresh.append(a); seen.update(identity(a)); stats['added']+=1
    except Exception as e: print('搜索详情跳过',url,str(e))
 for engine,stats in search_report.items(): print('搜索统计',engine,stats,flush=True)
 if not success and not any(x['results'] for x in search_report.values()): raise RuntimeError('全部来源访问失败，保留旧数据')
 for a in rows: a['isNew']=False
 rows.extend(fresh); data['lastCrawl']=stamp(); data['crawlReport']=dict(success=success,failed=failures,added=len(fresh),search=search_report); print(data['crawlReport'])

op=os.environ.get('OP','publish'); event=os.environ.get('GITHUB_EVENT_NAME','')
if event=='schedule':
 # Cron runs every Sunday, but only alternating Sundays crawl.
 op='crawl' if (now.date()-anchor).days>=0 and (now.date()-anchor).days%14==0 else 'publish'
if op=='crawl': crawl()
elif op in ('add','edit','delete','smart'): manual(op)
elif op!='publish': raise ValueError('未知操作')
data['nextRun']=next_run(); data['repository']=os.environ.get('GITHUB_REPOSITORY',data.get('repository',''))
p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
Path('awards.js').write_text('window.AWARDS_DATA = '+json.dumps({k:v for k,v in data.items() if k!='excluded'},ensure_ascii=False,indent=2)+';\n')
