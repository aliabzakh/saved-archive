"""Optional: make a private Spotify playlist of the saved songs and the songs named in captions, through your own Spotify developer app.

    python3 build/4_spotify_playlist.py match    # sign in, look every song up -> build/out/spotify_matches.csv
    python3 build/4_spotify_playlist.py create   # make the playlist from the rows marked "exact"

Needs SPOTIFY_CLIENT_ID in .env (no client secret) and http://127.0.0.1:8129/callback as a redirect URI of the app.
Only true matches are marked exact: same title, same artist, same version. The rest are listed, never substituted.
To accept a "check" row, change its status to exact in the CSV. "match" can be stopped and run again: it resumes."""
import base64, csv, hashlib, json, os, re, secrets, sys, time, unicodedata, webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get('SPOTIFY_OUT', ROOT + '/build/out')
ACCOUNTS = os.environ.get('SPOTIFY_ACCOUNTS', 'https://accounts.spotify.com')
API = os.environ.get('SPOTIFY_API', 'https://api.spotify.com/v1')
PORT = 8129
REDIRECT = f'http://127.0.0.1:{PORT}/callback'
SCOPE = 'playlist-modify-private'
TOKEN, MATCHES, STATE = OUT + '/spotify_token.json', OUT + '/spotify_matches.csv', OUT + '/spotify_playlist.json'
COLS = ['status', 'title', 'artist', 'found_title', 'found_artist', 'found_album', 'uri']
VERSION = r'remix|mix|live|acoustic|instrumental|karaoke|cover|sped|slowed|reverb|demo|edit|version|remaster(?:ed)?|nightcore|tribute|rework|bootleg|vip|session|orchestral|acapella|extended'
NEUTRAL = {'remaster', 'remastered'}  # the same recording

def client_id():
    v = os.environ.get('SPOTIFY_CLIENT_ID', '')
    if not v and os.path.exists(ROOT + '/.env'):
        for line in open(ROOT + '/.env', encoding='utf-8'):
            k, _, x = line.strip().partition('=')
            if k.strip() == 'SPOTIFY_CLIENT_ID': v = x.strip().strip('"\'')
    return v or sys.exit('Add SPOTIFY_CLIENT_ID=... to .env first.')

