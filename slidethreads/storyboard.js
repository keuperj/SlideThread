'use strict';
const storyIcons={
  editTemplate:['Edit template','M3 4h18v16H3z M3 9h18 M9 9v11'],
  insertBefore:['Insert slide before','M3 11h18v10H3z M12 1v7 M8.5 4.5h7'],
  addSlide:['Insert slide after','M3 3h18v10H3z M12 16v7 M8.5 19.5h7'],
  cloneSlide:['Clone slide','M8 8h13v13H8z M16 5V3H3v13h2'],
  moveUp:['Move slide up','M12 20V4 M5 11l7-7 7 7'],moveDown:['Move slide down','M12 4v16 M5 13l7 7 7-7'],
  removeSlide:['Delete slide','M3 6h18 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7']
};
function svgNode(tag,attrs){const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);return el;}
function labelButton(b,label){b.title=label;b.setAttribute('aria-label',label);}
function initStoryboard(){
  for(const [id,[label,path]] of Object.entries(storyIcons)){
    const b=$(id),icon=svgNode('svg',{viewBox:'0 0 24 24','aria-hidden':'true'});
    icon.append(svgNode('path',{d:path,stroke:'currentColor',fill:'none','stroke-width':1.7,'stroke-linecap':'round','stroke-linejoin':'round'}));
    labelButton(b,label);b.classList.add('story-icon');b.append(icon);
  }
  const insert=i=>{deck.slides.splice(i,0,{id:uid(),title:'Untitled slide',elements:[]});changed();jump(i);};
  $('insertBefore').onclick=()=>insert(index);$('addSlide').onclick=()=>insert(index+1);
  const move=step=>{const to=index+step;if(to<0||to>=deck.slides.length)return;deck.slides.splice(to,0,deck.slides.splice(index,1)[0]);changed();jump(to);};
  $('moveUp').onclick=()=>move(-1);$('moveDown').onclick=()=>move(1);$('cloneSlide').onclick=cloneSlide;
}
let cloning=false;
async function cloneSlide(){
  if(cloning)return;cloning=true;$('cloneSlide').disabled=true;
  const session=deck,original=slide();
  try{
    const copy=structuredClone(original),files=new Map();copy.id=uid();copy.title+=' (copy)';
    for(const e of copy.elements){
      e.id=uid();if(e.type!=='python')continue;
      if(!files.has(e.src)){
        const source=await sourceFor(e.src).ready;
        files.set(e.src,{src:`code/cell-${e.id}.py`,text:source.text});
      }
      e.src=files.get(e.src).src;
    }
    const at=deck.slides.indexOf(original);if(deck!==session||at<0)return;
    for(const {src,text} of files.values()){
      const doc={text,saved:'',revision:null};doc.ready=Promise.resolve(doc);sources.set(src,doc);
    }
    deck.slides.splice(at+1,0,copy);changed();jump(at+1);
  }catch(err){say(err.message);}finally{cloning=false;$('cloneSlide').disabled=templateEditing;}
}

// Non-interactive SVG miniatures. Never instantiate Python/HTML output, media
// players or editing controls just to draw the navigation rail.
function thumbnail(s,i,height){
  const t=master(),svg=svgNode('svg',{viewBox:`0 0 ${layoutWidth} ${height}`,role:'img','aria-label':`Preview of ${s.title}`});
  svg.append(svgNode('rect',{width:layoutWidth,height,fill:t.backgroundColor||'white'}));
  if(t.backgroundImage)svg.append(svgNode('image',{width:layoutWidth,height,href:assetUrl(t.backgroundImage),preserveAspectRatio:`xMidYMid ${t.backgroundFit==='contain'?'meet':'slice'}`}));
  for(const e of [...(t.elements||[]),...s.elements]){
    const {x,y,w,h,type}=e;
    const group=svgNode('g',{}),box=svgNode('svg',{x,y,width:w,height:h,overflow:'hidden'});svg.append(group);group.append(box);
    appearance(group,{...e,backdrop:null});if(hasBackdrop(e)&&e.backdrop)box.append(svgNode('rect',{width:w,height:h,fill:e.backdrop}));
    if(isBrace(e))group.setAttribute('transform',`rotate(${e.rotation||0} ${x+w/2} ${y+h/2})`);
    if(isGraphic(e))box.append(graphic(e));
    else if(type==='image')box.append(svgNode('image',{width:w,height:h,href:assetUrl(e.src)}));
    else {
      const area=svgNode('foreignObject',{width:w,height:h}),text=node('div');
      Object.assign(text.style,{font:`${e.size||(type==='markdown'?20:type==='python'?16:30)}px/1.2 system-ui`,whiteSpace:'pre-wrap',overflowWrap:'anywhere',color:e.color||'#192f27'});
      if(fontFiles.has(e.fontFamily))text.style.fontFamily=e.fontFamily;
      text.textContent=type==='slideCounter'?`${i+1} / ${deck.slides.length}`:type==='currentDate'?dateFormatter.format(new Date()):e.content??'';
      if(type==='markdown')text.textContent=text.textContent.replace(/\*\*|__|^#{1,6} /gm,'');
      if(type==='web')text.textContent=`Web · ${webURL(e.url)?.host||'Invalid URL'}`;
      if(type==='python')text.textContent=(e.presentation==='code'?sources.get(e.src)?.text:outputs.get(e.id)?.text)??`Python · ${e.src.split('/').pop()}`;
      if(type==='video'){text.textContent='▶';Object.assign(text.style,{height:h+'px',display:'grid',placeItems:'center',background:'#243b31',color:'white',fontSize:Math.min(w,h)*.35+'px'});}
      area.append(text);box.append(area);
    }
  }
  return svg;
}
let storyFrame=0;
function queueStoryboard(){if(!storyFrame)storyFrame=requestAnimationFrame(()=>{storyFrame=0;drawStoryboard();});}
function drawStoryboard(){
  if(!deck||presenting())return;
  const nav=$('slides'),{width,height}=resolution(),masterKey=JSON.stringify(master()),buttons=new Map(Array.from(nav.children,b=>[b.dataset.slide,b]));
  deck.slides.forEach((s,i)=>{
    const b=buttons.get(s.id)||node('button');buttons.delete(s.id);b.dataset.slide=s.id;b.className='thumb';
    const key=JSON.stringify([s,masterKey,i,deck.slides.length,dateFormatter.format(new Date()),s.elements.filter(e=>e.type==='python').map(e=>e.presentation==='code'?sources.get(e.src)?.text:outputs.get(e.id)?.text)]);
    if(b.previewKey!==key){const number=node('span');number.className='thumb-number';number.textContent=i+1;b.replaceChildren(thumbnail(s,i,layoutWidth*height/width),number);b.previewKey=key;}
    labelButton(b,`Slide ${i+1}: ${s.title}`);b.setAttribute('aria-current',!templateEditing&&i===index?'page':'false');b.onclick=()=>jump(i);
    if(nav.children[i]!==b)nav.insertBefore(b,nav.children[i]||null);
  });
  for(const b of buttons.values())b.remove();
  labelButton($('editTemplate'),templateEditing?'Back to slide':'Edit template');
  for(const id of ['insertBefore','addSlide','cloneSlide','moveUp','moveDown','removeSlide'])$(id).disabled=templateEditing;
  $('moveUp').disabled=templateEditing||index===0;$('moveDown').disabled=templateEditing||index===deck.slides.length-1;
  $('removeSlide').disabled=templateEditing||deck.slides.length===1;$('cloneSlide').disabled=templateEditing||cloning;
}