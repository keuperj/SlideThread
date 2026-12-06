'use strict';
// Only this function is shipped as viewer code. No editor, API or Python runtime.
function standaloneViewer(){
  const pages=Array.from(document.querySelectorAll('.sheet')),prev=document.querySelector('#previous'),next=document.querySelector('#next');
  let at=0;
  function show(n){
    at=Math.max(0,Math.min(pages.length-1,n));
    pages.forEach((p,i)=>{p.classList.toggle('current',i===at);p.inert=i!==at;if(i!==at)p.querySelectorAll('video').forEach(v=>v.pause());});
    prev.disabled=!at;next.disabled=at===pages.length-1;
    document.querySelector('#position').textContent=`${at+1} / ${pages.length}`;
  }
  function fit(){const s=pages[0].firstElementChild;document.body.style.setProperty('--scale',Math.min(innerWidth/s.offsetWidth,innerHeight/s.offsetHeight));}
  prev.onclick=()=>show(at-1);next.onclick=()=>show(at+1);
  addEventListener('keydown',e=>{
    if(e.altKey||e.ctrlKey||e.metaKey||e.target.closest?.('video,a,input,textarea')||(e.key===' '&&e.target.closest?.('button')))return;
    if(['ArrowRight','ArrowDown',' ','ArrowLeft','ArrowUp'].includes(e.key)){e.preventDefault();show(at+(['ArrowLeft','ArrowUp'].includes(e.key)?-1:1));}
  });
  addEventListener('resize',fit);fit();show(0);
}

