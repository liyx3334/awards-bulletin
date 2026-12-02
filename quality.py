import re, unicodedata, copy
from datetime import date
from urllib.parse import urlsplit

def clean(s):
 s=unicodedata.normalize('NFKC',s or '').strip()
 s=re.sub(r'^[\s》〉>»›→\-:!]+|^(?:\[(?:通知|重要通知|重磅|公告)\]|重磅[!:]?|速看[!:]?)\s*','',s)
 s=re.sub(r'\s*[-–—_|｜]\s*[^-–—_|｜]{0,45}(?:大学[^-]*|学院[^-]*|科研处|科技处|科学技术部|官网|网站)$','',s)
 return re.sub(r'\s+',' ',s).strip()

def rejected(t):
 return bool(re.search(r'公示|获奖名单|获奖结果|授奖决定|颁奖|表彰大会|通过.{0,8}(?:鉴定|评价)|鉴定会.{0,8}(?:召开|举行)|评审结果|形式审查结果|获奖喜报|荣获|喜获|获奖项目',t))
def eligible(t):
 return not rejected(t) and bool(re.search(r'申报|申请|提名|推荐|征集|报奖|报名|受理|评选|延期|延长',t)) and bool(re.search(r'奖|成果|鉴定|评价|职称|工程师|人才|专利|首台套|首批次',t))
def canonical(t):
 t=clean(t)
 if '第九届国际复合材料产业创新成果技术展览会' in t and '路演' in t: return '第九届国际复合材料产业创新成果技术展览会创新成果路演申报'
 t=re.sub(r'^关于(?:组织|开展|组织开展|启动|做好|进行|征集)*','',t)
 t=re.sub(r'^(?:组织开展|组织|开展|申报|推荐|提名)(?=20\d{2})','',t)
 t=re.sub(r'年(?:度)?(?=\s*[^月日\d])','年度',t,count=1) if re.match(r'20\d{2}年',t) else t
 t=re.sub(r'(?:申报|提名|推荐)(?:工作)?的通知$',lambda m:re.match(r'申报|提名|推荐',m[0])[0]+'通知',t)
 if t.endswith('奖的通知'): t=t[:-3]+'申报通知'
 # Strip descriptive application-guide tails without removing named sub-awards or batches.
 t=re.sub(r'(?<=奖)\s*(?:申报|申请|提名|推荐)(?:时间|条件|要求|指南|流程|须知|工作安排)[^。]*$', '申报通知',t)
 return t.strip(' :!。，,')
def groupkey(t):
 t=canonical(t)
 t=re.sub(r'[“”"《》\s]','',t)
 t=re.sub(r'(?:延期|补充)?(?:申报|提名|推荐|申请)(?:工作)?(?:通知|公告|指南)?$','',t)
 t=re.sub(r'^(?:申报|推荐|提名)','',t)
 # Require explicit award year or numbered edition; don't merge ambiguous evergreen calls.
 return t if re.search(r'20\d{2}年|第[一二三四五六七八九十\d]+届',t) else ''
