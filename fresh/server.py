"""Read-only loopback server for the AI OS dashboard sample or imported files."""
from __future__ import annotations

import argparse
import base64
import math
import re
import hashlib
import json
import mimetypes
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlsplit

BASE = Path(__file__).resolve().parent
STATIC = {'/': 'index.html', '/index.html': 'index.html',
          '/skins/night.css': 'skins/night.css', '/skins/live.css': 'skins/live.css',
          '/skins/orange-core.css': 'skins/orange-core.css',
          '/static/d3.min.js': 'static/d3.min.js', '/static/present.js': 'static/present.js',
          '/static/icon.svg': 'static/icon.svg', '/static/apple-touch-icon.png': 'static/apple-touch-icon.png'}
for font in ('fonts.css','Manrope.ttf','JetBrainsMono.ttf','BarlowCondensed-Medium.ttf','BarlowCondensed-SemiBold.ttf'):
    STATIC['/static/fonts/'+font] = 'static/fonts/'+font
STATIC.update({'/guides/cleanup.html':'guides/cleanup.html','/guides/import.html':'guides/import.html','/guides/update.html':'guides/update.html','/downloads/clean-up-macos.zip':'downloads/clean-up-macos.zip','/downloads/clean-up-windows.zip':'downloads/clean-up-windows.zip'})
MAX_TEXT = 256 * 1024



MAX_JSON = 16 * 1024 * 1024


def assert_unlinked(path: Path, root: Path) -> None:
    """Reject linked components beneath the chosen root, including Windows junctions."""
    path = path.absolute()
    root = root.resolve(strict=True)
    try:
        relative = path.relative_to(root)
    except ValueError:
        # macOS /var and /tmp are OS aliases. Normalize ancestors outside the
        # trusted root without resolving away links beneath that root.
        for ancestor in path.parents:
            if ancestor.resolve(strict=True) == root:
                relative = path.relative_to(ancestor)
                break
        else:
            raise ValueError('Path outside the chosen root')
    current = root
    for component in relative.parts:
        current = current / component
        info = current.lstat()
        if current.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Linked paths are not served')


def content_policy(body: bytes, content_type: str) -> str:
    hashes = []
    if content_type.startswith('text/html'):
        for code in re.findall(br'<script\b[^>]*>(.*?)</script\s*>', body, flags=re.I | re.S):
            if code.strip():
                normalized = code.replace(b'\r\n', b'\n').replace(b'\r', b'\n')
                hashes.append("'sha256-" + base64.b64encode(hashlib.sha256(normalized).digest()).decode('ascii') + "'")
    return ("default-src 'none'; script-src 'self' " + ' '.join(hashes) +
            "; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
            "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'; "
            "object-src 'none'; worker-src 'none'")


def reject_constant(value: str):
    raise ValueError('Nonfinite JSON number')


def read_json(path: Path) -> dict:
    assert_unlinked(path, BASE)
    if path.stat().st_size > MAX_JSON: raise ValueError('JSON file too large')
    with path.open('r', encoding='utf-8') as handle:
        data = json.load(handle, parse_constant=reject_constant)
    if not isinstance(data, dict):
        raise ValueError(f'Expected an object in {path.name}')
    return data