async function exportDocument(pdf){
  const model=structuredClone(deck),t=model.template||{},size=t.resolution||{width:1920,height:1080},h=960*size.height/size.width;
  const doc=document.implementation.createHTMLDocument(model.title),assets=new Map(),rendered=new Map(),posters=new Map(),captured=new Map(outputs);
  const make=(tag,text)=>{const el=doc.createElement(tag);if(text!==undefined)el.textContent=text;return el;};
  const meta=make('meta');meta.setAttribute('charset','utf-8');doc.head.prepend(meta);
  const viewport=make('meta');viewport.name='viewport';viewport.content='width=device-width, initial-scale=1';doc.head.append(viewport);
  const webOrigins=pdf?[]:[...new Set(model.slides.flatMap(s=>s.elements.filter(e=>e.type==='web').map(e=>webURL(e.url)?.origin).filter(Boolean)))];
  const policy=make('meta');policy.httpEquiv='Content-Security-Policy';policy.content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; style-src 'unsafe-inline'; img-src data: blob:; media-src data: blob:; font-src data:; frame-src about: data: blob: "+webOrigins.join(' ')+"; worker-src blob:; base-uri 'none'; form-action 'none'";doc.head.append(policy);
  doc.head.append(make('style',`
*{box-sizing:border-box}html,body{margin:0}body{font:14px/1.45 system-ui,sans-serif;background:#111;color:#192f27}
.sheet{position:fixed;inset:0;display:grid;place-items:center;visibility:hidden}.sheet.current{visibility:visible}.slide{position:relative;overflow:hidden;width:960px;height:${h}px;transform:scale(var(--scale,1));flex:none}.sheet{grid-template-columns:0;grid-template-rows:0;align-content:center;justify-content:center}
.item{position:absolute;overflow:hidden;white-space:pre-wrap;line-height:1.2;overflow-wrap:anywhere}.item img,.item video,.item iframe{width:100%;height:100%;object-fit:contain;border:0;display:block}.cell{display:flex;flex-direction:column}.cell pre{font:16px monospace;white-space:pre-wrap;overflow:auto;margin:0}.cell iframe{flex:1;min-height:0}.cell .source{background:#f3f7f3;padding:6px;max-height:50%}nav{position:fixed;bottom:6px;right:6px;display:flex;align-items:center;gap:8px;border-radius:6px;padding:4px 8px;background:#172a25;color:white}button{cursor:pointer}
.web-box{height:100%;display:flex;flex-direction:column;overflow:hidden;font:14px/1.35 system-ui}.web-box iframe{flex:1;min-height:0}.web-box a{padding:3px 6px;background:#eff4ef;color:#235941;overflow-wrap:anywhere}
@page{size:${size.width}px ${size.height}px;margin:0}@media print{*{print-color-adjust:exact;-webkit-print-color-adjust:exact}body{background:white}nav{display:none}.sheet{position:relative;display:block;visibility:visible;width:${size.width}px;height:${size.height}px;overflow:hidden;break-after:page;break-inside:avoid}.sheet:last-of-type{break-after:auto}.slide{position:absolute;top:0;left:0;transform-origin:top left;transform:scale(${size.width/960})}.cell pre{overflow:hidden}}
`));
  function asset(src){
    if(!assets.has(src))assets.set(src,(async()=>{
      const r=await fetch(assetUrl(src));if(!r.ok)throw Error(`Missing deck asset: ${src}`);
      const blob=await r.blob();return new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result);reader.onerror=()=>fail(Error(`Cannot embed ${src}`));reader.readAsDataURL(blob);});
    })());return assets.get(src);
  }
  function poster(src){
    if(!posters.has(src))posters.set(src,(async()=>{
      const url=await asset(src),v=document.createElement('video');v.muted=true;v.preload='auto';
      try{return await new Promise((ok,fail)=>{
        const timer=setTimeout(()=>fail(Error(`Cannot read a video frame: ${src}`)),15000);
        v.onerror=()=>{clearTimeout(timer);fail(Error(`Cannot decode video: ${src}`));};
        v.onloadeddata=()=>{clearTimeout(timer);try{const c=document.createElement('canvas');c.width=v.videoWidth;c.height=v.videoHeight;c.getContext('2d').drawImage(v,0,0);ok(c.toDataURL());}catch(err){fail(err);}};v.src=url;
      });}finally{v.onloadeddata=v.onerror=null;v.removeAttribute('src');v.load();}
    })());return posters.get(src);
  }
  function richFrame(html,interactive=false){const f=make('iframe');f.title=interactive?'Interactive figure':'Rendered content';f.setAttribute('sandbox',interactive?'allow-scripts':'');f.srcdoc=html;return f;}
  async function markup(e){
    const key=JSON.stringify([e.type,e.content]);if(!rendered.has(key))rendered.set(key,(async()=>{
      const {html}=await api('render',{type:e.type,content:e.content});
      const fragment=document.createElement('template');fragment.innerHTML=html;
      for(const img of fragment.content.querySelectorAll('img[src]')){
        const src=img.getAttribute('src').replace(/^(?:\.\/|\/)/,'');
        if(src.startsWith('assets/'))img.src=await asset(decodeURI(src));
        else if(!src.startsWith('data:'))throw Error(`Use a deck-local Markdown image for offline export: ${src}`);
      }
      return fragment.innerHTML;
    })());return rendered.get(key);
  }
  const usedFonts=new Set([...t.elements||[],...model.slides.flatMap(s=>s.elements)].map(e=>e.fontFamily).filter(name=>fontFiles.has(name)));
  if(usedFonts.size){
    const license=await fetch('/fonts/LICENSE.txt');if(!license.ok)throw Error('Cannot embed font license');
    const notice=make('script',await license.text());notice.type='text/plain';notice.id='font-license';doc.head.append(notice);
    for(const name of usedFonts)doc.head.append(make('style',fontFace(name,await asset(fontFiles.get(name)))));
  }
  const today=dateFormatter.format(new Date());
  for(const [i,s] of model.slides.entries()){
    $('exportStatus').textContent=`Preparing slide ${i+1} of ${model.slides.length}…`;
    const page=make('section'),slide=make('article');page.className='sheet';page.setAttribute('aria-label',s.title);slide.className='slide';page.append(slide);doc.body.append(page);
    Object.assign(slide.style,{backgroundColor:t.backgroundColor||'#fff',backgroundSize:t.backgroundFit||'cover',backgroundPosition:'center',backgroundRepeat:'no-repeat'});
    if(t.backgroundImage)slide.style.backgroundImage=`url("${await asset(t.backgroundImage)}")`;
    for(const e of [...(t.elements||[]),...s.elements]){
      const b=make('div');b.className='item';slide.append(b);
      Object.assign(b.style,{left:e.x+'px',top:e.y+'px',width:e.w+'px',height:e.h+'px',fontSize:(e.size||30)+'px',color:e.color||''});
      appearance(b,e);
      if(fontFiles.has(e.fontFamily))b.style.fontFamily=e.fontFamily;
      if(isBrace(e))b.style.transform=`rotate(${e.rotation||0}deg)`;
      switch(e.type){
        case 'text':b.textContent=e.content;break;
        case 'slideCounter':b.textContent=`${i+1} / ${model.slides.length}`;break;
        case 'currentDate':b.textContent=today;break;
        case 'leftBrace':case 'rightBrace':case 'emoji':case 'line':case 'rectangle':case 'arrow':case 'ellipse':b.append(graphic(e));break;
        case 'web':b.append(webView(doc,e.url,pdf));break;
        case 'image':case 'video':{
          const still=e.type==='video'&&pdf,m=make(e.type==='video'&&!still?'video':'img');m.src=still?await poster(e.src):await asset(e.src);if(m.tagName==='VIDEO'){m.controls=true;m.preload='metadata';}b.append(m);break;
        }
        case 'markdown':case 'latex':b.append(richFrame(markupDocument(await markup(e),e)));break;
        case 'python':{
          b.classList.add('cell');if(e.presentation==='live'||e.presentation==='code'){
            const code=make('pre');code.className='source';highlightPython(code,(await sourceFor(e.src).ready).text);b.append(code);
            if(e.presentation==='code'){code.style.maxHeight='100%';break;}
          }
          const out=captured.get(e.id);if(!out){b.append(make('pre','No captured output'));break;}
          if(out.text||out.error)b.append(make('pre',(out.text||'')+(out.error||'')));
          if(out.html)b.append(richFrame(out.html,true));break;
        }
      }
    }
  }
  const nav=make('nav');nav.setAttribute('aria-label','Slide navigation');
  for(const [tag,id,text] of [['button','previous','Previous'],['span','position',''],['button','next','Next']]){const n=make(tag,text);n.id=id;nav.append(n);}doc.body.append(nav);
  doc.body.append(make('script',`(${standaloneViewer.toString()})();`));
  return '<!doctype html>\n'+doc.documentElement.outerHTML;
}

