"""Publish saved deck files without touching a user's Git index or working tree."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .deck import INIT_SOURCE, atomic, encode, require, revision, snapshot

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


def github_source(value):
    if value.startswith('https://github.com/'):
        value=value.removeprefix('https://github.com/').rstrip('/').removesuffix('.git')
    return repo_name(value)


def pull(root, repo):
    """Materialize just the deck, never checking out hooks, links or a remote environment."""
    repo=repo_name(repo)
    require(shutil.which('git'), 'Install Git to open a deck from GitHub.')
    require(not root.is_symlink() and (not root.exists() or root.is_dir()), 'Choose a local directory for the deck.')
    old={}
    if root.exists() and any(root.iterdir()):
        state=binding(root)
        require(state.get('repo','').lower()==repo.lower() and 'blobs' in state,
                'Destination is not a matching linked deck. Choose an empty or new folder.')
        old=state['blobs']
    with tempfile.TemporaryDirectory() as tmp:
        temp=Path(tmp);db=temp/'objects';stage=temp/'deck';stage.mkdir()
        git=['git','-c','core.hooksPath=/dev/null']
        if shutil.which('gh'):
            git+=['-c','credential.helper=','-c','credential.helper=!gh auth git-credential']
        command([*git,'clone','--bare','--depth=1','--single-branch','--no-tags',
                 f'https://github.com/{repo}.git',str(db)],cwd=temp,
                error='Could not fetch the GitHub repository. Check the name, network and access; for private decks use gh auth login --hostname github.com --web.')
        def read(*args,data=None):
            return command([*git,*args],cwd=db,data=data,error='Could not read the repository default branch. Is it empty?')
        branch=read('symbolic-ref','--short','HEAD').decode().strip()
        blobs={}
        for row in read('ls-tree','-r','-z','HEAD').split(b'\0'):
            if not row:continue
            meta,raw=row.split(b'\t',1);name=os.fsdecode(raw);mode,kind,oid=meta.decode().split()
            if not included(name) or kind!='blob' or mode not in ('100644','100755'):continue
            path=stage/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(read('cat-file','blob',oid));blobs[name]=oid
        require('deck.json' in blobs,'No regular deck.json at the root of the default branch.')
        snapshot(stage)
        # Check the whole destination before changing a single file, including additions/deletions.
        local={name:read('hash-object','--stdin',data=p.read_bytes()).decode().strip() for name,p in files(root).items()}
        # Serving a legacy remote creates an empty starter hook. It is not a user edit.
        hook=root/'code/init.py'
        if 'code/init.py' not in old and 'code/init.py' in local and hook.read_bytes()==INIT_SOURCE.encode():
            local.pop('code/init.py')
        require(local==old,'Local deck files have changed. Publish or back up your edits, or choose another folder.')
        for name in set(blobs)|set(old)|{'assets','code',STATE}:
            path=root/name
            require(path.resolve()==path and (not path.exists() or (path.is_dir() if name in ('assets','code') else path.is_file())),
                    f'Local path conflict at {name}. Choose another folder.')
            for parent in path.parents:
                if parent==root:break
                require(not parent.exists() or parent.is_dir(),f'Local path conflict at {name}.')
        for folder in ('assets','code'):(root/folder).mkdir(parents=True,exist_ok=True)
        for name,oid in blobs.items():
            if old.get(name)!=oid:
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);atomic(path,(stage/name).read_bytes())
        for name in old.keys()-blobs.keys():(root/name).unlink()
        atomic(root/STATE,encode({'repo':repo,'branch':branch,'blobs':blobs}))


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