D=r'(?<!\d)(?:(20\d{2})\s*[年./-]\s*)?(\d{1,2})\s*[月./-]\s*(\d{1,2})(?!\d)\s*(?:日|号)?'
FULL=r'20\d{2}\s*[年./-]\s*\d{1,2}\s*[月./-]\s*\d{1,2}\s*(?:日|号)?'
ACT=r'申报|申请|提名|推荐|报送|提交|寄送|寄出|邮寄|发送|填报|上传|受理|报名|材料|延期|延长|截止|递交|送达|报奖|接收|发至|发到|报至|报到'
PUB=r'发布(?:日期|时间)|发表时间|发布于|更新日期|发布时间|成文日期|印发日期|发文日期|通知日期|发布日期|时间'
def dates(text, publication=''):
 text=unicodedata.normalize('NFKC',text or '')
 text=re.sub(r'[\u200b\ufeff]', '', text)
 def parse(m, year=None):
  try: return date(int(m[1] or year),int(m[2]),int(m[3])).isoformat()
  except (ValueError,TypeError): return ''
 pub=publication if re.fullmatch(r'20\d{2}-\d{2}-\d{2}',publication or '') else ''
 m=re.search(r'(?:发布(?:日期|时间)|发表时间|发布于)\s*[:：]?\s*('+FULL+r')',text)
 if m and not pub: pub=parse(re.fullmatch(D,m[1]))
 # Signature may be followed by attachment names, editor details, or contact text.
 sig=list(re.finditer(r'(?:学会|协会|联合会|基金会|科技厅|科技局|办公室|委员会|科学技术部|秘书处|工作委员会|奖励办)\s*['+r'：:]*\s*('+FULL+r')(?=\s|$|[。])',text))
 # A signature date is not the website publication date.
 points=[]
 # Keep sentences together across HTML inline elements; headings carry context.
 for clause in re.split(r'[。；;\n]+',text):
  if not re.search(ACT,clause): continue
  matches=list(re.finditer(D,clause)); year=None
  for i,m in enumerate(matches):
   explicit=bool(m[1]); inferred=False
   if explicit: year=m[1]
   useyear=year or (pub[:4] if pub else None)
   v=parse(m,useyear)
   if not v: continue
   if not explicit and not year:
    inferred=True
    # A Dec/Jan crossing is possible; don't guess an ambiguous year.
    if pub and v<pub: continue
   before=clause[max(0,m.start()-85):m.start()]; after=clause[m.end():m.end()+85]
   local=clause[max(0,m.start()-85):m.end()+85]
   clock=re.match(r'\s*(?:[（(]?(?:上午|下午|晚上)?\s*)?(\d{1,2})(?:[:时](\d{1,2})?)(?:分)?[）)]?',after)
   tail=after[clock.end():] if clock else after
   direct=bool(re.search(r'(?:截止(?:日期|时间)?|延期|延长|最迟|不晚于|截至|截止到|截止至)\s*(?:为|是|至|到|于)?\s*[:：]?\s*$',before))
   range_end=i>0 and bool(re.search(r'(?:至|到|[-—–~～])\s*$',before)) and bool(re.search(ACT,clause))
   before_deadline=bool(re.match(r'\s*(?:之前|以前|前|截止|止|后不再受理|后不予受理|前完成|前将|前把)',tail))
   if not (direct or range_end or before_deadline): continue
   if not direct and not range_end and re.search(r'成立|注册|授权|发表|获奖|完成时间|实施时间|应用时间|业绩|出生|任职|有效期|工作年限|成果完成|取得证书',before[-35:]) and not re.search(r'提交|报送|发送|填报|申报|推荐',tail[:35]): continue
   kind='申报单位'
   if re.search(r'校内|学院内部|本校|各学院|学校内部|校内推荐',local): kind='内部截止'
   elif re.search(r'(?:推荐|提名)单位.{0,25}(?:审核|推荐|提名|报送)',local) and not re.search(r'申报单位.{0,25}(?:填报|申报)',local): kind='推荐审核'
   elif re.search(r'纸质|寄送|邮寄|寄出|快递',local): kind='纸质材料'
   elif re.search(r'网上|系统|在线|网络填报',local): kind='网上申报'
   elif re.search(r'邮箱|电子邮件|电子版|电子材料',local): kind='电子材料'
   point=dict(date=v,type=kind,evidence=clause.strip()[:700],inferredYear=inferred,extension=bool(re.search(r'延期|延长',before[-40:])))
   if clock:
    h=int(clock[1]); minute=int(clock[2] or 0)
    if ('下午' in clock[0] or '晚上' in clock[0]) and h<12: h+=12
    if h<24 and minute<60: point['time']=f'{h:02d}:{minute:02d}'
   points.append(point)
 points=list({(x['date'],x['type'],x['evidence']):x for x in points}.values())
 main=[x for x in points if x['type'] in ('申报单位','网上申报','纸质材料','电子材料')]
 extensions=[x for x in main if x['extension']]
 if extensions and len({x['date'] for x in extensions})==1 and len({x['type'] for x in main})==1: main=extensions
 return pub, min((x['date'] for x in main),default=''),points

