"""Portable template files: versioned JSON with embedded, deck-local images."""
import base64
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from .deck import encode, local_file, require, revision, validate

LIMIT = 32 * 1024 * 1024
SUFFIXES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.svg', '.avif', '.bmp', '.ico'}


def checked(template, root):
    # Validate exactly as a deck master, without involving any destination slide IDs.
    stub = {'id': uuid4().hex, 'title': '', 'elements': []}
    validate({'version': 1, 'title': '', 'template': template, 'slides': [stub]}, root)
    return template


def image_fields(template):
    if 'backgroundImage' in template:
        yield template, 'backgroundImage'
    for element in template.get('elements', []):
        if element['type'] == 'image':
            yield element, 'src'


def export_template(root, template):
    checked(template, root)
    images = {}
    size = len(encode(template))
    for obj, key in image_fields(template):
        src = obj[key]
        if src in images:
            continue
        file = local_file(root, src, 'assets')
        require(file.suffix.lower() in SUFFIXES and file.is_file(), f'Missing or unsupported image: {src}')
        size += 4 * ((file.stat().st_size + 2) // 3)
        require(size < LIMIT, 'Template file exceeds 32 MiB')
        images[src] = base64.b64encode(file.read_bytes()).decode('ascii')
    return {'format': 'slidethreads-template', 'version': 1, 'template': template, 'images': images}


def import_template(root, package):
    require(isinstance(package, dict) and package.get('format') == 'slidethreads-template'
            and package.get('version') == 1, 'Not a supported SlideThreads template file')
    template = checked(deepcopy(package.get('template')), root)
    images = package.get('images')
    fields = list(image_fields(template))
    require(isinstance(images, dict) and set(images) == {obj[key] for obj, key in fields}, 'Template image manifest mismatch')
    files = {}
    paths = {}
    for src, data in images.items():
        suffix = Path(src).suffix.lower()
        require(suffix in SUFFIXES and isinstance(data, str), 'Unsupported template image')
        raw = base64.b64decode(data, validate=True)
        dst = f'assets/templates/{revision(raw)}{suffix}'
        file = local_file(root, dst, 'assets')
        require(not file.exists() or file.read_bytes() == raw, 'Template asset conflict')
        paths[src] = dst
        files[file] = raw
    # Validate every reference before creating any files. Never overwrite an existing asset.
    for file, raw in files.items():
        if not file.exists():
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open('xb') as f:
                f.write(raw)
    for obj, key in fields:
        obj[key] = paths[obj[key]]
    for element in template.get('elements', []):
        element['id'] = uuid4().hex
    return template