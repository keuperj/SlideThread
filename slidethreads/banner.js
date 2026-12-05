'use strict';
for(const [id,label,path] of [
  ['reload','Reload files','M20 5v6h-6 M20 11a8 8 0 1 0-1 6'],
  ['save','Save','M3 3h15l3 3v15H3z M7 3v6h9V3 M7 21v-8h10v8'],
  ['exportSlides','Export slides','M12 2v13 M7 10l5 5 5-5 M3 16v5h18v-5'],
  ['rerunInit','Rerun code/init.py','M20 5v6h-6 M20 11a8 8 0 1 0-1 6 M10 8l5 4-5 4z'],
  ['githubSync','Sync to GitHub','M7 16a5 5 0 0 1-1-10 6 6 0 0 1 11-1 5.5 5.5 0 0 1 1 11 M12 21V10 M8 14l4-4 4 4'],
  ['present','Present','M3 4h18v13H3z M12 17v4 M7 21h10 M10 7l5 3-5 3z']]){
  const b=$(id),icon=svgNode('svg',{viewBox:'0 0 24 24','aria-hidden':'true'});
  icon.append(svgNode('path',{d:path,stroke:'currentColor',fill:'none','stroke-width':1.7,'stroke-linecap':'round','stroke-linejoin':'round'}));labelButton(b,label);b.append(icon);
}
let githubInfo=null,publishing=false;
const dialog=$('githubDialog'),mode=$('githubMode'),repo=$('githubRepo'),publishButton=$('githubPublish');
$('githubSync').onclick=async()=>{
  if(!deck)return;
  githubInfo=null;repo.value='';mode.value='existing';publishButton.textContent='Publish deck';mode.disabled=repo.disabled=publishButton.disabled=true;
  $('githubFiles').textContent='';$('githubCount').textContent='Files to publish';$('githubMessage').textContent='Checking GitHub connection…';dialog.showModal();
  try{
    const info=await api('github/status');githubInfo=info;
    $('githubMessage').textContent=!info.ready?info.message:dirty?'Save your edits before publishing.':info.message||`Signed in as ${info.account}. Review the destination and files.`;
    $('githubFiles').textContent=info.files.join('\n');$('githubCount').textContent=`Files to publish (${info.files.length})`;
    $('githubRepos').replaceChildren(...(info.repos||[]).map(r=>option(r.nameWithOwner,r.isPrivate?'Private':'Public')));
    repo.value=info.repo;mode.disabled=repo.disabled=!info.ready||!!info.repo;publishButton.disabled=!info.ready||dirty;
  }catch(err){$('githubMessage').textContent=err.message;}
};
mode.onchange=()=>{repo.value=mode.value==='create'?`${githubInfo.account}/`:'';publishButton.textContent=mode.value==='create'?'Create private repo and publish':'Publish deck';repo.focus();};
$('githubClose').onclick=()=>dialog.close();dialog.oncancel=e=>{if(publishing)e.preventDefault();};
$('githubForm').onsubmit=async e=>{
  e.preventDefault();if(!githubInfo?.ready||dirty||publishing)return;
  publishing=true;publishButton.disabled=$('githubClose').disabled=mode.disabled=repo.disabled=true;$('githubMessage').textContent='Syncing saved deck files…';
  try{
    const result=await api('github/sync',{repo:repo.value.trim(),create:mode.value==='create',revision});
    say(`${result.changed?'Synced':'Already up to date'} · ${result.repo} (${result.branch})`);dialog.close();
  }catch(err){$('githubMessage').textContent=err.message+' Close and reopen Sync to retry.';}
  finally{publishing=false;$('githubClose').disabled=false;}
};