def read_brain(path: Path) -> dict:
    brain = read_json(path)
    if (not isinstance(brain.get('areas'),list) or not isinstance(brain.get('nodes'),list)
            or not isinstance(brain.get('links'),list) or not any(isinstance(n,dict) and n.get('id')=='root' for n in brain['nodes'])):
        raise ValueError('Brain schema is incomplete')
    if len(brain['nodes']) > 5000 or len(brain['links']) > 20000 or len(brain['areas']) > 2000:
        raise ValueError('Graph limits exceeded')
    if any(not isinstance(area,str) or len(area)>2048 for area in brain['areas']):
        raise ValueError('Invalid area')
    identifiers = set()
    for node in brain['nodes']:
        if not isinstance(node,dict) or not isinstance(node.get('id'),str) or node['id'] in identifiers:
            raise ValueError('Invalid or duplicate node')
        identifiers.add(node['id'])
        for name in ('id','label','kind','layer','area','path','note','model','host','schedule','event','effort','ts','last_ts','status','last_status','day'):
            value=node.get(name)
            if value is not None and (not isinstance(value,str) or len(value)>8192): raise ValueError('Invalid node text')
        for name in ('cost','cost_30d','runs_n','fail_n','missed_n','secs','deg'):
            value=node.get(name)
            if value is not None and (not isinstance(value,(int,float)) or not math.isfinite(value)): raise ValueError('Invalid node number')
    for edge in brain['links']:
        if not isinstance(edge,dict) or not isinstance(edge.get('s'),str) or not isinstance(edge.get('t'),str) or edge['s'] not in identifiers or edge['t'] not in identifiers:
            raise ValueError('Invalid graph edge')
    return brain


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64
    def __init__(self, address: tuple[str,int], data_dir: Path, file_root: Path):
        super().__init__(address, Handler)
        self.data_dir = data_dir
        self.file_root = file_root


