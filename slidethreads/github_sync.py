"""Publish saved deck files without touching a user's Git index or working tree."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .deck import atomic, encode, require, revision

STATE = '.slidethreads-github.json'
REPO = r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}'
LOGIN = 'Install Git and GitHub CLI, then sign in from a terminal: gh auth login --hostname github.com --web'


def command(args, *, cwd=None, data=None, error='GitHub operation failed. Check connectivity and repository permissions.'):
    # Never relay CLI output on failure: it may contain credential or remote information.
    env = {**os.environ, 'GH_HOST':'github.com', 'GH_PROMPT_DISABLED':'1', 'GIT_TERMINAL_PROMPT':'0'}
    result = subprocess.run(args, cwd=cwd or tempfile.gettempdir(), input=data or b'', capture_output=True, env=env, timeout=120)
    require(result.returncode == 0, error)
    return result.stdout


def gh(*args, error=LOGIN):
    return command(['gh', *args], error=error).decode().strip()


def files(root):
    paths = [root/n for n in ('deck.json','pyproject.toml','uv.lock')]
    for folder in ('assets','code'):
        base = root/folder
        if base.is_symlink():
            continue
        for directory, dirs, names in os.walk(base):
            p = Path(directory)
            dirs[:] = [d for d in dirs if not d.startswith('.') and d != '__pycache__' and not (p/d).is_symlink()]
            paths.extend(p/n for n in names if not n.startswith('.') and (folder=='assets' or n.endswith('.py')))
    return {p.relative_to(root).as_posix():p for p in sorted(paths) if p.is_file() and not p.is_symlink()}


def repo_name(value):
    require(isinstance(value,str) and re.fullmatch(REPO,value) and value.split('/')[1] not in ('.','..'), 'Enter a GitHub repository as owner/name.')
    return value


def included(name):
    parts = name.split('/')
    return (name in ('deck.json','pyproject.toml','uv.lock') or
            (len(parts)>1 and parts[0] in ('assets','code') and
             all(p and not p.startswith('.') and p!='__pycache__' for p in parts) and
             (parts[0]=='assets' or name.endswith('.py'))))


def tree_blobs(raw):
    entries={}
    for row in raw.split(b'\0'):
        if row:
            meta,name=row.split(b'\t',1);entries[os.fsdecode(name)]=meta.decode().split()[2]
    return entries


def binding(root):
    path = root/STATE
    if path.exists():
        state = json.loads(path.read_text());repo_name(state['repo']);return state
    # Do not inherit an enclosing project repository when serving a nested deck.
    if (root/'.git').exists() and shutil.which('git'):
        try:
            origin = command(['git','config','--local','--get','remote.origin.url'],cwd=root).decode().strip()
            match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)('+REPO+r')', origin)
            if match:
                result={'repo':repo_name(match[1].removesuffix('.git'))}
                try:
                    base=tree_blobs(command(['git','ls-tree','-r','-z','HEAD'],cwd=root))
                    result['blobs']={k:v for k,v in base.items() if included(k)}
                except ValueError:
                    pass  # An initialized but not yet committed deck.
                return result
        except ValueError:
            pass
    return {}


def status(root):
    info = {'repo':binding(root).get('repo',''), 'files':list(files(root)), 'ready':False, 'message':LOGIN}
    if not shutil.which('git') or not shutil.which('gh'):return info
    try:
        info['account'] = gh('api','user','--jq','.login')
    except ValueError:
        return info
    info.update(ready=True,message='',repos=[])
    if not info['repo']:
        try:
            info['repos'] = json.loads(gh('repo','list','--limit','100','--json','nameWithOwner,isPrivate'))
        except ValueError:
            info['message'] = 'Repository listing unavailable. Enter owner/name instead.'
    return info


def publish(root, url, branch, previous):
    """Use a disposable bare repo. Preserve unrelated paths; refuse conflicts and non-fast-forwards."""
    require(branch and not branch.startswith('-'), 'Invalid destination branch')
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args,data=None,error='Git operation failed. Check repository permissions and branch rules.'):
            return command(['git','-c','credential.helper=','-c','credential.helper=!gh auth git-credential',
                            '-c','core.hooksPath=/dev/null',*args],cwd=tmp,data=data,error=error)
        git('init','--bare','-q'); ref='refs/heads/'+branch;git('check-ref-format',ref)
        head = git('ls-remote','--heads',url,ref).split()
        parent = None;remote = {}
        if head:
            git('fetch','--depth=1','--no-tags',url,ref);parent=git('rev-parse','FETCH_HEAD').decode().strip()
            git('read-tree',parent)
            remote=tree_blobs(git('ls-tree','-r','-z',parent))
        blobs={name:git('hash-object','-w','--stdin',data=p.read_bytes()).decode().strip() for name,p in files(root).items()}
        for name in set(previous)|set(blobs):
            require(included(name), 'Unexpected file in sync manifest.')
            before,now,wanted=previous.get(name),remote.get(name),blobs.get(name)
            require(now==wanted or now==before, f'Remote conflict at {name}. Reconcile the files before syncing.')
            if wanted and now is None:
                require(not any(p.startswith(name+'/') or name.startswith(p+'/') for p in remote),f'Remote path collision at {name}.')
            if now==wanted:continue
            if wanted:git('update-index','--add','--cacheinfo','100644',wanted,name)
            else:git('update-index','-z','--index-info',data=b'0 '+b'0'*40+b'\t'+os.fsencode(name)+b'\0')
        tree=git('write-tree').decode().strip()
        if parent and tree==git('rev-parse',parent+'^{tree}').decode().strip():return blobs,False
        commit=git('-c','user.name=SlideThreads','-c','user.email=slidethreads@users.noreply.github.com',
                   'commit-tree',tree,*(['-p',parent] if parent else []),'-m','Sync SlideThreads deck').decode().strip()
        git('push',url,commit+':'+ref,error='Push rejected. Check permissions, branch protection, or newer remote changes. No force push was attempted.')
        return blobs,True


def sync(root, data):
    require(shutil.which('gh') and shutil.which('git'),LOGIN)
    require(revision((root/'deck.json').read_bytes())==data.get('revision'),'Deck changed on disk. Reload before syncing.')
    state=binding(root); repo=repo_name(data.get('repo')); create=data.get('create') is True
    require(not state.get('repo') or (repo==state['repo'] and not create),'The linked repository changed. Reopen Sync.')
    gh('api','user','--jq','.login')
    if create:
        gh('repo','create',repo,'--private',error='Could not create the private repository. Check the owner, name, and permissions.')
        # Record successful creation even if the subsequent upload needs a retry.
        atomic(root/STATE,encode({'repo':repo}))
    branch=gh('api','repos/'+repo,'--jq','.default_branch',error='Repository not found or inaccessible. Check owner/name and GitHub CLI access.')
    require(state.get('branch',branch)==branch,'The repository default branch changed. Review the local sync binding.')
    blobs,changed=publish(root,'https://github.com/'+repo+'.git',branch,state.get('blobs',{}))
    atomic(root/STATE,encode({'repo':repo,'branch':branch,'blobs':blobs}))
    return {'repo':repo,'branch':branch,'changed':changed}