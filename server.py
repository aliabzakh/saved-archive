"""Local server for the app: serves app/, keeps marks in marks.db (SQLite) and forwards "Suggest something" to the Claude API.

    python3 server.py            # http://localhost:8123

Everything but suggestions needs only the standard library. For suggestions: `pip install anthropic`, and
ANTHROPIC_API_KEY in .env or the environment. Listens on this computer only."""
import json, os, re, sqlite3, sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('PORT', 8123))
DB = os.environ.get('MARKS_DB', ROOT + '/marks.db')
FIELDS = {'star': bool, 'done': bool, 'life': bool, 'note': str, 'place': str, 'status': str, 'why': str,
          'step': str, 'due': str, 'kind': str, 'price': str, 'verdict': str}
COVERS = os.environ.get('COVERS_DIR', ROOT + '/app/covers')  # one small JPEG per post, added from the "add covers" page
MODEL = 'claude-opus-5-6'
MAX_BODY = 200_000

def obj(**props):
    return {'type': 'object', 'properties': props, 'required': list(props), 'additionalProperties': False}
STR = {'type': 'string'}
SCHEMAS = {  # the two calls made by ask() in app/index.html
    'queries': obj(queries={'type': 'array', 'items': STR}),
    'picks': obj(picks={'type': 'array', 'items': obj(id=STR, why=STR)}),
}

def load_env():
    if os.path.exists(ROOT + '/.env'):
        for line in open(ROOT + '/.env', encoding='utf-8'):
            k, eq, v = line.strip().partition('=')
            if eq and not k.startswith('#') and v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))

lock = threading.Lock()
def db():
    c = sqlite3.connect(DB)
    c.execute('create table if not exists marks(id text primary key, data text not null, updated text not null default current_timestamp)')
    return c

def all_marks():
    c = db()
    try: return {i: json.loads(d) for i, d in c.execute('select id, data from marks')}
    finally: c.close()

def set_mark(id, m):
    c = db()
    try:
        with lock, c:
            c.execute('insert into marks(id, data) values(?, ?) on conflict(id) do update set data=excluded.data, updated=current_timestamp',
                      (id, json.dumps(m, ensure_ascii=False)))
    finally: c.close()

def suggest(step, prompt):
    import anthropic
    r = anthropic.Anthropic(timeout=60).beta.messages.create(
        model=MODEL, max_tokens=16000,
        output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMAS[step]}},
        betas=['server-side-fallback-2026-07-01'], fallbacks='default',
        messages=[{'role': 'user', 'content': prompt}])
    if r.stop_reason != 'end_turn': raise RuntimeError(f'no usable answer: {r.stop_reason}')
    return json.loads(''.join(b.text for b in r.content if b.type == 'text'))

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT + '/app', **k)

    def local(self):
        """Refuse other websites: the Host must be this computer, and so must the Origin when there is one."""
        ok = {f'localhost:{PORT}', f'127.0.0.1:{PORT}'}
        o = self.headers.get('Origin')
        if self.headers.get('Host') in ok and (o is None or o.removeprefix('http://') in ok): return True
        self.reply(403, {'error': 'local use only'}); return False

    def reply(self, code, data):
        b = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 < n <= MAX_BODY: raise ValueError('bad size')
        d = json.loads(self.rfile.read(n))
        if not isinstance(d, dict): raise ValueError('not an object')
        return d

    def end_headers(self):
        self.send_header('Cache-Control', 'no-cache'); super().end_headers()

    def do_GET(self):
        if not self.local(): return
        if self.path == '/api/marks': return self.reply(200, all_marks())
        if self.path == '/api/covers':
            return self.reply(200, sorted(f[:-4] for f in os.listdir(COVERS) if f.endswith('.jpg')) if os.path.isdir(COVERS) else [])
        super().do_GET()

    def do_HEAD(self):
        if self.local(): super().do_HEAD()

    def do_PUT(self):
        if not self.local(): return
        if self.path.startswith('/api/covers/'): return self.put_cover(self.path.removeprefix('/api/covers/'))
        id = unquote(self.path.removeprefix('/api/marks/'))
        try:
            m = self.body()
            if not self.path.startswith('/api/marks/') or not re.fullmatch(r'[\w-]{1,80}', id): raise ValueError('bad id')
            for k, v in m.items():
                if type(v) is not FIELDS.get(k) or v is not True and v is not False and len(v) > 2000: raise ValueError('bad field ' + k)
        except ValueError as e: return self.reply(400, {'error': str(e)})
        set_mark(id, m); self.reply(200, m)

    def put_cover(self, id):
        n = int(self.headers.get('Content-Length') or 0)
        if not re.fullmatch(r'[\w-]{1,80}', id) or not 0 < n <= MAX_BODY: return self.reply(400, {'error': 'bad request'})
        b = self.rfile.read(n)
        if b[:3] != b'\xff\xd8\xff': return self.reply(400, {'error': 'not a JPEG'})
        os.makedirs(COVERS, exist_ok=True)
        with open(f'{COVERS}/{id}.jpg', 'wb') as f: f.write(b)
        self.reply(200, {'id': id})

    def do_POST(self):
        if not self.local(): return
        if self.path != '/api/ask': return self.reply(404, {'error': 'not found'})
        try:
            d = self.body()
            if d.get('step') not in SCHEMAS or not isinstance(d.get('prompt'), str): raise ValueError('bad request')
        except ValueError as e: return self.reply(400, {'error': str(e)})
        try: self.reply(200, suggest(d['step'], d['prompt']))
        except Exception as e:  # the page falls back to keyword matching
            print('suggest failed:', type(e).__name__, e, file=sys.stderr)
            self.reply(503, {'error': 'Claude is not available'})

if __name__ == '__main__':
    load_env(); db().close()
    s = ThreadingHTTPServer(('127.0.0.1', PORT), H)
    print(f'My saves: http://localhost:{PORT}  (marks in {DB})')
    try: s.serve_forever()
    except KeyboardInterrupt: pass
