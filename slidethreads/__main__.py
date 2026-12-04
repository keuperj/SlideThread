import argparse
import json
import mimetypes
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote

from .deck import atomic, encode, initialize, local_file, require, revision, snapshot, validate

HERE = Path(__file__).resolve().parent


class Workspace:
    def __init__(self, root):
        self.root = root
        self.process = None
        self.lock = threading.Lock()

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()
            self.process = None

    def run(self, path):
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self.stop()
                subprocess.run(['uv', 'sync'], cwd=self.root, check=True, timeout=180)
                self.process = subprocess.Popen([self.root / '.venv/bin/python', '-u', HERE / 'worker.py'], cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            self.process.stdin.write(json.dumps(str(path)) + '\n')
            self.process.stdin.flush()
            return json.loads(self.process.stdout.readline())


def serve(root, port):
    snapshot(root)
    workspace = Workspace(root)
    writes = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def send(self, body, mime='application/json', status=200):
            raw = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cache-Control', 'no-store')
            if self.path.startswith('/assets/'):
                self.send_header('Content-Security-Policy', "sandbox; default-src 'none'; style-src 'unsafe-inline'")
            self.end_headers()
            self.wfile.write(raw)

        def dispatch(self, post):
            try:
                host = f'127.0.0.1:{self.server.server_port}'
                if self.headers.get('Host') != host or (post and (self.headers.get('Origin', 'http://' + host) != 'http://' + host or self.headers.get_content_type() != 'application/json')):
                    return self.send({'error':'Local JSON requests only'}, status=403)
                path = unquote(urlsplit(self.path).path)
                if not post:
                    if path == '/api/deck':
                        return self.send(snapshot(root))
                    if path.startswith('/assets/'):
                        file = local_file(root, path[1:], 'assets')
                    elif path in ('/', '/editor.js', '/style.css'):
                        file = HERE / ('index.html' if path == '/' else path[1:])
                    else:
                        return self.send({}, status=404)
                    return self.send(file.read_bytes(), mimetypes.guess_type(file)[0] or 'application/octet-stream')
                length = int(self.headers['Content-Length'])
                require(0 < length <= 4_000_000, 'Request size exceeds limit')
                data = json.loads(self.rfile.read(length))
                if path == '/api/save':
                    raw = encode(validate(data['deck'], root))
                    with writes:
                        if revision((root/'deck.json').read_bytes()) != data['revision']:
                            return self.send({'error':'Deck changed on disk. Save a copy of your edits before reloading.'}, status=409)
                        atomic(root/'deck.json', raw)
                    return self.send({'revision': revision(raw)})
                if path == '/api/render':
                    math = data['type'] == 'latex'
                    text = '\\[' + data['content'] + '\\]' if math else data['content']
                    out = subprocess.run(['pandoc', '-f', 'latex' if math else 'markdown-raw_html', '-t','html5','--mathml'], input=text, text=True, capture_output=True, check=True, timeout=10)
                    return self.send({'html':out.stdout})
                if path == '/api/run':
                    file = local_file(root, data['src'], 'code')
                    return self.send(workspace.run(file))
                return self.send({}, status=404)
            except Exception as exc:
                self.send({'error':str(exc)}, status=400)

        def do_GET(self):
            self.dispatch(False)

        def do_POST(self):
            self.dispatch(True)

    with ThreadingHTTPServer(('127.0.0.1', port), Handler) as server:
        print(f'SlideThreads: http://127.0.0.1:{server.server_port}', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            workspace.stop()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['init','serve','check'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    root = args.folder.resolve()
    if args.action == 'init':
        initialize(root)
    elif args.action == 'serve':
        serve(root, args.port)
    else:
        snapshot(root)
        print('Valid slide layout')


if __name__ == '__main__':
    main()