class Handler(BaseHTTPRequestHandler):
    server: Server
    def _reply(self, status: int, body: bytes, content_type: str = 'text/plain; charset=utf-8', extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Permissions-Policy', 'microphone=(), camera=(), geolocation=()')
        self.send_header('Content-Security-Policy', content_policy(body, content_type))
        self.send_header('X-Frame-Options', 'DENY')
        for key,value in (extra or {}).items(): self.send_header(key,value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: object, extra: dict | None = None) -> None:
        self._reply(status, json.dumps(value, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8', extra)

    def _host_ok(self) -> bool:
        # Reject DNS rebinding requests even though the socket listens on loopback only.
        host = self.headers.get('Host','')
        allowed = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
        origin = self.headers.get('Origin')
        return (host in allowed and (origin is None or origin in {'http://' + name for name in allowed})
                and self.headers.get('Sec-Fetch-Site') != 'cross-site')

    def do_POST(self) -> None:
        self._json(403, {'error':'Read-only package. No runner or voice service is connected.'})

    def do_GET(self) -> None:
        if not self._host_ok():
            self._json(403, {'error':'Local host only.'}); return
        target = urlsplit(self.path)
        route = target.path
        if route in STATIC:
            path = BASE / STATIC[route]
            try: assert_unlinked(path, BASE)
            except (OSError,ValueError): self._reply(404,b'Not included in this edition.'); return
            if not path.is_file(): self._reply(404,b'Not included in this edition.'); return
            kind = mimetypes.guess_type(str(path))[0] or 'application/octet-stream'
            self._reply(200,path.read_bytes(),kind,{'Content-Disposition':'attachment; filename="'+path.name+'"'} if route.startswith('/downloads/') else None); return
        if route == '/api/brain':
            try:
                read_brain(self.server.data_dir/'brain.json')
                raw = (self.server.data_dir / 'brain.json').read_bytes()
            except (OSError,ValueError): self._json(503,{'error':'Brain data missing or invalid. See TROUBLESHOOTING.md.'}); return
            tag = '"' + hashlib.sha256(raw).hexdigest()[:16] + '"'
            if self.headers.get('If-None-Match') == tag:
                self._reply(304,b'',extra={'ETag':tag}); return
            self._reply(200,raw,'application/json; charset=utf-8',{'ETag':tag}); return
        if route == '/api/config':
            try: self._json(200,read_json(self.server.data_dir/'config.json'))
            except (OSError,ValueError): self._json(503,{'error':'Configuration missing or invalid.'})
            return
        if route == '/api/branding':
            name = 'AI OS'
            brand_file = BASE/'data'/'user'/'branding.json'
            try:
                if not brand_file.parent.is_symlink() and not brand_file.is_symlink():
                    value = read_json(brand_file).get('name')
                    if isinstance(value,str) and 1 <= len(value) <= 40 and not any(ord(c) < 32 or ord(c) == 127 for c in value):
                        name = value
            except (OSError,ValueError):
                pass
            self._json(200,{'name':name})
            return
        if route == '/api/panels':
            try: snapshot = read_json(self.server.data_dir/'panels.json')
            except (OSError,ValueError): snapshot = {'missing':True}
            routines = []
            if self.server.data_dir.name == 'sample':
                routines = [
                    {'name':name,'enabled':True,'manual_trigger':True,'state':'idle','host':'local','model':'sample','effort':'','manual':True,'fired_today':False,'next_fire':None,'last':None}
                    for name in ('weekly-review','organize-notes','draft-outline','check-links','index-files','archive-review')
                ]
            self._json(200, {'snapshot':snapshot,'data_mode':'sample' if self.server.data_dir.name=='sample' else 'local',
                             'runs':{'routines':routines,'feed':[],'today':{},'yesterday':{}},
                             'system':{'runner_last_tick':None,'sync_age_s':None,'sync_failed':False,'brain_generated':None,'head':'local'}})
            return
        if route == '/api/file':
            raw = parse_qs(target.query,keep_blank_values=True).get('path',[''])[0]
            rel = PurePosixPath(raw)
            if not raw or rel.is_absolute() or '..' in rel.parts or '\\' in raw or str(rel) != raw:
                self._json(403,{'error':'File path denied.'}); return
            try:
                brain = read_brain(self.server.data_dir/'brain.json')
                allowed = {n.get('path') for n in brain.get('nodes',[]) if n.get('kind') in {'note','memory','project','skill','routine','plan','spec','research','dash','script','vault','handoff'} and isinstance(n.get('path'),str)}
                if raw not in allowed: raise PermissionError
                root = self.server.file_root.resolve(strict=True)
                assert_unlinked(root / raw, root)
                file = (root / raw).resolve(strict=True)
                if not file.is_relative_to(root) or file.suffix.lower() not in {'.md','.txt'} or not file.is_file(): raise PermissionError
                if file.stat().st_size > MAX_TEXT: self._reply(413,b'Text file exceeds 256 KB.'); return
                content = file.read_bytes()
                content.decode('utf-8')
            except (PermissionError,FileNotFoundError,ValueError,UnicodeDecodeError,OSError):
                self._json(403,{'error':'Only listed UTF-8 text files inside the selected data folder can be opened.'}); return
            self._reply(200,content,'text/plain; charset=utf-8'); return
        self._reply(404,b'Not included in this edition.')

    def log_message(self, format: str, *args: object) -> None:
        # No persistent access log, and no query string (which could contain a file name).
        print('local request',self.command,urlsplit(self.path).path,file=sys.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description='Launch the local, read-only AI OS dashboard.')
    parser.add_argument('--user',action='store_true',help='Use a previously imported local workspace')
    parser.add_argument('--no-open',action='store_true',help='Print the URL without opening a browser')
    parser.add_argument('--port',type=int,default=18775,help='Loopback port, 0 selects an available port')
    args = parser.parse_args()
    if sys.version_info < (3, 11): parser.error('Python 3.11 or newer is required; use a maintained patched runtime')
    if args.port < 0 or args.port > 65535: parser.error('Port must be 0..65535')
    data_dir = BASE/'data'/('user' if args.user else 'sample')
    if args.user:
        try:
            config = read_json(data_dir/'source.json')
            file_root = Path(config['root']).expanduser().resolve(strict=True)
        except (OSError,ValueError,KeyError): parser.error('Run import_files.py first, then use --user')
    else: file_root = data_dir/'files'
    try:
        read_brain(data_dir/'brain.json')
    except (OSError,ValueError): parser.error('Brain data missing or invalid. See TROUBLESHOOTING.md')
    server = Server(('127.0.0.1',args.port),data_dir,file_root)
    url = f'http://127.0.0.1:{server.server_port}/'
    print(f'AI OS dashboard, read-only {"user" if args.user else "sample"} mode: {url}',flush=True)
    print('Press Ctrl+C to stop.',flush=True)
    if not args.no_open: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__ == '__main__': main()