def save_private(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as f: json.dump(data, f)

def token_request(**form):
    r = json.load(urlopen(Request(ACCOUNTS + '/api/token', urlencode(form).encode()), timeout=30))
    r['expires_at'] = time.time() + r['expires_in'] - 60
    r.setdefault('refresh_token', form.get('refresh_token'))
    save_private(TOKEN, r)
    return r['access_token']

def sign_in():
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(16)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    got = {}
    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
            ok = u.path == '/callback' and secrets.compare_digest(q.get('state', ''), state)
            if ok: got.update(q)
            self.send_response(200 if ok else 400); self.send_header('Content-Type', 'text/plain'); self.end_headers()
            self.wfile.write(b'Done. You can close this tab.' if ok else b'Not a valid sign-in reply.')
        def log_message(self, *a): pass
    server = HTTPServer(('127.0.0.1', PORT), Callback); server.timeout = 5
    url = ACCOUNTS + '/authorize?' + urlencode(dict(client_id=client_id(), response_type='code', redirect_uri=REDIRECT,
        state=state, scope=SCOPE, code_challenge_method='S256', code_challenge=challenge))
    print('Approve the sign-in in your browser. If it did not open:\n' + url, flush=True)
    webbrowser.open(url)
    end = time.time() + 600
    while not got and time.time() < end: server.handle_request()
    server.server_close()
    if 'code' not in got: sys.exit('Sign-in not finished: ' + got.get('error', 'timed out'))
    return token_request(grant_type='authorization_code', code=got['code'], redirect_uri=REDIRECT,
                         client_id=client_id(), code_verifier=verifier)

def access_token():
    if os.path.exists(TOKEN):
        t = json.load(open(TOKEN))
        if t['expires_at'] > time.time(): return t['access_token']
        try: return token_request(grant_type='refresh_token', refresh_token=t['refresh_token'], client_id=client_id())
        except HTTPError as e:
            if e.code != 400: raise
    return sign_in()

def api(method, path, body=None, **params):
    url = API + path + ('?' + urlencode(params) if params else '')
    for _ in range(6):
        req = Request(url, json.dumps(body).encode() if body is not None else None, method=method,
                      headers={'Authorization': 'Bearer ' + access_token(), 'Content-Type': 'application/json'})
        try: return json.load(urlopen(req, timeout=30))
        except HTTPError as e:
            text = e.read().decode(errors='replace')
            wait = int(e.headers.get('Retry-After') or 5)
            if e.code == 429 and 'QUOTA_EXCEEDED' not in text and wait <= 60: time.sleep(wait + 1); continue
            if e.code == 429: sys.exit(f'Spotify says stop for now. Run this again in {wait // 60 + 1} minutes; progress is kept.')
            sys.exit(f'Spotify refused {method} {path}: {e.code} {text[:300]}')
    sys.exit('Spotify kept asking to slow down. Run this again later; progress is kept.')

def norm(s):
    s = unicodedata.normalize('NFKD', s.casefold().replace('&', ' and '))
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return ' '.join(re.sub(r"[^\w\s]|_", ' ', re.sub(r"['’`]", '', s)).split())

def split_title(t):
    """-> (title without credits or version notes, set of version words)"""
    parts = re.split(r'\s+-\s+|[(\[]', t)
    base, extra = [parts[0]], []
    for p in parts[1:]:
        if re.match(r'\s*(feat|ft|featuring|with)\b', p, re.I): continue
        (extra if re.search(rf'\b({VERSION})\b', p, re.I) else base).append(p)
    base = re.sub(r'\s(feat|ft|featuring)\b\.?.*', '', ' '.join(base), flags=re.I)
    words = set(norm(' '.join(extra)).split()) - NEUTRAL
    return norm(base), {w for w in words if not w.isdigit()}

def artists(s):
    whole = norm(s)
    return {whole} | {norm(x) for x in re.split(r',|&|;|/|\bfeat\.?|\bft\.?|\bx\b|\band\b', s, flags=re.I) if norm(x)}

def grade(title, artist, track):
    (a, av), (b, bv) = split_title(title), split_title(track['name'])
    names = {norm(x['name']) for x in track['artists']}
    same_artist = bool(artists(artist) & names)
    if a and a == b and av == bv and same_artist: return 2
    return 1 if same_artist and a and b and (a == b or a in b or b in a) else 0

def songs():
    """Saved songs, newest first, then the songs named in captions."""
    d = json.load(open(ROOT + '/app/data/lists.json', encoding='utf-8'))
    return list(dict.fromkeys((t, a) for t, a, *_ in d['songs'] + d['capsongs']))

def read_matches():
    return list(csv.DictReader(open(MATCHES, encoding='utf-8', newline=''))) if os.path.exists(MATCHES) else []

def write_matches(rows):
    with open(MATCHES + '.tmp', 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, COLS); w.writeheader(); w.writerows(rows)
    os.replace(MATCHES + '.tmp', MATCHES)

def look_up(title, artist):
    best, score = None, 0
    base = re.sub(r'\s*[(\[](feat|ft|with)\b.*?[)\]]', '', title, flags=re.I)
    clean = lambda s: s.replace('"', ' ')
    for q in (f'track:"{clean(base)}" artist:"{clean(artist)}"', f'{base} {artist}'):
        for t in api('GET', '/search', q=q, type='track', limit=10)['tracks']['items']:
            g = grade(title, artist, t) if t else 0
            if g > score: best, score = t, g
        if score == 2: break
    row = dict(status=('none', 'check', 'exact')[score], title=title, artist=artist)
    if best: row.update(found_title=best['name'], found_artist=', '.join(x['name'] for x in best['artists']),
                        found_album=best.get('album', {}).get('name', ''), uri=best['uri'])
    return row

def match():
    old = {(r['title'], r['artist']): r for r in read_matches()}
    todo, rows = songs(), []
    for n, key in enumerate(todo, 1):
        if key not in old:
            old[key] = look_up(*key)
            write_matches([old[k] for k in todo if k in old])
            time.sleep(0.3)
        rows.append(old[key])
        if n % 25 == 0: print(f'{n}/{len(todo)}', flush=True)
    write_matches(rows)
    print({s: sum(r['status'] == s for r in rows) for s in ('exact', 'check', 'none')}, '->', MATCHES)

def create():
    rows = read_matches() or sys.exit('Run "match" first.')
    uris = list(dict.fromkeys(r['uri'] for r in rows if r['status'] == 'exact' and r['uri']))
    st = json.load(open(STATE)) if os.path.exists(STATE) else None
    if not st:
        p = api('POST', '/me/playlists', dict(name='Saved on Instagram', public=False, description='Songs saved on Instagram, newest first, then songs named in saved posts.'))
        st = dict(id=p['id'], url=p.get('external_urls', {}).get('spotify', ''), added=[])
        save_private(STATE, st)
    new = [u for u in uris if u not in st['added']]
    for i in range(0, len(new), 100):
        api('POST', f"/playlists/{st['id']}/items", dict(uris=new[i:i + 100]))
        st['added'] += new[i:i + 100]; save_private(STATE, st)
    print(f"added {len(new)}, {len(st['added'])} in total: {st['url']}")

if __name__ == '__main__':
    {'match': match, 'create': create}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: sys.exit(__doc__))()
