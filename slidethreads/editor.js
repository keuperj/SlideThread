'use strict';
const $ = id => document.getElementById(id), node = tag => document.createElement(tag);
const kinds = 'text rectangle ellipse arrow image video markdown latex python'.split(' ');
const outputs = new Map(), renders = new Map();
let deck, revision, index = 0, selected, dirty = false, change = 0;
const slide = () => deck.slides[index], uid = () => crypto.randomUUID();
const say = text => $('status').textContent = text;
const changed = () => { dirty = true; change++; say('Unsaved edits'); };
async function api(name, body) {
  const res = await fetch('/api/' + name, body === undefined ? {} : {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
  const value = await res.json(); if (!res.ok) throw Error(value.error); return value;
}
function option(value, text) { return new Option(text,value); }
function jump(i) { index = Math.max(0,Math.min(deck.slides.length-1,i)); selected=null; draw(); }
function fit() {
  const stage=$('stage'), pad=document.body.classList.contains('present') ? 0 : 44;
  const scale=Math.max(.01,Math.min((stage.clientWidth-pad)/960,(stage.clientHeight-pad*2)/540));
  $('frame').style.width=960*scale+'px'; $('frame').style.height=540*scale+'px'; $('canvas').style.transform=`scale(${scale})`;
}
function frame(html, scripts=false) {
  const f=node('iframe'); f.setAttribute('sandbox',scripts?'allow-scripts':''); f.title=scripts?'Interactive Python output':'Rendered content';
  f.srcdoc=html; return f;
}
function paint() {
  const c=$('canvas'); c.replaceChildren();
  for(const e of slide().elements) {
    const b=node('div'); b.className='obj'+(selected===e.id && !document.body.classList.contains('present')?' selected':'');
    Object.assign(b.style,{left:e.x+'px',top:e.y+'px',width:e.w+'px',height:e.h+'px',fontSize:(e.size||30)+'px',color:e.color||''});
    b.onclick=()=>{if(!document.body.classList.contains('present') && selected!==e.id){selected=e.id;draw();}};
    c.append(b);
    if(e.type==='text') b.textContent=e.content;
    else if(['rectangle','ellipse','arrow'].includes(e.type)) {
      b.style.background=e.color||'#65a484';
      if(e.type==='ellipse') b.style.borderRadius='50%';
      if(e.type==='arrow') b.style.clipPath='polygon(0 35%,65% 35%,65% 0,100% 50%,65% 100%,65% 65%,0 65%)';
    } else if(['image','video'].includes(e.type)) {
      const m=node(e.type==='image'?'img':'video'); m.src='/'+e.src.split('/').map(encodeURIComponent).join('/'); m.controls=true; b.append(m);
    } else if(e.type==='python') {
      const out=outputs.get(e.id), pre=node('pre'); pre.textContent=out ? (out.text||'')+(out.error||'') : `Python · ${e.src}\nSelect this cell and choose Run.`;
      if(pre.textContent) b.append(pre); if(out?.html) b.append(frame(out.html,true));
      b.style.overflow='auto';
    } else {
      const key=JSON.stringify([e.type,e.content]);
      if(!renders.has(key)) renders.set(key,api('render',{type:e.type,content:e.content}));
      renders.get(key).then(r=>b.append(frame('<meta charset="utf-8"><style>body{margin:0;font:20px/1.4 system-ui;color:#192f27}body>:first-child{margin-top:0}math{font-size:1.4em}</style>'+r.html))).catch(err=>{b.textContent=err.message;renders.delete(key);});
    }
  }
}
function properties(e) {
  const box=$('properties'); box.replaceChildren(); if(!e)return;
  const field=(key,parent=box)=>{
    const label=node('label'), el=node(key==='content'?'textarea':'input'); label.textContent=key;
    const numeric=['x','y','w','h','size'].includes(key); if(numeric) el.type='number';
    el.value=e[key]??(key==='size'?30:''); el.oninput=()=>{let v=numeric?el.valueAsNumber:el.value;
      if(numeric && (!Number.isFinite(v)||(['w','h','size'].includes(key)&&v<=0)))return;
      e[key]=v;changed();paint();};label.append(el);parent.append(label);
  };
  const grid=node('div');grid.className='grid';box.append(grid);['x','y','w','h'].forEach(k=>field(k,grid));
  if('content' in e) field('content'); if('src' in e) field('src');
  if(e.type==='text')field('size'); if(['text','rectangle','ellipse','arrow'].includes(e.type))field('color');
  if(e.type==='python') {const run=node('button');run.textContent='Run Python';run.onclick=async()=>{run.disabled=true;say('Running Python…');try{outputs.set(e.id,await api('run',{src:e.src}));paint();say(outputs.get(e.id).error?'Cell failed':'Cell finished');}catch(err){say(err.message);}finally{run.disabled=false;}};box.append(run);}
  const del=node('button');del.textContent='Remove object';del.onclick=()=>{slide().elements=slide().elements.filter(it=>it!==e);selected=null;changed();draw();};box.append(del);
}
function draw(){
  $('title').value=deck.title;$('slideTitle').value=slide().title;$('slides').replaceChildren();
  deck.slides.forEach((s,i)=>{const b=node('button');b.textContent=`${i+1}  ${s.title}`;b.className=i===index?'active':'';b.onclick=()=>jump(i);$('slides').append(b);});
  $('objects').replaceChildren(option('','Choose an object'),...slide().elements.map((e,i)=>option(e.id,`${i+1}. ${e.type}`)));
  $('objects').value=selected||'';properties(slide().elements.find(e=>e.id===selected));
  $('position').textContent=`Slide ${index+1} of ${deck.slides.length}`;paint();fit();
}
async function load(){if(dirty&&!confirm('Discard unsaved browser edits and reload files?'))return;try{const r=await api('deck');deck=r.deck;revision=r.revision;dirty=false;outputs.clear();jump(index);say('Loaded from disk');}catch(err){say(err.message);}}
$('reload').onclick=load;$('save').onclick=async()=>{const at=change;try{const r=await api('save',{deck,revision});revision=r.revision;if(at===change)dirty=false;say(dirty?'Unsaved edits':'Saved');}catch(err){say(err.message);}};
$('objects').onchange=e=>{selected=e.target.value;draw();}; $('kind').append(...kinds.map(k=>option(k,k)));
$('title').oninput=e=>{deck.title=e.target.value;changed();};$('slideTitle').oninput=e=>{slide().title=e.target.value;changed();$('slides').children[index].textContent=`${index+1}  ${slide().title}`;};
$('addSlide').onclick=()=>{deck.slides.splice(index+1,0,{id:uid(),title:'Untitled slide',elements:[]});changed();jump(index+1);};
$('removeSlide').onclick=()=>{if(deck.slides.length>1&&confirm('Remove this slide?')){deck.slides.splice(index,1);changed();jump(index);}};
$('add').onclick=()=>{const type=$('kind').value,e={id:uid(),type,x:80,y:80,w:400,h:120};if(['text','markdown','latex'].includes(type))e.content={text:'Your text',markdown:'**Markdown**',latex:'a^2+b^2=c^2'}[type];if(['image','video','python'].includes(type))e.src={image:'assets/image.png',video:'assets/video.mp4',python:'code/cell.py'}[type];slide().elements.push(e);selected=e.id;changed();draw();};
function present(on){document.body.classList.toggle('present',on);draw();}
$('present').onclick=()=>present(true);$('exit').onclick=()=>present(false);$('prev').onclick=()=>jump(index-1);$('next').onclick=()=>jump(index+1);
onkeydown=e=>{if(document.body.classList.contains('present')){if(e.key==='Escape')present(false);if(e.key==='ArrowRight')jump(index+1);if(e.key==='ArrowLeft')jump(index-1);}};
onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue='';}};new ResizeObserver(fit).observe($('stage'));load();