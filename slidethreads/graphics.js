'use strict';
const isGraphic=e=>['rectangle','ellipse','arrow','line'].includes(e.type);
const hasBackdrop=e=>['image','video','python'].includes(e.type);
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
  const pen=Math.min(width,w,h),inset=pen/2;
  const ink={stroke:pen?stroke:'none','stroke-width':pen,'stroke-linejoin':'round'};
  if(style==='dashed')ink['stroke-dasharray']=`${4*pen} ${2*pen}`;
  if(style==='dotted'){ink['stroke-dasharray']=`0 ${2*pen}`;ink['stroke-linecap']='round';}
  if(line){
    const start=['start','both'].includes(e.heads),end=['end','both'].includes(e.heads);
    const pad=Math.min(Math.max(inset,start||end?pen*2:0),w/2,h/2),right=w-pad,bottom=h-pad;
    let a=[pad,h/2],b=[right,h/2];
    if(e.direction==='vertical'){a=[w/2,pad];b=[w/2,bottom];}
    if(e.direction==='down'){a=[pad,pad];b=[right,bottom];}
    if(e.direction==='up'){a=[pad,bottom];b=[right,pad];}
    svg.append(svgNode('line',{x1:a[0],y1:a[1],x2:b[0],y2:b[1],...ink}));
    function head([x,y],[u,v]){const angle=Math.atan2(y-v,x-u)*180/Math.PI,len=Math.min(pen*4,Math.hypot(x-u,y-v)/2);svg.append(svgNode('polygon',{points:`0,0 ${-len},${len/2} ${-len},${-len/2}`,transform:`translate(${x} ${y}) rotate(${angle})`,fill:stroke}));}
    if(start)head(a,b);if(end)head(b,a);
  }else{
    const x=w-pen,y=h-pen,attrs={fill,...ink};
    if(e.type==='ellipse')svg.append(svgNode('ellipse',{cx:w/2,cy:h/2,rx:x/2,ry:y/2,...attrs}));
    if(e.type==='rectangle')svg.append(svgNode('rect',{x:inset,y:inset,width:x,height:y,...attrs}));
    if(e.type==='arrow'){const pts=[[0,.35],[.65,.35],[.65,0],[1,.5],[.65,1],[.65,.65],[0,.65]];svg.append(svgNode('polygon',{points:pts.map(([a,b])=>`${inset+a*x},${inset+b*y}`).join(' '),...attrs}));}
  }
  return svg;
}