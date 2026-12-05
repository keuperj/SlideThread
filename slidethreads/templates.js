'use strict';
// Preset decorations use fractional coordinates so the miniature and applied
// master come from the same artwork at any aspect ratio.
const presets = [
  {name:'Blank', paper:'#ffffff', bands:[]},
  {name:'Editorial', paper:'#fffaf0', bands:[[0,0,.022,1,'#b65532'],[.05,.94,.9,.005,'#ba9c74']]},
  {name:'Blueprint', paper:'#edf5fa', bands:[[0,0,1,.045,'#284d70'],[0,.045,1,.009,'#6eadd1'],[.94,.054,.06,.018,'#284d70']]},
  {name:'Botanical', paper:'#f5f8ee', bands:[[0,.96,1,.04,'#47765c'],[.8,.935,.2,.025,'#a9c299']]}
];

function replaceMaster(next){
  deck.template=next;selected=null;changed();draw();
}
function drawTemplateControls(){
  const {width,height}=resolution(),size=$('resolution'),value=`${width}x${height}`;
  size.value=Array.from(size.options).some(o=>o.value===value)?value:'custom';
  $('customSize').hidden=size.value!=='custom';$('pixelWidth').value=width;$('pixelHeight').value=height;
  const logicalHeight=layoutWidth*height/width;
  $('presets').replaceChildren();
  for(const {name,paper,bands} of presets){
    const b=node('button');b.title=`Apply ${name} template`;b.setAttribute('aria-label',name);
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox',`0 0 ${layoutWidth} ${logicalHeight}`);svg.setAttribute('aria-hidden','true');
    const objects=bands.map(([x,y,w,h,color])=>({type:'rectangle',x:x*layoutWidth,y:y*logicalHeight,w:w*layoutWidth,h:h*logicalHeight,color}));
    for(const shape of [{x:0,y:0,w:layoutWidth,h:logicalHeight,color:paper},...objects]){
      const rect=document.createElementNS(svg.namespaceURI,'rect');
      for(const [key,val] of Object.entries({x:shape.x,y:shape.y,width:shape.w,height:shape.h,fill:shape.color}))rect.setAttribute(key,val);
      svg.append(rect);
    }
    b.append(svg);b.onclick=()=>replaceMaster({resolution:{width,height},backgroundColor:paper,elements:objects.map(e=>({...e,id:uid()}))});
    $('presets').append(b);
  }
}

function setResolution(width,height){(deck.template??={}).resolution={width,height};changed();draw();}
$('resolution').onchange=()=>{
  const val=$('resolution').value;
  if(val==='custom'){$('customSize').hidden=false;$('pixelWidth').focus();}
  else setResolution(...val.split('x').map(Number));
};
$('customSize').onsubmit=ev=>{ev.preventDefault();setResolution($('pixelWidth').valueAsNumber,$('pixelHeight').valueAsNumber);};
$('exportTemplate').onclick=async()=>{
  try{
    const data=await api('template/export',{template:{...master(),resolution:resolution()}});
    const blob=new Blob([JSON.stringify(data)],{type:'application/json'}),url=URL.createObjectURL(blob);
    const a=node('a');a.href=url;a.download=(deck.title.replace(/[^\w.-]+/g,'-')||'deck')+'.sttemplate.json';
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
  }catch(err){say(err.message);}
};
$('importTemplate').onclick=()=>$('templateFile').click();
$('templateFile').onchange=async ev=>{
  const file=ev.target.files[0];ev.target.value='';if(!file)return;
  try{
    if(file.size>32*1024*1024)throw Error('Template file exceeds 32 MiB');
    const next=await api('template/import',JSON.parse(await file.text()));
    replaceMaster(next);say('Imported template · Save to keep changes');
  }catch(err){say(err.message);}
};