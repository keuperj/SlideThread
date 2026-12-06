'use strict';
const $ = id => document.getElementById(id), node = tag => document.createElement(tag);
const kinds = 'text rectangle ellipse arrow line leftBrace rightBrace emoji image video markdown latex python web'.split(' ');
const templateFields = new Map([['slideCounter','Slide counter'],['currentDate','Current date']]);
const supportsFont=e=>e.type==='text'||templateFields.has(e.type);
const fontFiles=new Map(['Sans','Serif','Mono'].map(name=>[`Liberation ${name}`,`fonts/Liberation${name}-Regular.ttf`]));
const fontFace=(name,url)=>`@font-face{font-family:"${name}";src:url("${url}") format("truetype")}`;
const fontCSS=node('style');fontCSS.textContent=Array.from(fontFiles,([name,path])=>fontFace(name,'/'+path)).join('\n');document.head.append(fontCSS);
const dateFormatter = new Intl.DateTimeFormat(undefined,{dateStyle:'medium'});
const outputs = new Map(), renders = new Map();
const sources = new Map(), running = new Set();
const presenting = () => document.body.classList.contains('present');
let liveOutputs = new Map();
const visibleOutput = e => (presenting() && e.presentation==='live' ? liveOutputs : outputs).get(e.id);
let deck, revision, index = 0, selected, dirty = false, change = 0;
const slide = () => deck.slides[index], uid = () => crypto.randomUUID();
let templateEditing=false, images=[];
const master=()=>deck.template??{}, elements=()=>templateEditing?(master().elements??[]):slide().elements;
const resolution=()=>deck?.template?.resolution??{width:1920,height:1080};
const layoutWidth=960;
const assetUrl=src=>'/'+src.split('/').map(encodeURIComponent).join('/');
const say = text => $('status').textContent = text;
const changed = () => { dirty = true; change++; say('Unsaved edits'); queueStoryboard(); };
async function api(name, body) {
  const res = await fetch('/api/' + name, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const value = await res.json(); if (!res.ok) throw Error(value.error); return value;
}
function option(value, text) { return new Option(text,value); }
function jump(i) { if(presenting())finishInk();templateEditing=false;index = Math.max(0,Math.min(deck.slides.length-1,i)); selected=null; draw(); }
function fit() {
  const stage=$('stage'), pad=document.body.classList.contains('present') ? 0 : 44;
  const {width,height}=resolution(), scale=Math.max(.01,Math.min((stage.clientWidth-pad)/width,(stage.clientHeight-pad*2)/height));
  Object.assign($('canvas').style,{width:width+'px',height:height+'px',transform:`scale(${scale})`});
  Object.assign($('layout').style,{height:height*layoutWidth/width+'px',transform:`scale(${width/layoutWidth})`});
  $('frame').style.width=width*scale+'px'; $('frame').style.height=height*scale+'px';
  $('dimensions').textContent=`${width} × ${height}`;
}
function frame(html, scripts=false) {
  const f=node('iframe'); f.setAttribute('sandbox',scripts?'allow-scripts':''); f.title=scripts?'Interactive Python output':'Rendered content';
  f.srcdoc=html; return f;
}
function removeSelectedObject(){
  if(!deck||presenting()||!selected)return;
  const list=elements(),at=list.findIndex(e=>e.id===selected);
  if(at<0)return;
  list.splice(at,1);selected=null;changed();draw();
}
function duplicateObject(e){
  const list=elements(),i=list.indexOf(e);if(i<0)return;
  const copy=structuredClone(e);copy.id=uid();copy.x+=12;copy.y+=12;
  list.splice(i+1,0,copy);selected=copy.id;changed();draw();
}
function moveObject(e,to){
  const list=elements(),i=list.indexOf(e);if(i<0||to<0||to>=list.length||to===i)return;
  list.splice(i,1);list.splice(to,0,e);changed();draw();
}
function selectObject(e) {
  if(selected===e.id)return;
  selected=e.id; $('objects').value=e.id; properties(e);
  for(const b of $('layout').children)b.classList.toggle('selected',b.dataset.id===e.id);
}
function handle(b,e,resize) {
  const h=node('button'); h.className='handle '+(resize?'resize':'move');
  h.title=resize?'Resize object':'Move object'; h.textContent=resize?'↘':'✥'; b.append(h);
  h.onpointerdown=ev=>{
    if(ev.button!==0)return; ev.preventDefault(); h.setPointerCapture(ev.pointerId);
    const scale=$('layout').getBoundingClientRect().width/layoutWidth;
    const [a,z]=resize?['w','h']:['x','y'], startA=e[a],startZ=e[z];
    h.onpointermove=p=>{
      const value=(start,delta)=>Math.max(resize?1:-Infinity,Math.round(start+delta/scale));
      e[a]=value(startA,p.clientX-ev.clientX); e[z]=value(startZ,p.clientY-ev.clientY);
      b.style[resize?'width':'left']=e[a]+'px'; b.style[resize?'height':'top']=e[z]+'px';
      if(resize&&isGraphic(e)){b.querySelector('.object-view').replaceChildren(graphic(e));if(e.type==='line')positionEndpoints(b,e);}
      properties(e);changed();
    };
    h.onlostpointercapture=()=>{h.onpointermove=null;};
  };
}
function positionEndpoints(box,e){
  linePoints(e).forEach(([x,y],i)=>Object.assign(box.querySelectorAll('.endpoint')[i].style,{left:x+'px',top:y+'px'}));
}
function endpointHandles(box,e){
  for(const i of [0,1]){
    const h=node('button');h.className='handle endpoint';labelButton(h,i?'Move line end':'Move line start');box.append(h);
    h.onpointerdown=ev=>{
      if(ev.button!==0)return;ev.preventDefault();h.setPointerCapture(ev.pointerId);
      const points=linePoints(e).map(([x,y])=>[x+e.x,y+e.y]),origin=points[i],scale=$('layout').getBoundingClientRect().width/layoutWidth;
      h.onpointermove=p=>{
        points[i]=[origin[0]+(p.clientX-ev.clientX)/scale,origin[1]+(p.clientY-ev.clientY)/scale];
        const [a,b]=points,pad=(e.strokeWidth??3)*2+1;
        e.x=Math.min(a[0],b[0])-pad;e.y=Math.min(a[1],b[1])-pad;e.w=Math.abs(a[0]-b[0])+2*pad;e.h=Math.abs(a[1]-b[1])+2*pad;
        e.endpoints=points.map(([x,y])=>[(x-e.x)/e.w,(y-e.y)/e.h]);delete e.direction;
        Object.assign(box.style,{left:e.x+'px',top:e.y+'px',width:e.w+'px',height:e.h+'px'});
        box.querySelector('.object-view').replaceChildren(graphic(e));positionEndpoints(box,e);properties(e);changed();
      };h.onlostpointercapture=()=>{h.onpointermove=null;};
    };
  }positionEndpoints(box,e);
}
function sourceFor(src) {
  if(!sources.has(src)) {
    const doc={};sources.set(src,doc);
    doc.ready=api('source',{src}).then(r=>Object.assign(doc,r,{saved:r.text}));
  }
  return sources.get(src);
}
function showOutput(box,out) {
  box.replaceChildren();box.hidden=!out;if(!out)return;
  if(out.text||out.error){const pre=node('pre');pre.textContent=(out.text||'')+(out.error||'');box.append(pre);}
  if(out.html)box.append(frame(out.html,true));
}
async function runCell(e) {
  if(e.presentation==='code')return;
  if(!initialized){say('Initialize the deck workspace before running cells.');return;}
  if(running.has(e.id))return;running.add(e.id);
  const src=e.src, session=deck, live=presenting() && e.presentation==='live' ? liveOutputs : null;
  try {
    say('Running Python…');const doc=await sourceFor(src).ready;
    if(e.presentation==='code')return;
    const out=await api('run',{src,source:doc.text});
    if(deck!==session||e.src!==src)return;
    outputs.set(e.id,out);
    queueStoryboard();
    if(live)live.set(e.id,out);
    const view=$('canvas').querySelector(`[data-id="${CSS.escape(e.id)}"] .output`);
    if(view)showOutput(view,visibleOutput(e));
    say(out.error?'Cell failed':dirty?'Cell finished · unsaved edits':'Cell finished');
  } catch(err){say(err.message);} finally {running.delete(e.id);}
}
function pythonBox(b,e) {
  b.classList.add('python');const out=node('div');out.className='output';
  const editing=!presenting(),onlyCode=e.presentation==='code';
  if(onlyCode&&!editing){
    const pre=node('pre');pre.className='code-listing';b.append(pre);
    sourceFor(e.src).ready.then(doc=>highlightPython(pre,doc.text)).catch(err=>{pre.textContent=err.message;});return;
  }
  if(editing || e.presentation==='live') {
    const code=node('textarea'), pane=node('div'), play=node('button');pane.className='code-pane';
    const pre=node('pre');pre.className='code-highlight';pre.setAttribute('aria-hidden','true');code.wrap='off';
    code.onscroll=()=>{pre.scrollTop=code.scrollTop;pre.scrollLeft=code.scrollLeft;};
    code.setAttribute('aria-label','Python code: '+e.src);code.spellcheck=false;code.disabled=true;
    play.className='play';play.title='Run Python (Shift+Enter)';play.setAttribute('aria-label',play.title);play.textContent='▶';play.disabled=true;
    pane.append(pre,code);if(!onlyCode)pane.append(play);b.append(pane);sourceFor(e.src).ready.then(doc=>{
      code.value=doc.text;code.disabled=false;play.disabled=false;code.dataset.src=e.src;
      highlightedInput(code,pre,doc.text);
      code.oninput=()=>{doc.text=code.value;changed();for(const peer of $('canvas').querySelectorAll('textarea[data-src]'))if(peer.dataset.src===e.src){if(peer!==code)peer.value=doc.text;highlightedInput(peer,peer.previousElementSibling,doc.text);}};
      code.onkeydown=ev=>{if(ev.shiftKey&&ev.key==='Enter'&&!ev.isComposing){ev.preventDefault();if(!onlyCode&&!ev.repeat)runCell(e);}};
      play.onclick=()=>runCell(e);
    }).catch(err=>{code.placeholder=err.message;say(err.message);});
  }
  if(!onlyCode){b.append(out);showOutput(out,visibleOutput(e));}
}
function objectView(b,e) {
    appearance(b,e);
    if(e.type==='text') b.textContent=e.content;
    else if(e.type==='slideCounter') b.textContent=`${index+1} / ${deck.slides.length}`;
    else if(e.type==='currentDate') {b.dataset.currentDate='';b.textContent=dateFormatter.format(new Date());}
    else if(e.type==='web')b.append(webView(document,e.url));
    else if(isGraphic(e))b.append(graphic(e));
    else if(['image','video'].includes(e.type)) {
      const m=node(e.type==='image'?'img':'video'); m.src=assetUrl(e.src); m.controls=true; b.append(m);
    } else if(e.type==='python') {
      pythonBox(b,e);
    } else {
      const key=JSON.stringify([e.type,e.content]);
      if(!renders.has(key)) renders.set(key,api('render',{type:e.type,content:e.content}));
      renders.get(key).then(r=>b.append(frame(markupDocument(r.html,e)))).catch(err=>{b.textContent=err.message;renders.delete(key);});
    }
}
function inlineEdit(view,e) {
  if(e.type==='web'){editWebURL(e.url,url=>{e.url=url;changed();draw();});return;}
  if(view.querySelector('.inline-edit'))return;
  const key='content' in e?'content':'src' in e?'src':'color';
  const input=node(key==='content'?'textarea':'input');input.className='inline-edit';
  if(key==='color' && /^#[0-9a-f]{6}$/i.test(e.color||'#65a484'))input.type='color';
  input.setAttribute('aria-label',`${e.type} ${key}`);input.value=e[key]??'#65a484';
  // Detach the preview so a pending Markdown render cannot cover the editor.
  const holder=view.parentNode;view.remove();holder.prepend(input);input.focus();
  input.oninput=()=>{e[key]=input.value;changed();properties(e);};
  input.onkeydown=ev=>{if(ev.key==='Escape'||(ev.key==='Enter'&&(key!=='content'||ev.shiftKey||ev.ctrlKey||ev.metaKey))){ev.preventDefault();ev.stopPropagation();holder.focus();}};
  input.onblur=()=>{const fresh=node('div');fresh.className='object-view';input.replaceWith(fresh);objectView(fresh,e);};
}
function paint() {
  const c=$('canvas'),layer=$('layout');layer.replaceChildren();
  const t=master();
  Object.assign(c.style,{backgroundColor:t.backgroundColor||'#ffffff',backgroundImage:t.backgroundImage?`url("${assetUrl(t.backgroundImage)}")`:'none',backgroundSize:t.backgroundFit||'cover',backgroundPosition:'center',backgroundRepeat:'no-repeat'});
  function paintObject(e,locked){
    const b=node('div'),view=node('div');view.className='object-view';b.dataset.id=e.id;
    b.className='obj'+(selected===e.id&&!presenting()?' selected':'');
    Object.assign(b.style,{left:e.x+'px',top:e.y+'px',width:e.w+'px',height:e.h+'px',fontSize:(e.size||30)+'px',color:e.color||''});
    if(fontFiles.has(e.fontFamily))b.style.fontFamily=e.fontFamily;
    if(isBrace(e))b.style.transform=`rotate(${e.rotation||0}deg)`;
    layer.append(b);b.append(view);objectView(view,e);
    if(locked){b.classList.add('template-object');b.inert=true;}
    if(!presenting() && !locked){
      b.tabIndex=0;b.title=templateFields.has(e.type)?'Automatic field · select to style':e.type==='python'?'Edit Python directly':'Double-click to edit';
      b.onpointerdown=ev=>{if(ev.button===0)selectObject(e);};b.onfocusin=()=>selectObject(e);
      const edit=()=>{if(templateFields.has(e.type))return;if(e.type==='emoji'){openEmojiPicker(symbol=>{e.symbol=symbol;changed();draw();});return;}if(e.type==='python')b.querySelector('textarea')?.focus();else if(b.firstChild.classList.contains('object-view'))inlineEdit(b.firstChild,e);};
      b.ondblclick=ev=>{if(!ev.target.closest('button,input,textarea'))edit();};
      b.onkeydown=ev=>{if(ev.target===b&&ev.key==='Enter'&&!ev.shiftKey&&!ev.repeat){ev.preventDefault();edit();}};
      handle(b,e,false);handle(b,e,true);
      if(e.type==='line'){b.classList.add('line-object');endpointHandles(b,e);}
    }
  }
  if(!templateEditing)for(const e of t.elements??[])paintObject(e,true);
  for(const e of elements())paintObject(e,false);
}
function properties(e) {
  const box=$('properties'); box.replaceChildren(); if(!e)return;
  const field=(key,parent=box)=>{
    const label=node('label'), el=node(key==='content'?'textarea':'input'); label.textContent=key;
    const numeric=['x','y','w','h','size'].includes(key); if(numeric) el.type='number';
    el.value=e[key]??(key==='size'?30:''); el.oninput=()=>{let v=numeric?el.valueAsNumber:el.value;
      if(numeric && (!Number.isFinite(v)||(['w','h','size'].includes(key)&&v<=0)))return;
      e[key]=v;changed();paint();};
    el.onkeydown=ev=>{if(ev.shiftKey&&ev.key==='Enter'){ev.preventDefault();el.blur();}};
    label.append(el);parent.append(label);
  };
  const grid=node('div');grid.className='grid';box.append(grid);['x','y','w','h'].forEach(k=>field(k,grid));
  if('content' in e) field('content'); if('src' in e) field('src');
  if(e.type==='web'){const edit=inspectorIcon('web','Edit web URL');edit.onclick=()=>editWebURL(e.url,url=>{e.url=url;changed();draw();});box.append(edit);}
  if(supportsFont(e)){
    field('size');const label=node('label'),fonts=node('select');label.textContent='Font family';
    fonts.append(option('','System default'),...Array.from(fontFiles.keys(),name=>option(name,name)));fonts.value=e.fontFamily||'';
    fonts.onchange=()=>{if(fonts.value)e.fontFamily=fonts.value;else delete e.fontFamily;changed();paint();};label.append(fonts);box.append(label);
  }
  appearanceControls(box,e);
  layerControls(box,e);
  if(e.type==='python') {
    const label=node('label'),mode=node('select');label.textContent='During presentation';
    mode.append(option('output','Output only'),option('live','Show code + Play'),option('code','Code only (no execution)'));mode.value=e.presentation??'output';
    mode.onchange=()=>{e.presentation=mode.value;changed();paint();properties(e);};label.append(mode);box.append(label);
    if(e.presentation!=='code'){const run=inspectorIcon('run','Run Python');run.onclick=()=>runCell(e);box.append(run);}
  }
  const dup=inspectorIcon('duplicate','Duplicate object');dup.setAttribute('aria-keyshortcuts','D');dup.onclick=()=>duplicateObject(e);box.append(dup);
  const del=inspectorIcon('remove','Remove object');del.onclick=removeSelectedObject;box.append(del);
}
function draw(){
  $('canvasPalette').hidePopover();
  $('title').value=deck.title;$('slideTitle').value=slide().title;drawStoryboard();
  $('templateSettings').hidden=!templateEditing;$('slideSettings').hidden=templateEditing;
  $('editTemplate').setAttribute('aria-pressed',templateEditing);
  updatePalette();
  if(templateEditing){const t=master(),src=t.backgroundImage||'';
    drawTemplateControls();
    $('bgImage').replaceChildren(option('','None'),...Array.from(new Set([...images,...(src?[src]:[])]),s=>option(s,s)));
    $('bgImage').value=src;$('bgColor').value=t.backgroundColor||'#ffffff';$('bgFit').value=t.backgroundFit||'cover';
  }
  $('objects').replaceChildren(option('','Choose an object'),...elements().map((e,i)=>option(e.id,`${i+1}. ${templateFields.get(e.type)??e.type}`)));
  $('objects').value=selected||'';properties(elements().find(e=>e.id===selected));
  $('position').textContent=templateEditing?'Shared slide template':`Slide ${index+1} of ${deck.slides.length}`;paint();fit();if(presenting())renderInk();
}
let initializing=false, needsTrust=false, initialized=false;
async function initializeMode(reason,done){
  if(initializing)return;
  const splash=$('initSplash'),retry=$('initRetry'),dismiss=$('initDismiss'),bar=$('initProgress');
  if(!splash.open)splash.showModal();
  $('initHeading').textContent=reason;$('initError').textContent='';bar.hidden=false;bar.removeAttribute('value');
  retry.hidden=dismiss.hidden=true;initialized=false;
  const recover=(label,action)=>{bar.hidden=true;retry.textContent=label;retry.hidden=dismiss.hidden=false;retry.onclick=action;};
  dismiss.onclick=()=>{splash.close();say('Python not initialized · use Rerun code/init.py to retry');};
  if(needsTrust){
    $('initPhase').textContent='This GitHub deck can install dependencies and run code/init.py with your user permissions. Review the files first. Trust this deck?';
    recover('Trust and initialize',()=>{needsTrust=false;initializeMode(reason,done);});return;
  }
  initializing=true;$('initPhase').textContent='Preparing the Python workspace and running code/init.py…';
  try{
    await api('initialize',{});initialized=true;bar.value=1;bar.max=1;splash.close();done();
  }catch(err){
    $('initPhase').textContent='Initialization failed. Fix the setup file or environment and retry.';
    $('initError').textContent=err.message;recover('Retry',()=>initializeMode(reason,done));
  }finally{initializing=false;}
}
$('initSplash').oncancel=e=>{e.preventDefault();if(!initializing)$('initDismiss').click();};
$('rerunInit').onclick=()=>initializeMode('Rerun deck setup',()=>say(dirty?'Initialized · unsaved edits':'Initialized'));
async function load(){if(dirty&&!confirm('Discard unsaved browser edits and reload files?'))return;try{const r=await api('deck');deck=r.deck;revision=r.revision;dirty=false;outputs.clear();sources.clear();needsTrust=r.confirmInit;jump(index);await initializeMode('Opening editor',()=>say('Loaded from disk'));}catch(err){say(err.message);}}
$('reload').onclick=load;$('save').onclick=async()=>{
  const at=change, edits=Object.create(null);$('save').disabled=true;
  for(const s of deck.slides)for(const e of s.elements){const doc=e.type==='python'&&sources.get(e.src);if(doc&&(doc.text!==doc.saved||doc.revision===null))edits[e.src]={text:doc.text,revision:doc.revision};}
  try{const r=await api('save',{deck,revision,sources:edits});revision=r.revision;
    for(const [src,rev] of Object.entries(r.sources)){const doc=sources.get(src);doc.revision=rev;doc.saved=edits[src].text;}
    if(at===change)dirty=false;say(dirty?'Unsaved edits':'Saved');
  }catch(err){say(err.message);}finally{$('save').disabled=false;}
};
$('objects').onchange=e=>{selected=e.target.value;draw();};
$('editTemplate').onclick=async()=>{
  if(templateEditing)return jump(index);
  templateEditing=true;selected=null;draw();
  try{images=await api('images');if(templateEditing)draw();}catch(err){say(err.message);}
};
for(const [id,key] of [['bgColor','backgroundColor'],['bgImage','backgroundImage'],['bgFit','backgroundFit']]){
  $(id).oninput=()=>{const t=deck.template??={};if($(id).value)t[key]=$(id).value;else delete t[key];changed();paint();};
}
$('title').oninput=e=>{deck.title=e.target.value;changed();};$('slideTitle').oninput=e=>{slide().title=e.target.value;changed();};
initStoryboard();initInspector();
$('removeSlide').onclick=()=>{if(deck.slides.length>1&&confirm('Remove this slide?')){deck.slides.splice(index,1);changed();jump(index);}};
function addObject(type,src,point){
  const e={id:uid(),type,x:80,y:80,w:400,h:120};
  if(type==='line')Object.assign(e,{w:240,h:32});
  if(type==='web')Object.assign(e,{url:src,w:600,h:320});
  if(isBrace(e))Object.assign(e,{w:48,h:144});
  if(type==='emoji')Object.assign(e,{w:80,h:80,symbol:src??'⭐'});
  if(templateFields.has(type)){
    const {width,height}=resolution();
    Object.assign(e,{x:type==='slideCounter'?800:60,y:Math.max(0,Math.floor(layoutWidth*height/width)-40),w:type==='slideCounter'?120:300,h:32,size:18});
  }
  if(['text','markdown','latex'].includes(type))e.content={text:'Your text',markdown:'**Markdown**',latex:'a^2+b^2=c^2'}[type];
  if(['image','video','python'].includes(type))e.src=src??{image:'assets/image.png',video:'assets/video.mp4',python:`code/cell-${e.id}.py`}[type];
  if(point){e.x=point.x;e.y=point.y;}
  if(templateEditing)(deck.template??={}).elements??=[];elements().push(e);selected=e.id;changed();draw();
}
function present(on){
  if(on){
    initializeMode('Starting presentation',()=>{liveOutputs=new Map();if(templateEditing){templateEditing=false;selected=null;}document.body.classList.add('present');draw();enterInk();});
  }else{
    leaveInk();document.body.classList.remove('present');draw();initializeMode('Returning to editor',()=>say(dirty?'Unsaved edits':'Ready'));
  }
}
$('present').onclick=()=>present(true);$('exit').onclick=()=>present(false);$('prev').onclick=()=>jump(index-1);$('next').onclick=()=>jump(index+1);
onkeydown=e=>{
  if($('initSplash').open)return;
  if(!presenting()){
    if(!selected||e.defaultPrevented||e.repeat||e.isComposing||e.altKey||e.ctrlKey||e.metaKey||(e.shiftKey&&e.key!=='+')||e.target.isContentEditable||
       e.target.closest?.('input,textarea,select:not(#objects)')||document.querySelector('dialog[open]')||$('canvasPalette').matches(':popover-open'))return;
    const list=elements(),obj=list.find(o=>o.id===selected);if(!obj)return;
    switch(e.key){
      case 'd':duplicateObject(obj);break;
      case 'b':case 'f':moveObject(obj,list.indexOf(obj)+(e.key==='b'?-1:1));break;
      case 'Delete':removeSelectedObject();break;
      case '+':case '-':if(!supportsFont(obj))return;obj.size=Math.max(1,(obj.size??30)+(e.key==='+'?1:-1));changed();draw();break;
      default:return;
    }e.preventDefault();
    return;
  }
  if(e.key==='Escape')return present(false);
  if(e.defaultPrevented||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
  if(e.target.isContentEditable||e.target.closest?.('textarea,input,select,video,audio'))return;
  if(e.key===' '&&e.target.closest?.('button'))return; // Preserve native button activation.
  if(['ArrowRight','ArrowDown',' '].includes(e.key)){e.preventDefault();jump(index+1);}
  if(['ArrowLeft','ArrowUp'].includes(e.key)){e.preventDefault();jump(index-1);}
};
onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue='';}};new ResizeObserver(fit).observe($('stage'));load();

// Refresh only date labels at local midnight, without repainting a live slide.
function refreshDate(){
  const now=new Date(), next=new Date(now);
  for(const label of $('layout').querySelectorAll('[data-current-date]'))label.textContent=dateFormatter.format(now);
  if(deck)queueStoryboard();
  next.setHours(24,0,0,0);setTimeout(refreshDate,next-now);
}
refreshDate();