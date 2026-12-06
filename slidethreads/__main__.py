import argparse
import json
import mimetypes
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, unquote

from .deck import atomic, encode, ensure_init, initialize, local_file, require, revision, snapshot, validate
from .template_io import LIMIT, SUFFIXES, export_template, import_template
from . import annotations, github_sync

HERE = Path(__file__).resolve().parent


class Workspace:
    def __init__(self, root):
        self.root = root
        self.process = None
        self.lock = threading.Lock()
        self.ready = False

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()
            self.process = None

    def execute(self, path, source=None, setup=False):
        with self.lock:
            if setup:
                self.ready = False
            else:
                require(self.ready and self.process and self.process.poll() is None, 'Run deck initialization before executing cells.')
            if not self.process or self.process.poll() is not None:
                self.stop()
                subprocess.run(['uv', 'sync'], cwd=self.root, check=True, timeout=180)
                self.process = subprocess.Popen([self.root / '.venv/bin/python', '-u', HERE / 'worker.py'], cwd=self.root, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            self.process.stdin.write(json.dumps({'path': str(path), 'source': source, 'setup': setup}) + '\n')
            self.process.stdin.flush()
            result = json.loads(self.process.stdout.readline())
            if setup:
                require('error' not in result, result.get('error', 'Initialization failed'))
                self.ready = True
                return {'ready': True}
            return result


def serve(root, port):
    snapshot(root)
    ensure_init(root)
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
                    if path == '/api/annotations':
                        return self.send(annotations.read(root))
                    if path == '/api/deck':
                        return self.send({**snapshot(root), 'confirmInit': (root/github_sync.STATE).exists() and not workspace.ready})
                    if path == '/api/github/status':
                        return self.send(github_sync.status(root))
                    if path == '/api/code-files':
                        code = root / 'code'
                        return self.send(sorted(p.relative_to(root).as_posix() for p in code.rglob('*.py')
                                                if p.resolve().is_relative_to(code) and p.is_file() and p.resolve()!=code/'init.py'))
                    if path == '/api/images':
                        assets = root / 'assets'
                        return self.send(sorted(p.relative_to(root).as_posix() for p in assets.rglob('*')
                                                if p.resolve().is_relative_to(assets) and p.is_file()
                                                and p.suffix.lower() in SUFFIXES))
                    if path.startswith('/assets/'):
                        file = local_file(root, path[1:], 'assets')
                    elif path in ('/logo/SlideThreads_wide_dark.png', '/logo/SlideThreads.png'):
                        file = HERE.parent / path[1:]
                    elif path in ('/fonts/LiberationSans-Regular.ttf','/fonts/LiberationSerif-Regular.ttf','/fonts/LiberationMono-Regular.ttf','/fonts/LICENSE.txt'):
                        file = HERE / path[1:]
                    elif path in ('/', '/editor.js', '/templates.js', '/storyboard.js', '/graphics.js', '/python_highlight.js', '/inspector.js', '/banner.js', '/export.js', '/annotations.js', '/style.css'):
                        file = HERE / ('index.html' if path == '/' else path[1:])
                    else:
                        return self.send({}, status=404)
                    return self.send(file.read_bytes(), mimetypes.guess_type(file)[0] or 'application/octet-stream')
                length = int(self.headers['Content-Length'])
                require(0 < length <= (LIMIT if path == '/api/template/import' else 4_000_000), 'Request size exceeds limit')
                data = json.loads(self.rfile.read(length))
                if path == '/api/annotations':
                    with writes:
                        annotations.update(root,data)
                    return self.send({'saved':True})
                if path == '/api/initialize':
                    return self.send(workspace.execute(local_file(root, 'code/init.py', 'code'), setup=True))
                if path == '/api/github/sync':
                    with writes:
                        return self.send(github_sync.sync(root,data))
                if path == '/api/template/export':
                    return self.send(export_template(root, data['template']))
                if path == '/api/template/import':
                    with writes:
                        template = import_template(root, data)
                    return self.send(template)
                if path == '/api/source':
                    file = local_file(root, data['src'], 'code')
                    raw = file.read_bytes() if file.exists() else None
                    return self.send({'text': raw.decode('utf-8') if raw is not None else '',
                                      'revision': revision(raw) if raw is not None else None})
                if path == '/api/save':
                    raw = encode(validate(data['deck'], root))
                    with writes:
                        if revision((root/'deck.json').read_bytes()) != data['revision']:
                            return self.send({'error':'Deck changed on disk. Save a copy of your edits before reloading.'}, status=409)
                        files = {}
                        versions = {}
                        for src, edit in data.get('sources', {}).items():
                            file = local_file(root, src, 'code')
                            current = revision(file.read_bytes()) if file.exists() else None
                            if current != edit['revision']:
                                return self.send({'error':f'{src} changed on disk. Copy your draft before reloading.'}, status=409)
                            files[file] = edit['text'].encode('utf-8')
                            versions[src] = revision(files[file])
                        for file, content in files.items():
                            file.parent.mkdir(parents=True, exist_ok=True)
                            atomic(file, content)
                        atomic(root/'deck.json', raw)
                    return self.send({'revision': revision(raw), 'sources': versions})
                if path == '/api/render':
                    math = data['type'] == 'latex'
                    text = '\\[' + data['content'] + '\\]' if math else data['content']
                    out = subprocess.run(['pandoc', '-f', 'latex' if math else 'markdown-raw_html', '-t','html5','--mathml'], input=text, text=True, capture_output=True, check=True, timeout=10)
                    return self.send({'html':out.stdout})
                if path == '/api/run':
                    file = local_file(root, data['src'], 'code')
                    return self.send(workspace.execute(file, data.get('source')))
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
    parser.add_argument('folder', type=Path, nargs='?', help='Local deck directory (defaults to the repository name with --github)')
    parser.add_argument('--github', metavar='OWNER/REPO', help='Fetch a GitHub deck from its default branch before serving it; also accepts an HTTPS repository URL')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_intermixed_args()
    if args.github is not None:
        if args.action!='serve':parser.error('--github is only available with serve')
        try:
            repo=github_sync.github_source(args.github)
            folder=args.folder or Path(repo.split('/')[1])
            if folder.is_symlink():parser.error('Choose a local directory, not a symlink.')
            root=folder.resolve();github_sync.pull(root,repo)
        except (ValueError,OSError,subprocess.TimeoutExpired,AttributeError,TypeError) as exc:
            parser.exit(1,f'Could not open GitHub deck: {exc}\n')
    else:
        if args.folder is None:parser.error('folder is required without --github')
        root=args.folder.resolve()
    if args.action == 'init':
        initialize(root)
    elif args.action == 'serve':
        serve(root, args.port)
    else:
        snapshot(root)
        print('Valid slide layout')


if __name__ == '__main__':
    main()