def full_date(value):
 m=re.search(FULL,unicodedata.normalize('NFKC',str(value or '')))
 if m:
  parts=re.findall(r'\d+',m[0])
  try: return date(*map(int,parts)).isoformat()
  except ValueError: pass
 return ''

def publication_date(doc,title):
 import json
 # Explicit publication labels near the title, then publication-specific metadata.
 label=r'(?:发布(?:日期|时间)|发表(?:日期|时间)|刊登(?:日期|时间)|发布时间|发布于|发布日期|登出日期|上线时间)\s*[:：]?\s*('+FULL+r')'
 for h in doc.select('h1,h2,h3,.article-title,.news-title,#title'):
  if clean(h.get_text(' ',strip=True))!=title: continue
  for node in list(h.next_siblings)[:8]:
   if not hasattr(node,'get_text'): continue
   v=node.get_text(' ',strip=True)
   if len(v)>240: break
   m=re.search(label,v)
   if m: return full_date(m[1])
   if re.fullmatch(r'\s*'+FULL+r'\s*(?:\d{1,2}:\d{2}(?::\d{2})?)?\s*',v): return full_date(v)
 for meta in doc.find_all('meta'):
  name=str(meta.get('property') or meta.get('name') or meta.get('itemprop') or '').lower()
  if name in ('article:published_time','pubdate','publishdate','publish_date','datepublished','publish_time','publication_date','dc.date.issued','articledate','og:published_time'):
   v=full_date(meta.get('content')); 
   if v: return v
 for script in doc.select('script[type="application/ld+json"]'):
  try:
   obj=json.loads(script.get_text())
   def walk(x):
    if isinstance(x,dict):
     if x.get('datePublished'): yield x['datePublished']
     for v in x.values(): yield from walk(v)
    elif isinstance(x,list):
     for v in x: yield from walk(v)
   ds={full_date(v) for v in walk(obj)}-{''}
   if len(ds)==1: return next(iter(ds))
  except (ValueError,TypeError): pass
 for x in doc.select('.publish-time,.pubtime,.article-date,.news-date,.publish-date,.pubdate,#pubtime,#publishTime,time[itemprop="datePublished"],.article-info,.news-info'):
  v=x.get('datetime') or x.get_text(' ',strip=True)
  if len(v)<180 and not re.search('更新|修改|截止',v):
   d=full_date(v)
   if d: return d
 text=doc.get_text(' ',strip=True); pos=text.find(title)
 if pos>=0:
  m=re.search(label,text[pos+len(title):pos+len(title)+240])
  if m: return full_date(m[1])
 return ''

def listing_date(link):
 # Accept only dates in the same list item / table row, not nearby notices.
 for parent in (link,link.parent,link.find_parent(['li','tr'])):
  if parent is None: continue
  text=parent.get_text(' ',strip=True)
  if len(text)>350 or len(parent.find_all('a',href=True))>2: continue
  ds={full_date(m[0]) for m in re.finditer(FULL,text)}-{''}
  if len(ds)==1: return next(iter(ds))
 return ''

