'use strict';
const inkLayer=$('inkLayer'),inkQueue=[];
let inkSlides=new Map(),inkMode='Pointer',inkStroke=null,inkReady=false,inkSaving=false,inkSession=0;
const inkHeight=()=>layoutWidth*resolution().height/resolution().width;
function inkMessage(text,retry=false){$('inkStatus').textContent=text;$('inkRetry').hidden=!retry;}
function setInkMode(mode){
  finishInk();inkMode=mode;inkLayer.dataset.tool=mode;
  for(const name of ['Pointer','Laser','Pen'])$('tool'+name).setAttribute('aria-pressed',String(name===mode));
  $('penSettings').hidden=mode!=='Pen';
}
for(const name of ['Pointer','Laser','Pen'])$('tool'+name).onclick=()=>setInkMode(name);
function inkPath(s){
  const path=svgNode('path',{fill:'none',stroke:s.color,'stroke-width':s.width,'stroke-linecap':'round','stroke-linejoin':'round'});
  const coords=s.points.map(([x,y])=>`${x*layoutWidth} ${y*inkHeight()}`);
  path.setAttribute('d','M'+coords.join(' L')+(coords.length===1?' l0 0':''));return path;
}
function renderInk(){
  inkLayer.setAttribute('viewBox',`0 0 ${layoutWidth} ${inkHeight()}`);
  inkLayer.replaceChildren(...(inkSlides.get(slide().id)||[]).map(inkPath));
}
async function saveInk(){
  if(inkSaving)return;inkSaving=true;
  try{
    while(inkQueue.length){inkMessage('Saving ink…');await api('annotations',inkQueue[0]);inkQueue.shift();}
    inkMessage('');
  }catch(err){inkMessage('Ink not saved: '+err.message,true);}finally{inkSaving=false;}
}
async function enterInk(){
  const session=++inkSession;setInkMode('Pointer');
  // Keep the optimistic local copy if a write is pending, including a failed write.
  if(inkQueue.length){saveInk();return;}
  inkReady=false;$('toolPen').disabled=$('inkClear').disabled=true;inkMessage('Loading ink…');
  try{const data=await api('annotations');if(session!==inkSession)return;
    inkSlides=new Map(Object.entries(data.slides));renderInk();inkReady=true;$('toolPen').disabled=$('inkClear').disabled=false;inkMessage('');
  }catch(err){if(session===inkSession)inkMessage('Cannot load ink: '+err.message,true);}
}
function leaveInk(){finishInk();++inkSession;setInkMode('Pointer');}
$('inkRetry').onclick=()=>inkReady?saveInk():enterInk();
$('inkClear').onclick=()=>{finishInk();inkSlides.clear();renderInk();inkQueue.push({action:'clear'});saveInk();};
function inkPoint(ev){const b=inkLayer.getBoundingClientRect();const unit=v=>Math.round(Math.max(0,Math.min(1,v))*100000)/100000;return [unit((ev.clientX-b.left)/b.width),unit((ev.clientY-b.top)/b.height)];}
inkLayer.onpointerdown=ev=>{
  if(inkMode!=='Pen'||!inkReady||inkStroke||ev.button!==0)return;
  ev.preventDefault();const p=inkPoint(ev),s={id:uid(),color:$('inkColor').value,width:Number($('inkWidth').value),points:[p]};
  const path=inkPath(s);inkLayer.append(path);inkStroke={s,path,pointer:ev.pointerId,slide:slide().id};inkLayer.setPointerCapture(ev.pointerId);
};
function extendInk(ev){
  if(!inkStroke||ev.pointerId!==inkStroke.pointer)return;
  const {s,path}=inkStroke,p=inkPoint(ev),last=s.points.at(-1);
  if((p[0]===last[0]&&p[1]===last[1])||s.points.length>=20000)return;
  s.points.push(p);path.setAttribute('d',path.getAttribute('d')+` L${p[0]*layoutWidth} ${p[1]*inkHeight()}`);
}
function finishInk(){
  if(!inkStroke)return;const {s,pointer,slide:id}=inkStroke;inkStroke=null;
  if(inkLayer.hasPointerCapture(pointer))inkLayer.releasePointerCapture(pointer);
  if(!inkSlides.has(id))inkSlides.set(id,[]);inkSlides.get(id).push(s);inkQueue.push({action:'append',slide:id,stroke:s});saveInk();
}
inkLayer.onpointermove=extendInk;
inkLayer.onpointerup=ev=>{if(inkStroke?.pointer===ev.pointerId){extendInk(ev);finishInk();}};
inkLayer.onpointercancel=inkLayer.onlostpointercapture=ev=>{if(inkStroke?.pointer===ev.pointerId)finishInk();};
window.addEventListener('beforeunload',ev=>{if(inkQueue.length||inkStroke){ev.preventDefault();ev.returnValue='';}});