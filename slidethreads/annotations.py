"""Local-only presentation ink, independent of layout saves and publishing."""
import json
import re

from .deck import atomic, require


def location(root):
    path = root / 'annotations.json'
    require(not path.is_symlink(), 'Annotations must be a regular deck file')
    return path


def read(root):
    path = location(root)
    return json.loads(path.read_bytes()) if path.exists() else {'version': 1, 'slides': {}}


def update(root, data):
    path = location(root)
    if data.get('action') == 'clear':
        path.unlink(missing_ok=True)
        return
    require(data.get('action') == 'append', 'Unknown annotation action')
    slide, stroke = data.get('slide'), data.get('stroke')
    require(isinstance(slide,str) and re.fullmatch(r'[\w-]+',slide) and isinstance(stroke,dict), 'Invalid annotation')
    require(isinstance(stroke.get('id'),str) and re.fullmatch(r'[\w-]{1,80}',stroke['id']), 'Invalid stroke ID')
    require(isinstance(stroke.get('color'),str) and re.fullmatch(r'#[\da-fA-F]{6}',stroke['color']), 'Invalid pen color')
    require(type(stroke.get('width')) is int and 1 <= stroke['width'] <= 32, 'Invalid pen width')
    points = stroke.get('points')
    require(isinstance(points,list) and 1 <= len(points) <= 20000 and all(isinstance(p,list) and len(p)==2 and all(type(n) in (float,int) and 0<=n<=1 for n in p) for p in points), 'Invalid pen points')
    ink = read(root)
    strokes = ink['slides'].setdefault(slide,[])
    if not any(s['id']==stroke['id'] for s in strokes):
        strokes.append({k:stroke[k] for k in ('id','color','width','points')})
        atomic(path,json.dumps(ink,separators=(',',':')).encode())