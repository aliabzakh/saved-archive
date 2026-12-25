"""Step 2: apply the hand-made files in source/ and write app/data/{posts,lists}.json. Every file in source/ is optional."""
import os,csv,glob
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT=ROOT+"/build/out"; SRC=ROOT+"/source"
import json,re,collections,datetime
def src(f): return open(SRC+'/'+f,encoding='utf-8') if os.path.exists(SRC+'/'+f) else []
P=json.load(open(OUT+'/posts.json',encoding='utf-8')); LOC={r['post_id']:[r['place'],r['country'],float(r['lat']),float(r['lng']),r['precision']] for r in csv.DictReader(src('locations.csv'))}; B={p['id']:p for p in P}
RT=dict(l.rstrip('\n').split('|',1) for l in src('recipe_titles.txt'))
# what each spot is: place (default), restaurant (cafes, bars and bakeries too), hotel or shop. By place name, or by post id for city-level posts
KIN=('place','restaurant','hotel','shop'); PK={}
for l in src('place_kinds.txt'):
    if l[0]!='#' and l.strip(): n,k=l.rstrip('\n').rsplit('|',1); assert k in KIN,l; PK[n]=k
for i,l in LOC.items(): l.append(PK.get(i) or PK.get(l[0],'place'))
# source/stops.csv: guides, hauls and trips, one row per stop
STOPS={}
for r in csv.DictReader(src('stops.csv')):
    assert r['post_id'] in B and r['kind'] in KIN and r['precision'] in 'xcar',r
    STOPS.setdefault(r['post_id'],[]).append([r['place'],r['country'],float(r['lat']),float(r['lng']),r['precision'],r['kind']])
# source/sections.json: which app section each Instagram collection belongs to, and hand-made exceptions by post id
CFG=json.loads(''.join(src('sections.json')) or '{}'); S=CFG.get('sections',{}); NAME=CFG.get('rename',{})
# an optional section of your own with hand-picked posts: {section, also, moved_out: {section: [ids]}, picks: [ids], and the texts shown in the app}
PS=CFG.get('picks_section',{}); PK1=PS.get('section'); YES=PS.get('picks',[]); MV={x:sec for sec,xs in PS.get('moved_out',{}).items() for x in xs}
qty=re.compile(r'^(\d|[½¼¾⅓⅔⅛]|(a|one|two|three|half) |pinch|handful|salt\b|juice of|zest)',re.I)
hi=re.compile(r'^\W*(ingredients?|what you.?ll need|you.?ll need|for the [\w &]+|[\w &]{2,30} ingredients)\b.{0,25}$',re.I)
hs=re.compile(r'^\W*(method|instructions?|directions?|steps?|how to( make)?|preparation|procedure|recipe steps)\b.{0,25}$',re.I)
verb=re.compile(r'^(add|mix|bake|preheat|heat|combine|whisk|stir|cook|fold|pour|place|cut|slice|chop|blend|season|serve|remove|let|in an? |bring|boil|roast|toss|spread|cream|melt|roll|transfer|once|cover|drain|prepare|peel|fill|top|drizzle|using|line|beat|marinate|rinse|soak|fry|simmer|assemble|then|repeat|set|allow|turn|divide|knead|sprinkle|garnish)\b',re.I)
def recipe(cap):
    ing=[];st=[];mode=None
    for raw in cap.split('\n'):
        l=re.sub(r'(^|\s)#\S+','',raw).strip()
        if not l: continue
        bul=bool(re.match(r'^[-•*·▪◦‣–✔️]+\s*',l)); x=re.sub(r'^[-•*·▪◦‣–✔️\s]+','',l).strip()
        if not x or re.match(r'^(follow|comment|save this|link in)\b',x,re.I): continue
        if hs.match(x): mode='s'; continue
        if hi.match(x) and len(x)<45:
            mode='i'
            if not re.match(r'^\W*ingredients?\W*$',x,re.I): ing.append('#'+x.strip(':* '))
            continue
        num=re.match(r'^(step\s*)?\d{1,2}\s*[.):️⃣]+\s*(?=\D)',x,re.I)
        if num and (mode!='i' or len(x)>45 ) : mode='s'; st.append(x[num.end():].strip()); continue
        if num and mode=='i': x=x[num.end():]
        if verb.match(x) and len(x)>22 and not qty.match(x): st.append(x); mode='s' if mode!='i' else mode; continue
        if mode!='s' and len(x)<95 and (qty.match(x) or mode=='i' ): ing.append(x); mode='i'; continue
        if mode=='s':
            if qty.match(x) and len(x)<60 and not bul==False: ing.append(x)
            elif len(x)>18: st.append(x)
            elif len(x)<40: ing.append('#'+x.strip(': ')) if x.endswith(':') else None
    real=[i for i in ing if i[0]!='#']
    if len(real)<3: return None
    while ing and ing[-1][0]=='#': ing.pop()
    return dict(i=ing[:60],s=st[:30])
KW=CFG.get('recipe_types',{})
def title(p):
    for l in p['cap'].split('\n'):
        l=re.sub(r'(^|\s)[#@]\S+','',l); l=re.sub(r'\s+',' ',l).strip(' .•·-*—_|')
        if len(re.findall(r'[^\W\d_]',l))>=3: 
            return l if len(l)<=88 else l[:85].rsplit(' ',1)[0]+'…'
    if p['tags']: return ' '.join('#'+t for t in p['tags'][:4])
    return ''
