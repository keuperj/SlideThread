"""Offline GitHub publishing tests. No account, password or network is needed."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from slidethreads import github_sync as sync
from slidethreads.deck import initialize, snapshot


class GithubSyncTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.dir=Path(tmp.name);self.root=self.dir/'deck';initialize(self.root)
        self.remote=self.dir/'remote.git';self.git('init','--bare','-b','main',self.remote)
        self.work=self.dir/'work';self.git('clone',self.remote,self.work)
        self.git('-C',self.work,'config','user.name','Local');self.git('-C',self.work,'config','user.email','local@example.invalid')
        self.write_remote('README.md','keep me')

    def git(self,*args):
        return subprocess.run(['git',*args],cwd=self.dir,capture_output=True,check=True).stdout.decode().strip()

    def write_remote(self,path,text):
        (self.work/path).write_text(text);self.git('-C',self.work,'add',path);self.git('-C',self.work,'commit','-m','test');self.git('-C',self.work,'push','origin','main')

    def test_roundtrip(self):
        r=self.root;(r/'code/demo.py').write_text('print(1)');(r/'assets/.secret').write_text('secret');(r/'assets/link').symlink_to(self.work/'README.md')
        blobs,changed=sync.publish(r,str(self.remote),'main',{});self.assertTrue(changed)
        self.assertEqual(set(blobs),{'deck.json','code/demo.py','pyproject.toml'})
        self.assertFalse(sync.publish(r,str(self.remote),'main',blobs)[1]);self.assertEqual(self.git('--git-dir',self.remote,'show','main:README.md'),'keep me')
        (r/'code/demo.py').unlink();blobs,_=sync.publish(r,str(self.remote),'main',blobs)
        self.assertNotIn('code/demo.py',self.git('--git-dir',self.remote,'ls-tree','-r','--name-only','main'))
        self.git('-C',self.work,'pull','--ff-only');self.write_remote('deck.json','remote edit')
        with self.assertRaisesRegex(ValueError,'Remote conflict'):sync.publish(r,str(self.remote),'main',blobs)
        self.assertEqual(self.git('--git-dir',self.remote,'show','main:deck.json'),'remote edit')

    def test_create_and_remember(self):
        req={'repo':'tester/demo','create':True,'revision':snapshot(self.root)['revision']}
        empty=self.dir/'empty.git';self.git('init','--bare',empty)
        real=sync.publish
        def fake_publish(root,url,branch,previous):
            self.assertEqual(url,'https://github.com/tester/demo.git');return real(root,str(empty),branch,previous)
        with patch.object(sync.shutil,'which',return_value='/usr/bin/tool'),patch.object(sync,'gh',side_effect=lambda *a,**k:'main' if a[-1]=='.default_branch' else 'tester') as gh,patch.object(sync,'publish',side_effect=fake_publish):
            self.assertTrue(sync.sync(self.root,req)['changed']);req['create']=False
            self.assertFalse(sync.sync(self.root,req)['changed']);self.assertIn(('repo','create','tester/demo','--private'),[c.args for c in gh.call_args_list])
            self.assertEqual(set(json.loads((self.root/sync.STATE).read_text())),{'repo','branch','blobs'})
            req['revision']='outdated'
            with self.assertRaisesRegex(ValueError,'changed on disk'):sync.sync(self.root,req)

    def test_missing_cli_and_parent_remote(self):
        self.git('init',self.dir);self.git('remote','add','origin','git@github.com:tester/parent.git')
        with patch.object(sync.shutil,'which',return_value=None):
            status=sync.status(self.root);self.assertFalse(status['ready']);self.assertFalse(status['repo'])
        self.git('init',self.root);self.git('-C',self.root,'remote','add','origin','git@github.com:tester/child.git')
        self.assertEqual(sync.binding(self.root)['repo'],'tester/child')


if __name__=='__main__':unittest.main()