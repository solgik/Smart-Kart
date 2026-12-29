'use strict';
window.createStoreMap=function(options){
window.smartCartMapOptions=options;const svg=document.getElementById('supermarketMap'),points=new Map();let gesture=null,moved=false,multi=false;
const api=()=>window.smartCart3D;
function begin(){const p=[...points.values()];gesture={x:p.reduce((n,p)=>n+p.x,0)/p.length,y:p.reduce((n,p)=>n+p.y,0)/p.length,d:p.length>1?Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y):0};}
svg.style.touchAction='none';svg.addEventListener('pointerdown',e=>{if(e.button!==0)return;e.preventDefault();if(!points.size){moved=false;multi=false;}else multi=true;points.set(e.pointerId,{x:e.clientX,y:e.clientY});svg.setPointerCapture(e.pointerId);begin();});
svg.addEventListener('pointermove',e=>{if(!points.has(e.pointerId)||!gesture)return;points.set(e.pointerId,{x:e.clientX,y:e.clientY});const p=[...points.values()],x=p.reduce((n,p)=>n+p.x,0)/p.length,y=p.reduce((n,p)=>n+p.y,0)/p.length,dx=x-gesture.x,dy=y-gesture.y;if(Math.hypot(dx,dy)>2)moved=true;if(p.length===1)api()?.orbit(dx,dy);else{api()?.pan(dx,dy);const d=Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y);if(gesture.d)api()?.zoom(d/gesture.d,x,y);}begin();});
function end(e){if(!points.has(e.pointerId))return;const tap=e.type==='pointerup'&&points.size===1&&!moved&&!multi;points.delete(e.pointerId);if(points.size)begin();else{gesture=null;if(tap){const code=api()?.pick(e.clientX,e.clientY);if(code)options.onSelect(code);else options.onClear();}}}for(const name of ['pointerup','pointercancel','lostpointercapture'])svg.addEventListener(name,end);
svg.addEventListener('wheel',e=>{e.preventDefault();api()?.zoom(Math.exp(-e.deltaY*.001),e.clientX,e.clientY);},{passive:false});
for(const id of ['mapHome','atlasFit'])document.getElementById(id).addEventListener('click',()=>{options.onClear();api()?.reset();});document.getElementById('mapLocate').addEventListener('click',()=>{const p=options.getPosition();if(p)api()?.focus(p[0],p[1]);});
document.querySelectorAll('[data-shelf]').forEach(el=>{el.setAttribute('tabindex','0');el.setAttribute('role','button');el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();options.onSelect(el.dataset.shelf);}});});
svg.setAttribute('tabindex','0');svg.addEventListener('keydown',e=>{if(e.target!==svg)return;const arrows={ArrowLeft:[-30,0],ArrowRight:[30,0],ArrowUp:[0,-20],ArrowDown:[0,20]};if(arrows[e.key]){e.preventDefault();api()?.orbit(...arrows[e.key]);}if(e.key==='Home')api()?.reset();});
window.addEventListener('blur',()=>{points.clear();gesture=null;});return {select(x,y){api()?.focus(x,y);},clear(){}};
};