# source/practical.txt: what to do with each practical post (apply, try, buy, home, unclear) and a suggested next step
KINDS=('apply','try','buy','home','unclear'); PR={}
for l in src('practical.txt'):
    if l[0]!='#' and l.strip():
        i,k,s=l.rstrip('\n').split('|'); assert i in B and k in KINDS,l; PR[i]=(k,s)
def kind(g): return 'buy' if 'buy' in g else 'home' if 'home' in g else 'try'
SECTIONS=('places','recipes','music','watch','read','make','practical','life','misc')
out=[];moved=0;cnt=collections.Counter()
for p in sorted(P,key=lambda p:-(p['ts'] or 0)):
    cs=[c.split(':')[1].strip().lower() for c in p['cols']]; se=[]
    for c in cs:
        s=S.get(c,c if c in SECTIONS else 'misc')
        if s not in se: se.append(s)
    d=dict(id=p['id'],k='r' if '/reel/' in p['url'] else 'p',t=title(p),c=p['cap'].strip(),u=p['user'],d=datetime.datetime.fromtimestamp(p['ts'],datetime.timezone.utc).date().isoformat(),a=p['accts'])
    g=list(dict.fromkeys(NAME.get(c,c) for c in cs))
    if PK1 and PK1 in se:
        for s,x in MV.items():
            if p['id'].endswith(s): se=[x if q==PK1 else q for q in se]; d['mv']=1; moved+=1
        if any(p['id'].endswith(y) for y in YES): d['lf']=1
    if p['id'] in CFG.get('force_section',{}): se=[CFG['force_section'][p['id']]]
    d['g']=g; d['s']=se or ['misc']
    if p['id'] in LOC: d['l']=LOC[p['id']]
    if p['id'] in STOPS: d['n']=STOPS[p['id']]; d.setdefault('l',STOPS[p['id']][0])
    if 'recipes' in d['s']:
        if p['id'] in RT: d['t']=RT[p['id']]
        r=recipe(p['cap']); 
        if r: d['r']=r
        hay=(d['t']+' '+' '.join(p['tags'])+' '+(' '.join(r['i']) if r else p['cap'][:300])).lower(); th=d['t'].lower()
        d['x']=[k for k,v in KW.items() if re.search(r'\b(?:'+v+')',th)] or [k for k,v in KW.items() if re.search(r'\b(?:'+v+')',hay)][:2]
        cnt['full' if r and r['s'] else 'ing' if r else 'none']+=1
    if 'practical' in d['s']:
        k,step=PR.get(p['id'],(kind(g),'')); d['pk']=k
        if step: d['ps']=step
    out.append(d)
assert all('pk' in d for d in out if d['id'] in PR),'practical.txt has a post outside the practical section'
def lst(f):
    r=[]
    for l in src(f):
        a,b,i=l.rstrip('\n').split('|'); r.append([a,b,i.split()]); assert all(x in B for x in i.split()),l
    return r
def opps():
    r=[]
    for l in src('opportunities.txt'):
        if l[0]=='#' or not l.strip(): continue
        x=l.rstrip('\n').split('|'); assert len(x)==7 and x[6] in B,l
        if x[4]: datetime.date.fromisoformat(x[4])
        r.append(x)
    return r
def guides():
    r=[]
    for f in sorted(glob.glob(SRC+'/guides/*.txt')):
        g=dict(k=os.path.basename(f)[:-4],t='',n='',s=[])
        for l in open(f,encoding='utf-8'):
            l=l.rstrip('\n')
            if l.startswith('## '): g['s'].append([l[3:],[]])
            elif l.startswith('# '): g['t']=l[2:]
            elif l.startswith('> '): g['n']=l[2:]
            elif l.startswith('- '):
                x,i=l[2:].rsplit('|',1); assert all(j in B for j in i.split()),l; g['s'][-1][1].append([x,i.split()])
        r.append(g)
    return r
F=lst('films.txt')
for t in re.findall(r'^\d+\. (.+?)\s*$',B[CFG['film_list_post']]['cap'] if CFG.get('film_list_post') else '',re.M): F.append([t,CFG['film_list_label'],[CFG['film_list_post']]])
M=[];seen={}
for x in sorted(json.load(open(OUT+'/music.json',encoding='utf-8')),key=lambda x:-x['ts']):
    k=(x['t'].lower(),x['a'].lower())
    if x['t'] and k not in seen: seen[k]=1; M.append([x['t'],x['a'],datetime.datetime.fromtimestamp(x['ts'],datetime.timezone.utc).date().isoformat()])
o=ROOT+'/app/data/'; os.makedirs(o,exist_ok=True)
open(o+'posts.json','w',encoding='utf-8').write('[\n'+',\n'.join(json.dumps(x,ensure_ascii=False,separators=(',',':')) for x in out)+'\n]')
json.dump(dict(films=F,books=lst('books.txt'),songs=M,capsongs=lst('caption_songs.txt'),opps=opps(),guides=guides(),picks={k:v for k,v in PS.items() if k not in('picks','moved_out')},placeSets=CFG.get('place_sets',[]),placeFirst=CFG.get('place_first',{}),synonyms=CFG.get('search_synonyms',{})),open(o+'lists.json','w',encoding='utf-8'),ensure_ascii=False,indent=0)
print(len(out),'moved',moved,'lf',sum('lf' in x for x in out),cnt,collections.Counter(s for x in out for s in x['s']),'films',len(F))
print('practical',collections.Counter(x['pk'] for x in out if 'pk' in x),'with a step',sum('ps' in x for x in out))