def extract(doc, hint, url, smart, listing_pub=''):
 heading=next((x.get_text(' ',strip=True) for x in doc.select('h1, h2.article-title, .article-title, .news-title, #title, .TRS_Editor + h1') if len(x.get_text(strip=True))>8), '')
 meta=doc.find('meta',property='og:title'); heading=heading or (meta.get('content','') if meta else '') or (doc.title.get_text(' ',strip=True) if doc.title else '')
 title=clean(heading or hint)
 if not eligible(title) or re.search(r'\.\.\.|…',title): raise ValueError('非申报通知或标题不完整: '+title)
 page_pub=publication_date(doc,title) or listing_pub
 for x in doc.select('script,style,nav,header,footer,aside,.breadcrumb,.related,.recommend'): x.decompose()
 body=doc.select_one('article, #article, #content, .article-content, .news-content, .TRS_Editor, .v_news_content, .wp_articlecontent, #vsb_content') or doc.body or doc
 # Separate block elements but preserve inline dates and sentence fragments.
 for node in body.select('br'): node.replace_with('\n')
 for node in body.select('p,li,tr,h2,h3,h4,div'):
  node.insert_before('\n'); node.append('\n')
 text=body.get_text('',strip=False)
 text=re.sub(r'(?<=\d)\s+(?=[年月日号])','',text)
 text=re.sub(r'(?<=[年月])\s+(?=\d)','',text)
 text=re.sub(r'[ \t]+',' ',text)
 if len(text)<80 or not re.search(r'申报|申请|提名|推荐|征集|受理|报名',text): raise ValueError('正文不足')
 # Keep paragraphs intact even when dates span adjacent HTML elements.
 text=re.sub(r'\n(?=\d{1,2}[月日]|\d{1,2}日)', '', text)
 a=smart('标题：'+title+'\n'+text,url)
 _,end,points=dates(text,page_pub)
 pub=page_pub
 # Page metadata is useful only if explicitly labeled publication time.
 if not pub:
  meta=doc.find('meta',property='article:published_time')
  if meta:
   try: pub=date.fromisoformat(meta.get('content','')[:10]).isoformat()
   except ValueError: pass
 a.update(title=canonical(title),originalTitle=title,published=pub,deadline=end,datePoints=points,needsReview=not(pub and end) or a.get('org')=='待核实')
 return a

def snapshot(a):
 return {k:copy.deepcopy(a[k]) for k in ('id','url','title','originalTitle','org','published','deadline','datePoints','noticeText','manual','needsReview','dateUnverified','reviewReason') if k in a}
def merge(rows):
 out=[]; groups={}
 # Protected groups are installed first and never merged into each other.
 protected={}; aliases={}
 for a in rows:
  if a.get('groupProtected'):
   for g in set(a.get('groupAliases',[]))|{groupkey(a['title'])}:
    if g: aliases.setdefault(g,set()).add(a['id'])
 for a in sorted(rows,key=lambda x:not x.get('groupProtected')):
  a=copy.deepcopy(a); a.setdefault('originalTitle',a['title']); a['title']=a['title'] if a.get('manual') else canonical(a['title']); a.setdefault('sources',[snapshot(a)])
  g=groupkey(a['title'])
  if a.get('groupProtected'):
   out.append(a); protected[a['id']]=a; continue
  targets=aliases.get(g,set())
  existing=protected.get(next(iter(targets))) if len(targets)==1 else groups.get(g) if g else None
  # Ambiguous split aliases remain separate; exact existing URLs are filtered by crawler.
  if existing is None: out.append(a); groups[g]=a if g else None; continue
  known={s['url'] for s in existing['sources']}
  existing['sources'].extend(s for s in a['sources'] if s['url'] not in known)
  existing['isNew']=existing.get('isNew',False) and a.get('isNew',False)
  existing['updated']=True
  if a.get('manual') and not existing.get('manual'):
   for k in ('title','org','level','category','published','deadline','manual','noticeText','datePoints'): 
    if k in a: existing[k]=a[k]
  if not existing.get('manual'):
   for k in ('org','level'):
    if existing.get(k) in ('','待核实',None) and a.get(k) not in ('','待核实',None): existing[k]=a[k]
   ds={s.get('deadline') for s in existing['sources'] if s.get('deadline')}
   # Preserve source-specific dates; a conflict is not a verified deadline.
   existing['deadline']=next(iter(ds)) if len(ds)==1 else ''
   existing['deadlineCandidates']=sorted(ds)
   ps=sorted({s.get('published') for s in existing['sources'] if s.get('published')})
   if ps: existing['published']=ps[-1]
   existing['dateConflict']=len(ds)>1
   existing['dateUnverified']=any(s.get('dateUnverified') for s in existing['sources'])
   existing['needsReview']=True
 return out
