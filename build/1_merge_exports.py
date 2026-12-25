"""Step 1: merge the Instagram exports, one folder per account in raw/, into build/out/{posts,music}.json (fixes mis-encoded text, dedupes by shortcode)."""
import os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=ROOT+"/build/out"; os.makedirs(OUT,exist_ok=True)
import json,re,collections,datetime
def fix(s):
    try: return s.encode('latin1').decode('utf8')
    except Exception: return s
def lv(d): 
    r={}
    for x in d:
        if 'label' in x: r.setdefault(x['label'],x.get('value',x.get('timestamp_value')))
        elif x.get('title'): r[x['title']]=x.get('dict',[])
        elif 'dict' in x: r['_items']=x['dict']
    return r
def post(d):
    r=lv(d); o={}
    for q in r.get('Owner') or []: o=lv(q['dict'])
    return dict(url=r.get('URL') or '',cap=fix(r.get('Caption') or ''),tags=[fix(lv(h['dict']).get('Name') or '') for h in r.get('Hashtags') or []],name=fix(o.get('Name') or ''),user=o.get('Username') or '',extra=[k for k in r if k not in('URL','Caption','Title','Hashtags','Owner','Brand partner')])
P={};M=[]
code=lambda u:(re.search(r'/(?:p|reel|tv)/([^/]+)',u) or [0,u])[1]
def add(p,acct,ts=None,col=None):
    c=code(p['url'])
    if not c: return
    q=P.setdefault(c,dict(p,id=c,accts=[],cols=[],ts=None))
    if not q['cap'] and p['cap']: q['cap']=p['cap']
    if acct not in q['accts']: q['accts'].append(acct)
    if ts: q['ts']=min(ts,q['ts'] or ts)
    if col and col not in q['cols']: q['cols'].append(col)
ex=collections.Counter()
for n in sorted((d for d in os.listdir(ROOT+'/raw') if os.path.isdir(ROOT+'/raw/'+d) and d[0]!='.'),key=lambda d:(d!='main',d)):  # main first when there is one
    b=ROOT+f'/raw/{n}/'
    load=lambda f:json.load(open(b+f,encoding='utf-8')) if os.path.exists(b+f) else []
    s=load('saved_posts.json')
    for x in s:
        p=post(x['label_values']); ex.update(p.pop('extra')); add(p,n,x['timestamp'])
    cs=load('saved_collections.json'); print(n,'posts',len(s),'collections',len(cs))
    for c in cs:
        r=lv(c['label_values']); it=[i for x in c['label_values'] if 'dict' in x for i in x['dict']]; nm=fix(r.get('Name') or '?')
        for i in it:
            p=post(i['dict']); ex.update(p.pop('extra')); add(p,n,None,f'{n}:{nm}')
    m=load('saved_music.json')
    for x in m:
        r=lv(x['label_values']); M.append(dict(t=fix(r.get('Title') or ''),a=fix(r.get('Artist') or ''),ts=x['timestamp'],acct=n))
    print('   music',len(m))
L=list(P.values())
json.dump(L,open(OUT+'/posts.json','w',encoding='utf-8'),ensure_ascii=False); json.dump(M,open(OUT+'/music.json','w',encoding='utf-8'),ensure_ascii=False)
print('unique posts',len(L))
