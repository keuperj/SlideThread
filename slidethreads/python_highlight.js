'use strict';
// Lexical coloring only: source (including incomplete drafts) is never evaluated or parsed as HTML.
const pythonKeywords=new Set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '));
const pythonBuiltins=new Set('abs all any bool bytes dict enumerate filter float int isinstance len list map max min open print range repr reversed round set sorted str sum super tuple type zip'.split(' '));
const pythonColors={keyword:'#71349b',builtin:'#15598a',number:'#954300',string:'#226531',comment:'#52665c'};
function highlightPython(pre,source){
  const token=/#.*|(?:[rRbBuUfF]{0,2})(?:'''|"""|'|")|\b(?:0[xX][\da-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+)|(?:\b\d[\d_]*(?:\.[\d_]*)?|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?[jJ]?|[\p{L}_][\p{L}\p{N}_]*/gu;
  const doc=pre.ownerDocument,frag=doc.createDocumentFragment();let plain=0,m;
  while((m=token.exec(source))){
    const word=m[0],quote=word.match(/('''|"""|'|")$/)?.[0];let kind;
    if(quote){
      kind='string';let end=token.lastIndex;
      while(end<source.length){if(source.startsWith(quote,end)){end+=quote.length;break;}if(source[end]==='\\'){end=Math.min(end+2,source.length);continue;}if(quote.length===1&&source[end]==='\n')break;end++;}
      token.lastIndex=end;
    }else if(word.startsWith('#'))kind='comment';else if(/^[.\d]/.test(word))kind='number';else if(pythonKeywords.has(word))kind='keyword';else if(pythonBuiltins.has(word))kind='builtin';else continue;
    frag.append(source.slice(plain,m.index));const span=doc.createElement('span');span.dataset.token=kind;span.style.color=pythonColors[kind];span.textContent=source.slice(m.index,token.lastIndex);frag.append(span);plain=token.lastIndex;
  }
  frag.append(source.slice(plain));pre.replaceChildren(frag);
}
function highlightedInput(code,pre,text){
  highlightPython(pre,text);pre.append('\n'); // Reserve the caret line after a trailing newline.
  pre.scrollTop=code.scrollTop;pre.scrollLeft=code.scrollLeft;
}