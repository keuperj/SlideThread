'use strict';
const inspectorPaths={
  line:'M3 19L21 5',
  text:'M4 6V3h16v3 M12 3v18 M8 21h8', rectangle:'M3 5h18v14H3z',
  ellipse:'M22 12a10 7 0 1 1-20 0 10 7 0 1 1 20 0z', arrow:'M2 9h11V4l9 8-9 8v-5H2z',
  image:'M3 3h18v18H3z M3 17l6-6 4 4 3-3 5 5 M15 7h1', video:'M2 6h13v12H2z M15 10l7-4v12l-7-4',
  markdown:'M2 17V7l5 6 5-6v10 M18 7v10 M15 14l3 3 3-3', latex:'M5 4c5-3 6 3 8 8l4 8h4 M4 20l7-12',
  python:'M7 6l-6 6 6 6 M17 6l6 6-6 6 M14 3l-4 18',
  pythonFile:'M3 18V5h7l3 3h8v3 M3 18l3-7h16l-3 9H3z M10 15l-2 2 2 1 M15 15l2 1-2 2',
  slideCounter:'M9 3L6 21 M17 3l-3 18 M3 9h18 M2 15h18', currentDate:'M3 5h18v16H3z M7 2v6 M17 2v6 M3 10h18 M7 14h3 M13 14h3',
  run:'M6 3l15 9-15 9z', remove:storyIcons.removeSlide[1], confirm:'M3 12l6 6L21 5',cancel:'M5 5l14 14 M19 5L5 19',
  import:'M12 2v13 M7 10l5 5 5-5 M3 16v5h18v-5',export:'M12 15V2 M7 7l5-5 5 5 M3 16v5h18v-5'
};
function inspectorIcon(kind,label,b=node('button')){
  const icon=svgNode('svg',{viewBox:'0 0 24 24','aria-hidden':'true'});
  icon.append(svgNode('path',{d:inspectorPaths[kind],fill:'none',stroke:'currentColor','stroke-width':1.7,'stroke-linecap':'round','stroke-linejoin':'round'}));
  labelButton(b,label);b.classList.add('inspector-icon');b.replaceChildren(icon);return b;
}
function allowedKind(kind){return templateEditing?!['python','pythonFile','video'].includes(kind):!templateFields.has(kind);}
function appearanceControls(box,e){
  const group=node('fieldset'),legend=node('legend');legend.textContent='Appearance';group.append(legend);box.append(group);
  function control(label,key,kind,fallback,min,max){
    const wrap=node('label'),input=node(Array.isArray(kind)?'select':'input');wrap.textContent=label;wrap.append(input);group.append(wrap);
    if(Array.isArray(kind)){for(const v of kind)input.append(option(v,v));}else input.type=kind;
    const numeric=kind==='number'||kind==='range',alpha=key==='opacity';
    if(numeric){input.min=min;input.max=max;input.step=1;}
    if(kind==='checkbox')input.checked=!!e[key];else input.value=alpha?Math.round(100*(1-(e.opacity??1))):e[key]??fallback;
    const readout=alpha?node('output'):null;if(readout){readout.value=input.value+'%';wrap.append(readout);input.setAttribute('aria-label',label);}
    input.oninput=()=>{
      if(numeric&&(!input.validity.valid||!Number.isFinite(input.valueAsNumber)))return;
      if(readout)readout.value=input.value+'%';
      e[key]=alpha?(100-input.valueAsNumber)/100:numeric?input.valueAsNumber:kind==='checkbox'?input.checked:input.value;
      changed();paint();if(key==='shadow')toggleShadow();
    };return input;
  }
  const line=e.type==='line',media=hasBackdrop(e),styles=['solid','dashed','dotted'];
  control(media?'Backdrop color':line?'Line color':isGraphic(e)?'Fill color':'Text color',media?'backdrop':'color','color',media?'#ffffff':isGraphic(e)?'#65a484':'#192f27');
  if(media){const reset=node('button');reset.textContent='Clear backdrop';reset.onclick=()=>{delete e.backdrop;changed();paint();properties(e);};group.append(reset);}
  if(line){control('Direction','direction',['horizontal','vertical','up','down'],'horizontal');control('Line style','lineStyle',styles,'solid');control('Line width','strokeWidth','number',3,1,64);control('Arrowheads','heads',['none','start','end','both'],'none');}
  else if(isGraphic(e)){control('Border width (0 = none)','borderWidth','number',0,0,64);control('Border style','borderStyle',styles,'solid');control('Border color','borderColor','color','#192f27');}
  control('Transparency','opacity','range',0,0,100);control('Drop shadow','shadow','checkbox',false);
  const shadowInputs=[control('Shadow color','shadowColor','color','#444444'),control('Horizontal offset','shadowX','number',3,-128,128),control('Vertical offset','shadowY','number',4,-128,128),control('Blur radius','shadowBlur','number',3,0,64)];
  function toggleShadow(){for(const input of shadowInputs)input.parentElement.hidden=!e.shadow;}
  toggleShadow();
}
function updatePalette(){
  for(const b of $('paletteGrid').children){const type=b.dataset.kind;
    b.hidden=!allowedKind(type);
    b.disabled=b.hidden||!deck;
  }
}
function paletteButton(kind,choose){
  const names={python:'New Python cell',pythonFile:'Add Python from file',markdown:'Add Markdown',latex:'Add LaTeX'};
  const b=inspectorIcon(kind,names[kind]??`Add ${(templateFields.get(kind)??kind).toLowerCase()}`);
  b.dataset.kind=kind;b.onclick=()=>choose(kind);return b;
}
function chooseObject(kind,point){
  if(kind==='pythonFile')openCodePicker(point);else addObject(kind,undefined,point);
}
function initInspector(){
  const all=[...kinds,'pythonFile',...templateFields.keys()];
  for(const kind of all)$('paletteGrid').append(paletteButton(kind,chooseObject));
  const canvas=$('canvas'),popup=$('canvasPalette');
  canvas.addEventListener('mousedown',ev=>{if(ev.button===1&&deck&&!presenting())ev.preventDefault();});
  canvas.addEventListener('auxclick',ev=>{
    if(ev.button!==1||!deck||presenting())return;
    ev.preventDefault();
    const rect=$('layout').getBoundingClientRect(),scale=layoutWidth/rect.width;
    const point={x:Math.round((ev.clientX-rect.left)*scale),y:Math.round((ev.clientY-rect.top)*scale)};
    popup.replaceChildren(...all.filter(allowedKind).map(kind=>paletteButton(kind,()=>{popup.hidePopover();chooseObject(kind,point);})));
    popup.showPopover();
    popup.style.left=Math.max(0,Math.min(ev.clientX,innerWidth-popup.offsetWidth))+'px';
    popup.style.top=Math.max(0,Math.min(ev.clientY,innerHeight-popup.offsetHeight))+'px';
    popup.firstElementChild.focus({preventScroll:true});
  });
  updatePalette();
  for(const [id,icon,label] of [['applySize','confirm','Apply size'],['importTemplate','import','Import template'],['exportTemplate','export','Export template'],['linkCode','confirm','Add selected Python file'],['cancelCode','cancel','Cancel']])inspectorIcon(icon,label,$(id));
  $('cancelCode').onclick=()=>$('codePicker').close();
}
let codeRequest=0;
async function openCodePicker(point){
  const picker=$('codePicker'),files=$('codeFiles'),message=$('codeMessage'),link=$('linkCode'),request=++codeRequest;
  files.replaceChildren();files.disabled=link.disabled=true;message.textContent='Loading Python files…';picker.showModal();
  link.onclick=()=>{const src=files.value;if(!src)return;picker.close();addObject('python',src,point);};
  try{
    const paths=await api('code-files');if(!picker.open||request!==codeRequest)return;
    files.replaceChildren(...paths.map(src=>option(src,src)));files.disabled=link.disabled=!paths.length;
    message.textContent=paths.length?'Link an existing file without running it. Cells using the same file share edits.':'No Python files yet. Save a new Python cell or place a .py file in the deck’s code/ folder.';
    if(paths.length)files.focus();
  }catch(err){if(picker.open&&request===codeRequest)message.textContent=err.message;}
}