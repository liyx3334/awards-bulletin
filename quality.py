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
 return t.strip(' :!。')
def groupkey(t):
 t=canonical(t)
 t=re.sub(r'[“”"《》\s]','',t)
 t=re.sub(r'(?:延期|补充)?(?:申报|提名|推荐|申请)(?:工作)?(?:通知|公告|指南)?$','',t)
 t=re.sub(r'^(?:申报|推荐|提名)','',t)
 # Require explicit award year or numbered edition; don't merge ambiguous evergreen calls.
 return t if re.search(r'20\d{2}年|第[一二三四五六七八九十\d]+届',t) else ''
D=r'(?:(20\d{2})\s*[年./-]\s*)?(\d{1,2})\s*[月./-]\s*(\d{1,2})\s*日?'
FULL=r'20\d{2}\s*[年./-]\s*\d{1,2}\s*[月./-]\s*\d{1,2}\s*日?'
def dates(text, publication=''):
 text=unicodedata.normalize('NFKC',text or '')
 def parse(m, year=None):
  try: return date(int(m[1] or year),int(m[2]),int(m[3])).isoformat()
  except (ValueError,TypeError): return ''
 pub=publication
 m=re.search(r'(?:发布(?:日期|时间)|发表时间|发布于)\s*:?\s*('+FULL+r')',text)
 if m and not pub: pub=parse(re.fullmatch(D,m[1]))
 # Only accept a dated organizational signature, not arbitrary last date.
 m=re.search(r'(?:学会|协会|联合会|基金会|科技厅|科技局|办公室|委员会)\s*('+FULL+r')\s*$',text.strip())
 if m: pub=parse(re.fullmatch(D,m[1])) or pub
 points=[]
 for clause in re.split(r'[。；;\n]',text):
  if not re.search(r'申报|申请|提名|推荐|报送|提交|寄送|寄出|发送|填报|上传|受理|报名|材料|延期|延长|截止',clause): continue
  matches=list(re.finditer(D,clause)); year=None
  for i,m in enumerate(matches):
   if m[1]: year=m[1]
   v=parse(m,year)
   if not v: continue
   before=clause[max(0,m.start()-45):m.start()]; after=clause[m.end():m.end()+45]
   if not (re.search(r'截止(?:日期|时间)?\s*(?:为|至)?\s*:?\s*$|(?:延期|延长)至\s*$|最迟(?:于)?\s*$|不晚于\s*$',before) or re.match(r'\s*(?:\d{1,2}[:时]\d{0,2}(?:分)?\s*)?(?:前|截止|止|后不再受理)',after) or (i>0 and re.search(r'(?:至|到|[-—~])\s*$',before))): continue
   kind='申报单位'
   if re.search(r'校内|学院内部|本校|各学院',clause): kind='内部截止'
   elif re.search(r'推荐单位|提名单位',clause) and re.search(r'审核|推荐|提名',clause): kind='推荐审核'
   elif re.search(r'纸质|寄送|邮寄|寄出',clause): kind='纸质材料'
   elif re.search(r'网上|系统|在线',clause): kind='网上申报'
   points.append(dict(date=v,type=kind,evidence=clause.strip()[:500]))
 points=list({(x['date'],x['type'],x['evidence']):x for x in points}.values())
 main=sorted({x['date'] for x in points if x['type'] in ('申报单位','网上申报','纸质材料')})
 return pub, (main[0] if main else ''),points

def extract(doc, hint, url, smart):
 heading=next((x.get_text(' ',strip=True) for x in doc.select('h1, h2.article-title, .article-title, .news-title, #title, .TRS_Editor + h1') if len(x.get_text(strip=True))>8), '')
 meta=doc.find('meta',property='og:title'); heading=heading or (meta.get('content','') if meta else '') or (doc.title.get_text(' ',strip=True) if doc.title else '')
 title=clean(heading or hint)
 if not eligible(title) or re.search(r'\.\.\.|…',title): raise ValueError('非申报通知或标题不完整: '+title)
 page_pub=''
 for x in doc.select('time[datetime], .publish-time, .pubtime, .article-date, .news-date, .publish-date'):
  value=x.get('datetime') or x.get_text(' ',strip=True); m=re.search(FULL,value)
  if m:
   page_pub=dates('发布日期:'+m[0])[0]; break
 for x in doc.select('script,style,nav,header,footer,aside,.breadcrumb,.related,.recommend'): x.decompose()
 body=doc.select_one('article, #article, #content, .article-content, .news-content, .TRS_Editor, .v_news_content, .wp_articlecontent, #vsb_content') or doc.body or doc
 text='\n'.join(body.stripped_strings)
 if len(text)<80 or not re.search(r'申报|申请|提名|推荐|征集|受理|报名',text): raise ValueError('正文不足')
 # Keep paragraphs intact even when dates span adjacent HTML elements.
 text=re.sub(r'\n(?=\d{1,2}[月日]|\d{1,2}日)', '', text)
 a=smart('标题：'+title+'\n'+text,url)
 pub,end,points=dates(text,page_pub)
 # Page metadata is useful only if explicitly labeled publication time.
 if not pub:
  meta=doc.find('meta',property='article:published_time')
  if meta:
   try: pub=date.fromisoformat(meta.get('content','')[:10]).isoformat()
   except ValueError: pass
 a.update(title=canonical(title),originalTitle=title,published=pub,deadline=end,datePoints=points,needsReview=not(pub and end) or a.get('org')=='待核实')
 return a

def snapshot(a):
 return {k:copy.deepcopy(a[k]) for k in ('id','url','title','originalTitle','org','published','deadline','datePoints','noticeText','manual','needsReview') if k in a}
def merge(rows):
 out=[]; groups={}
 for a in rows:
  a=copy.deepcopy(a); a.setdefault('originalTitle',a['title']); a['title']=canonical(a['title']); a.setdefault('sources',[snapshot(a)])
  g=groupkey(a['title']); existing=groups.get(g) if g else None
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
   existing['deadline']=next(iter(ds)) if len(ds)==1 else ''
   existing['dateConflict']=len(ds)>1
   existing['needsReview']=True
 return out
