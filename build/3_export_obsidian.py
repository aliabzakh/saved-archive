"""Optional backup: one Markdown note per post in obsidian/<section>/, with your marks from marks.db when there are any.

    python3 build/3_export_obsidian.py               # first export
    python3 build/3_export_obsidian.py --overwrite   # refresh; replaces edits made to these notes in Obsidian"""
import glob, json, os, re, sqlite3, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = ROOT + '/obsidian'
if os.path.exists(OUT) and '--overwrite' not in sys.argv: sys.exit('obsidian/ already exists. Add --overwrite to refresh it.')
M = {}
if os.path.exists(ROOT + '/marks.db'):
    c = sqlite3.connect(ROOT + '/marks.db'); M = {i: json.loads(d) for i, d in c.execute('select id, data from marks')}; c.close()
Q = lambda v: json.dumps(v, ensure_ascii=False)                     # JSON strings and lists are valid YAML
esc = lambda s: re.sub(r'([#\[\]<>`*_|$%=~])', r'\\\1', s)          # keep hashtags and symbols in captions as plain text
tag = lambda s: re.sub(r'[^\w-]+', '-', s).strip('-')
PREC = dict(x='exact spot', c='town or city', a='rough area', r='country or region only')
LISTS = json.load(open(ROOT + '/app/data/lists.json', encoding='utf-8')); PICKS = LISTS.get('picks', {})
n = 0
old = {f[:-4].rsplit('(', 1)[-1]: f for f in glob.glob(OUT + '/*/*.md') if f.endswith(').md')}  # notes from the last export, by post id
for p in json.load(open(ROOT + '/app/data/posts.json', encoding='utf-8')):
    m = M.get(p['id'], {}); l = p.get('l'); r = p.get('r')
    title = p['t'] or (l[0] if l else 'Untitled post by @' + (p['u'] or 'unknown'))
    url = f"https://www.instagram.com/{'reel' if p['k'] == 'r' else 'p'}/{p['id']}/"
    f = dict(title=title, link=url, author=p['u'], saved=p['d'], accounts=p['a'], collections=p['g'], tags=[tag(s) for s in p['s']],
             starred=bool(m.get('star')), done=bool(m.get('done')))
    if m.get('status', 'none') != 'none': f['status'] = 'to ' + m['status']
    if m.get('why'): f['why_useful'] = m['why']
    for k, v in dict(next_step='step', due='due', price='price').items():
        if m.get(v): f[k] = m[v]
    if l: f.update(place=l[0], country=l[1], location=[l[2], l[3]], precision=PREC[l[4]])
    elif m.get('place'): f['place'] = m['place']
    if l: f['type'] = l[5]
    if p.get('n'): f['stops'] = [s[0] for s in p['n']]
    if PICKS and {PICKS['section'], PICKS.get('also')} & set(p['s']): f['picked'] = bool(m.get('life', p.get('lf')))
    if p.get('x'): f['recipe_type'] = p['x']
    b = ['---', *(f'{k}: {Q(v)}' for k, v in f.items()), '---', '', '# ' + esc(title), '', f'[Open on Instagram]({url})', '']
    if m.get('note'): b += ['## My note', '', esc(m['note']), '']
    if p.get('n'): b += ['## Stops', '', *(f'- [{esc(s[0])}](https://www.google.com/maps/search/?api=1&query={s[2]},{s[3]}) ({s[5]})' for s in p['n']), '']
    if r:
        b += ['## Ingredients', '']
        for i in r['i']: b += ['', '### ' + esc(i[1:]), ''] if i[0] == '#' else ['- [ ] ' + esc(i)]
        b += ['', '## Method', '', *([f'{k}. {esc(s)}' for k, s in enumerate(r['s'], 1)] or ['Missing: the caption does not give the method.']), '']
    elif 'recipes' in p['s']: b += ['Missing: no ingredient list could be read from this caption.', '']
    b += ['## Caption', '', esc(p['c']) or 'This post has no caption.', '']
    name = re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f]', '', title).strip(' .')[:60].strip(' .')
    d = f"{OUT}/{p['s'][0]}"; os.makedirs(d, exist_ok=True)
    path = f"{d}/{name} ({p['id']}).md"
    if old.get(p['id'], path) != path: os.remove(old[p['id']])     # the title or section changed
    open(path, 'w', encoding='utf-8').write('\n'.join(b)); n += 1
print(n, 'notes in', OUT)
