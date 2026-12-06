import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path


from urllib.parse import urlsplit

KINDS = 'text rectangle ellipse arrow line leftBrace rightBrace emoji image video markdown latex python web'.split()
INIT_SOURCE = '# Shared deck setup: put imports and helper functions here.\n'


def ensure_init(root):
    path = local_file(root, 'code/init.py', 'code')
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('x') as out:
            out.write(INIT_SOURCE)
    except FileExistsError:
        require(path.is_file(), 'Expected a file at code/init.py')
    return path
TEMPLATE_KINDS = [kind for kind in KINDS if kind not in ('python', 'video', 'web')] + ['slideCounter', 'currentDate']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def local_file(root, name, directory):
    require(isinstance(name, str) and name.startswith(directory + '/'), f'Expected {directory}/ path')
    path = (root / name).resolve()
    require(path.is_relative_to(root / directory), 'Path outside deck area')
    return path


def validate(deck, root):
    require(deck.get('version') == 1 and isinstance(deck.get('title'), str), 'Expected version 1 and title')
    require(isinstance(deck.get('slides'), list) and deck['slides'], 'At least one slide required')
    ids = set()
    template = deck.get('template', {})
    require(isinstance(template, dict), 'Invalid template')
    if 'resolution' in template:
        size = template['resolution']
        require(isinstance(size, dict) and all(type(size.get(k)) is int and 160 <= size[k] <= 8192
                                                for k in ('width', 'height')), 'Resolution must be 160–8192 pixels per side')
    color = template.get('backgroundColor', '#ffffff')
    require(isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color), 'Expected #rrggbb background color')
    require(template.get('backgroundFit', 'cover') in ('cover', 'contain'), 'Invalid background fit')
    if 'backgroundImage' in template:
        local_file(root, template['backgroundImage'], 'assets')
    master = {'title':'Template', 'elements':template.get('elements', [])}
    for slide in [master, *deck['slides']]:
        require(isinstance(slide.get('title'), str) and isinstance(slide.get('elements'), list), 'Invalid slide')
        for item in (slide['elements'] if slide is master else [slide, *slide['elements']]):
            key = item.get('id')
            require(isinstance(key, str) and re.fullmatch(r'[\w-]+', key) and key not in ids, 'IDs must be unique')
            ids.add(key)
        for e in slide['elements']:
            require(e.get('type') in (TEMPLATE_KINDS if slide is master else KINDS), 'Unsupported element type for this layer')
            for key in ('x', 'y', 'w', 'h'):
                n = e.get(key)
                require(type(n) in (int, float) and math.isfinite(n) and (key in ('x','y') or n > 0), 'Invalid geometry')
            kind = e['type']
            if kind == 'web':
                url = e.get('url')
                require(isinstance(url,str) and not re.search(r'[\s\\\x00-\x1f\x7f]',url), 'Expected an absolute HTTP(S) web URL')
                parts = urlsplit(url)
                require(parts.scheme in ('http','https') and parts.username is None and parts.hostname and re.fullmatch(r'[A-Za-z0-9.:-]+',parts.hostname) and parts.port != 0, 'Expected an HTTP(S) web URL without credentials')
            if 'fontFamily' in e:
                require(kind in ('text','slideCounter','currentDate') and e['fontFamily'] in ('Liberation Sans','Liberation Serif','Liberation Mono'), 'Unsupported object font family')
            if kind == 'line' and 'endpoints' in e:
                points = e['endpoints']
                require(isinstance(points,list) and len(points)==2 and all(isinstance(p,list) and len(p)==2 and all(type(v) in (float,int) and 0<=v<=1 for v in p) for p in points), 'Expected two normalized line endpoints')
            if kind in ('leftBrace','rightBrace') and 'rotation' in e:
                require(type(e['rotation']) in (float,int) and math.isfinite(e['rotation']), 'Invalid brace rotation')
            if kind == 'emoji':
                require(isinstance(e.get('symbol'),str) and 0<len(e['symbol'])<=32, 'Expected a short emoji symbol')
            if 'cornerRadius' in e:
                radius = e['cornerRadius']
                require(kind == 'rectangle' and type(radius) in (int,float) and 0 <= radius <= 8192, 'Expected rectangle cornerRadius between 0 and 8192')
            for key, lo, hi in [('opacity',0,1),('strokeWidth',1,64),('borderWidth',0,64),('shadowX',-128,128),('shadowY',-128,128),('shadowBlur',0,64)]:
                if key in e:
                    require(type(e[key]) in (int,float) and lo <= e[key] <= hi, f'Invalid {key}: expected {lo}–{hi}')
            for key, choices in [('direction',('horizontal','vertical','up','down')),('heads',('none','start','end','both')),('lineStyle',('solid','dashed','dotted')),('borderStyle',('solid','dashed','dotted'))]:
                require(key not in e or e[key] in choices, f'Invalid {key}')
            for key in ('backdrop','borderColor','shadowColor'):
                require(key not in e or isinstance(e[key],str) and re.fullmatch(r'#[0-9a-fA-F]{6}',e[key]), f'Invalid {key}: expected #rrggbb')
            require('shadow' not in e or type(e['shadow']) is bool, 'Invalid shadow flag')
            if kind == 'python':
                require(e.get('presentation', 'output') in ('output', 'live', 'code'), 'Invalid Python presentation mode')
            if kind in ('text', 'markdown', 'latex'):
                require(isinstance(e.get('content'), str), 'Missing content')
            if kind in ('image', 'video', 'python'):
                local_file(root, e.get('src'), 'code' if kind == 'python' else 'assets')
    return deck


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def revision(raw):
    return hashlib.sha256(raw).hexdigest()


def atomic(path, raw):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(raw)
    os.replace(f.name, path)


def snapshot(root):
    raw = (root / 'deck.json').read_bytes()
    return {'deck': validate(json.loads(raw), root), 'revision': revision(raw)}


def initialize(root):
    root.mkdir(exist_ok=True, parents=True)
    require(not any(root.iterdir()), 'Choose an empty deck directory')
    (root / 'assets').mkdir()
    (root / 'code').mkdir()
    ensure_init(root)
    (root / 'pyproject.toml').write_text('[project]\nname = "slide-workspace"\nversion = "0.1.0"\nrequires-python = ">=3.10"\ndependencies = []\n')
    (root / 'deck.json').write_bytes(encode({'version': 1, 'title': root.name, 'slides': [{'id':'intro','title':'Opening','elements':[{'id':'heading','type':'text','content':root.name,'x':80,'y':190,'w':800,'h':120,'size':60}]}]}))