const exportDialog=$('slidesExport');let exporting=false;
$('exportSlides').onclick=()=>{if(deck){$('exportStatus').textContent='';exportDialog.showModal();}};
$('exportClose').onclick=()=>exportDialog.close();exportDialog.oncancel=e=>{if(exporting)e.preventDefault();};
async function exportSlides(pdf){
  if(exporting)return;
  const preview=pdf?window.open('','_blank'):null;if(pdf&&!preview){$('exportStatus').textContent='Allow popups to open the PDF print view.';return;}
  exporting=true;for(const b of exportDialog.querySelectorAll('button'))b.disabled=true;
  try{
    if(preview){preview.opener=null;preview.document.body.textContent='Preparing PDF…';}
    const html=await exportDocument(pdf);
    if(pdf){
      if(preview.closed)throw Error('Print view was closed.');
      preview.document.open();const ready=new Promise(resolve=>preview.addEventListener('load',resolve,{once:true}));
      preview.document.write(html);preview.document.close();await ready;await preview.document.fonts.ready;
      preview.focus();preview.print();
    }else{
      const url=URL.createObjectURL(new Blob([html],{type:'text/html;charset=utf-8'})),a=node('a');a.href=url;a.download=(deck.title.replace(/[^\w.-]+/g,'-')||'slides')+'.html';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
    }
    exportDialog.close();say(pdf?'Print view ready · choose Save as PDF':'Standalone website exported');
  }catch(err){preview?.close();$('exportStatus').textContent=err.message;}finally{exporting=false;for(const b of exportDialog.querySelectorAll('button'))b.disabled=false;}
}
$('pdfExport').onclick=()=>exportSlides(true);$('htmlExport').onclick=()=>exportSlides(false);