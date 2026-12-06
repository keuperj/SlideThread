'use strict';
const isBrace=e=>e.type==='leftBrace'||e.type==='rightBrace';
const isGraphic=e=>['rectangle','ellipse','arrow','line','emoji'].includes(e.type)||isBrace(e);
function linePoints(e){
  const {w,h}=e;
  if(e.endpoints)return e.endpoints.map(([x,y])=>[x*w,y*h]);
  const pen=Math.min(e.strokeWidth??3,w,h),pad=Math.min(pen*(e.heads&&e.heads!=='none'?2:.5),w/2,h/2);
  if(e.direction==='vertical')return [[w/2,pad],[w/2,h-pad]];
  if(e.direction==='down')return [[pad,pad],[w-pad,h-pad]];
  if(e.direction==='up')return [[pad,h-pad],[w-pad,pad]];
  return [[pad,h/2],[w-pad,h/2]];
}
const hasBackdrop=e=>['image','video','python','web'].includes(e.type);
function webURL(value){
  try{
    if(!/^https?:\/\//i.test(value)||/[\s\\\x00-\x1f\x7f]/.test(value))return null;
    const url=new URL(value);return !url.username&&!url.password&&url.port!=='0'&&/^[a-z0-9.:[\]-]+$/i.test(url.hostname)?url:null;
  }catch{return null;}
}
function webView(doc,value,linkOnly=false){
  const url=webURL(value);if(!url){const message=doc.createElement('span');message.textContent='Invalid web URL';return message;}
  const box=doc.createElement('div'),link=doc.createElement('a');box.className='web-box';link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';link.textContent=linkOnly?url.href:`Open ${url.host} ↗`;link.title=url.href;
  if(!linkOnly){const f=doc.createElement('iframe');f.title=`Web content: ${url.host}`;f.setAttribute('sandbox','allow-scripts');f.referrerPolicy='no-referrer';f.src=url.href;box.append(f);}
  box.append(link);return box;
}
function appearance(el,e){
  el.style.opacity=e.opacity??1;
  if(e.shadow)el.style.filter=`drop-shadow(${e.shadowX??3}px ${e.shadowY??4}px ${e.shadowBlur??3}px ${e.shadowColor??'#444444'})`;
  if(hasBackdrop(e)&&e.backdrop)el.style.backgroundColor=e.backdrop;
}
function markupDocument(html,e){
  const body=document.createElement('body');body.style.color=e.color||'#192f27';
  return '<meta charset="utf-8"><style>body{margin:0;font:20px/1.4 system-ui;color:#192f27}body>:first-child{margin-top:0}math{font-size:1.4em}img{max-width:100%}</style>'+body.outerHTML.replace('</body>','')+html+'</body>';
}
// Render the same logical-unit artwork in every view, including print and thumbnails.
function graphic(e){
  const {w,h}=e,line=e.type==='line',width=line?(e.strokeWidth??3):(e.borderWidth??0),style=line?e.lineStyle:e.borderStyle;
  const svg=svgNode('svg',{viewBox:`0 0 ${w} ${h}`,width:'100%',height:'100%',preserveAspectRatio:'none','aria-hidden':'true'});svg.style.display='block';
  const fill=e.color||'#65a484',stroke=line?fill:e.borderColor||'#192f27';
  if(isBrace(e)){
    svg.setAttribute('viewBox','0 0 32 100');
    svg.append(svgNode('path',{d:'M31 1 Q15 1 15 15 L15 35 Q15 47 1 50 Q15 53 15 65 L15 85 Q15 99 31 99 L31 96 Q22 94 22 84 L22 66 Q22 53 11 50 Q22 47 22 34 L22 16 Q22 6 31 4 Z',fill,transform:e.type==='rightBrace'?'translate(32 0) scale(-1 1)':''}));return svg;
  }
  if(e.type==='emoji'){
    svg.setAttribute('viewBox','0 0 100 100');svg.setAttribute('preserveAspectRatio','xMidYMid meet');
    const text=svgNode('text',{x:50,y:80,'text-anchor':'middle','font-size':78,'font-family':'Apple Color Emoji, Segoe UI Emoji, Noto Color Emoji, sans-serif',fill:e.color||'#192f27'});text.textContent=e.symbol;svg.append(text);return svg;
  }
  const pen=Math.min(width,w,h),inset=pen/2;
  const ink={stroke:pen?stroke:'none','stroke-width':pen,'stroke-linejoin':'round'};
  if(style==='dashed')ink['stroke-dasharray']=`${4*pen} ${2*pen}`;
  if(style==='dotted'){ink['stroke-dasharray']=`0 ${2*pen}`;ink['stroke-linecap']='round';}
  if(line){
    const start=['start','both'].includes(e.heads),end=['end','both'].includes(e.heads);
    const [a,b]=linePoints(e);
    svg.append(svgNode('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...ink}));
    function head([x,y],[u,v]){const angle=Math.atan2(y-v,x-u)*180/Math.PI,len=Math.min(pen*4,Math.hypot(x-u,y-v)/2);svg.append(svgNode('polygon',{points:`0,0 ${-len},${len/2} ${-len},${-len/2}`,transform:`translate(${x} ${y}) rotate(${angle})`,fill:stroke}));}
    if(start)head(a,b);if(end)head(b,a);
  }else{
    const x=w-pen,y=h-pen,attrs={fill,...ink};
    if(e.type==='ellipse')svg.append(svgNode('ellipse',{cx:w/2,cy:h/2,rx:x/2,ry:y/2,...attrs}));
    if(e.type==='rectangle'){
      const radius=Math.min(e.cornerRadius??0,x/2,y/2);
      svg.append(svgNode('rect',{x:inset,y:inset,width:x,height:y,rx:radius,ry:radius,...attrs}));
    }
    if(e.type==='arrow'){const pts=[[0,.35],[.65,.35],[.65,0],[1,.5],[.65,1],[.65,.65],[0,.65]];svg.append(svgNode('polygon',{points:pts.map(([a,b])=>`${inset+a*x},${inset+b*y}`).join(' '),...attrs}));}
  }
  return svg;
}