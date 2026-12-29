(()=>{
'use strict';const host=document.getElementById('inlineMapHost'),canvas=document.createElement('canvas');canvas.id='seasonCanvas';canvas.setAttribute('aria-hidden','true');host.prepend(canvas);const backgroundContext=canvas.getContext('2d'),snowCanvas=document.createElement('canvas');snowCanvas.id='snowOverlay';snowCanvas.setAttribute('aria-hidden','true');host.append(snowCanvas);const snowContext=snowCanvas.getContext('2d');let ctx=backgroundContext;const toggle=document.getElementById('seasonToggle'),menu=document.getElementById('seasonMenu'),reduced=matchMedia('(prefers-reduced-motion: reduce)');let season='winter',w=1,h=1,frame=0,last=0,camera=null,pendingTap=null;
const bursts=[];
const names={spring:'✿',summer:'☀',autumn:'❧',winter:'❄'},particles=Array.from({length:65},(_,i)=>({x:Math.random(),y:Math.random(),r:1+Math.random()*2.6,s:.025+Math.random()*.04,a:Math.random()*6.28}));
function close(){menu.hidden=true;toggle.setAttribute('aria-expanded','false');}toggle.addEventListener('click',()=>{menu.hidden=!menu.hidden;toggle.setAttribute('aria-expanded',String(!menu.hidden));});document.addEventListener('pointerdown',e=>{if(!e.target.closest('.season-control'))close();});document.addEventListener('keydown',e=>{if(e.key==='Escape')close();});
function choose(value){bursts.length=0;season=value;document.body.dataset.season=value;toggle.textContent=names[value]+' 배경';menu.querySelectorAll('[data-season]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.season===value)));try{localStorage.setItem('smartcart-season',value);}catch{}close();draw(0);}
menu.querySelectorAll('[data-season]').forEach(b=>b.addEventListener('click',()=>choose(b.dataset.season)));try{const saved=localStorage.getItem('smartcart-season');if(names[saved])season=saved;}catch{}choose(season);
function resize(){w=host.clientWidth;h=host.clientHeight;const d=Math.min(devicePixelRatio||1,1.5);canvas.width=w*d;canvas.height=h*d;snowCanvas.width=w*d;snowCanvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);snowContext.setTransform(d,0,0,d,0,0);draw(0);}new ResizeObserver(resize).observe(host);document.getElementById('supermarketMap').addEventListener('smartcart:map-camera',e=>{camera=e.detail.m;if(reduced.matches)draw(0);});
function syncCamera(){const m=document.getElementById('storeWorld').transform.baseVal.consolidate()?.matrix;if(m)camera={a:m.a,d:m.d,e:m.e,f:m.f};}
function outsideStore(x,y){if(window.smartCart3D?.view)return !window.smartCart3D.pick(x+host.getBoundingClientRect().left,y+host.getBoundingClientRect().top);syncCamera();if(!camera)return false;const m=camera;return x<m.e-14*m.a||x>m.e+1004*m.a||y<m.f-110*m.d||y>m.f+620*m.d;}
function position(p){return {x:p.x*w+Math.sin(p.a)*12,y:p.y*h};}

function snowVisible(x,y){const basket=document.body.classList.contains('basket-collapsed')?{left:host.getBoundingClientRect().right-35}:document.querySelector('.store-basket').getBoundingClientRect(),box=host.getBoundingClientRect();return x>65&&x<basket.left-box.left-10&&y>78&&y<h-75;}
function snowCount(){return Math.max(14,Math.min(30,Math.round(w*h/43000)));}
function placeSnow(p){p.x=Math.random();p.y=-.025;}
function nearestSnow(x,y){if(season!=='winter'||!snowVisible(x,y))return null;let hit=null,dist=52;for(const p of particles.slice(0,snowCount())){if(p.cooldown>0)continue;const pos=position(p),d=Math.hypot(pos.x-x,pos.y-y);if(d<dist&&snowVisible(pos.x,pos.y)){hit=p;dist=d;}}return hit;}
function shelfAt(e){return !!e.target.closest('[data-shelf],.map-door,.door-label')||!!window.smartCart3D?.pick(e.clientX,e.clientY);}

function crystal(radius){ctx.beginPath();for(let j=0;j<6;j++){const a=j*Math.PI/3,c=Math.cos(a),s=Math.sin(a);ctx.moveTo(0,0);ctx.lineTo(c*radius,s*radius);for(const k of [.48,.72]){const x=c*radius*k,y=s*radius*k;for(const side of [-1,1]){const b=a+side*.85;ctx.moveTo(x,y);ctx.lineTo(x-Math.cos(b)*radius*.23,y-Math.sin(b)*radius*.23);}}}ctx.stroke();}
function shatter(x,y,anchored){if(season!=='winter'||!snowVisible(x,y))return;const hit=anchored||nearestSnow(x,y);if(!hit)return;const pos=position(hit);hit.cooldown=.9;placeSnow(hit);for(let i=0;i<18;i++){const a=i*Math.PI/9,force=35+Math.random()*75;bursts.push({x:pos.x,y:pos.y,vx:Math.cos(a)*force,vy:Math.sin(a)*force-20,life:0,angle:a,size:2+Math.random()*3});}bursts.splice(0,Math.max(0,bursts.length-144));canvas.dispatchEvent(new CustomEvent('smartcart:snow-shatter',{detail:{x:pos.x,y:pos.y}}));draw(0);}
document.addEventListener('pointerdown',e=>{if(e.isPrimary&&e.button===0&&!shelfAt(e)&&!e.target.closest('button,input,dialog,#browsePanel,.store-basket,.store-header,.store-footer,.sao-command-rail')){const box=host.getBoundingClientRect();pendingTap={id:e.pointerId,x:e.clientX,y:e.clientY,snow:nearestSnow(e.clientX-box.left,e.clientY-box.top)};}else pendingTap=null;},true);
document.addEventListener('pointerup',e=>{if(!pendingTap||e.pointerId!==pendingTap.id)return;const p=pendingTap;pendingTap=null;if(Math.hypot(e.clientX-p.x,e.clientY-p.y)>8||shelfAt(e))return;const b=host.getBoundingClientRect();shatter(e.clientX-b.left,e.clientY-b.top,p.snow);},true);document.addEventListener('pointercancel',()=>pendingTap=null,true);

// Background-only scenery; the existing store-footprint clip protects the map.

function foreground(time){
 const palettes={winter:['#a8c6dd66','#d6e6f1cf','#ffffffed'],spring:['#b6cbb56e','#c6d9bdc7','#e4ecd6e8'],summer:['#8dc9ce5e','#b2d9d9ae','#e6efe3e0'],autumn:['#c6a77763','#d5b77fb2','#eed9afe8']};
 const colors=palettes[season];
 for(let layer=0;layer<3;layer++){const y=h*(.855+layer*.044);ctx.fillStyle=colors[layer];ctx.beginPath();ctx.moveTo(0,h);ctx.lineTo(0,y-12);ctx.bezierCurveTo(w*.17,y-48+layer*11,w*.28,y+42,w*.48,y+4);ctx.bezierCurveTo(w*.67,y-35,w*.82,y+21,w,y-22);ctx.lineTo(w,h);ctx.closePath();ctx.fill();}
 if(season==='spring'){
   for(let i=0;i<32;i++){const x=(i*79)%w,y=h*.90+Math.sin(i*1.3)*18;ctx.strokeStyle='#79997887';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x,y+15);ctx.quadraticCurveTo(x+Math.sin(time+i)*3,y+2,x+4,y-9);ctx.stroke();if(i%2===0){for(let k=0;k<5;k++){const a=k*1.257;ctx.fillStyle=i%3?'#edbfd1c9':'#fff9ebed';ctx.beginPath();ctx.ellipse(x+4+Math.cos(a)*4,y-9+Math.sin(a)*4,3.3,2.4,a,0,Math.PI*2);ctx.fill();}}}
 }else if(season==='summer'){
   ctx.strokeStyle='#f3ffffb0';ctx.lineWidth=1.5;for(let i=0;i<3;i++){ctx.beginPath();const y=h*(.86+i*.025);ctx.moveTo(0,y);ctx.bezierCurveTo(w*.2,y-25,w*.35,y+28,w*.5,y);ctx.bezierCurveTo(w*.75,y-26,w*.8,y+14,w,y-18);ctx.stroke();}
   for(const x of [18,w-25]){ctx.strokeStyle='#7fa3918a';for(let i=0;i<7;i++){ctx.beginPath();ctx.moveTo(x+i*5,h*.94);ctx.quadraticCurveTo(x+i*5+10,h*.86,x+i*5+Math.sin(time+i)*4,h*.82+i%3*7);ctx.stroke();}}
 }else if(season==='autumn'){
   for(let i=0;i<45;i++){const x=(i*83)%w,y=h*.90+Math.sin(i*1.9)*15;ctx.save();ctx.translate(x,y);ctx.rotate(i*.9);ctx.fillStyle=i%2?'#b9804d8a':'#d0a54d99';ctx.beginPath();ctx.ellipse(0,0,5+i%4,2.7,0,0,Math.PI*2);ctx.fill();ctx.restore();}
 }else{
   // Small rounded snow hummocks and fine ice filigree at the outer edges.
   for(let i=0;i<10;i++){const x=(i*151)%w,y=h*.915+Math.sin(i*1.7)*12;ctx.fillStyle='#fafeffdf';ctx.beginPath();ctx.ellipse(x,y,13+i%4*6,3+i%3,0,Math.PI,Math.PI*2);ctx.fill();}
   ctx.strokeStyle='#effaff8c';ctx.lineWidth=1;for(const x of [5,w-5]){for(let i=0;i<6;i++){const y=h*.65+i*22;ctx.beginPath();ctx.moveTo(x,y+14);ctx.lineTo(x+(x<10?22:-22),y-6);ctx.moveTo(x+(x<10?9:-9),y+6);ctx.lineTo(x+(x<10?8:-8),y-6);ctx.stroke();}}
 }
}

function atmosphere(){const time=reduced.matches?0:last/1000;
  ctx.save();
  foreground(time);
  if(season==='winter'){
    for(let i=0;i<11;i++){const progress=(time*.10+i*.091)%1,x=progress*(w+260)-130,y=h*(.12+(i%4)*.21)+Math.sin(progress*6+i)*18;ctx.globalAlpha=Math.sin(progress*Math.PI)*.55;ctx.strokeStyle='#eaf7ff';ctx.lineWidth=i%3===0?2.4:1;ctx.beginPath();ctx.moveTo(x-90,y);ctx.bezierCurveTo(x-20,y-18,x+50,y+16,x+115,y-8);ctx.stroke();}ctx.globalAlpha=1;
  }else if(season==='spring'){
    // Blossom branches enter from the edges, leaving the middle open.
    for(const mirror of [false,true]){ctx.save();ctx.translate(mirror?w:0,h*.18);ctx.scale(mirror?-1:1,1);ctx.strokeStyle='#7e99807a';ctx.lineWidth=3;ctx.beginPath();ctx.moveTo(-5,110);ctx.quadraticCurveTo(40,0,150,-35);ctx.stroke();for(let i=0;i<10;i++){const x=15+i*13,y=83-i*12+Math.sin(i)*12;ctx.strokeStyle='#829a7a70';ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+11,y-22);ctx.stroke();for(let k=0;k<5;k++){const a=k*Math.PI*.4;ctx.fillStyle=i%2?'#e6afc1a8':'#fff6f3eb';ctx.beginPath();ctx.ellipse(x+11+Math.cos(a)*5,y-22+Math.sin(a)*5,4,3,a,0,Math.PI*2);ctx.fill();}ctx.fillStyle='#d1ad60c0';ctx.beginPath();ctx.arc(x+11,y-22,2,0,Math.PI*2);ctx.fill();}ctx.restore();}
    for(let i=0;i<24;i++){const x=((i*.137+time*.007)%1)*w,y=h*(.12+(i*.173)% .74)+Math.sin(time*.6+i)*9;ctx.globalAlpha=.3+Math.sin(time+i)*.15;ctx.fillStyle='#d5b969';ctx.beginPath();ctx.arc(x,y,1.6,0,Math.PI*2);ctx.fill();}ctx.globalAlpha=1;
  }else if(season==='summer'){
    // Soft shafts of sunlight and slow water rings, rather than a fog overlay.
    const sun=ctx.createRadialGradient(w*.16,70,8,w*.16,70,110);sun.addColorStop(0,'#fff4bf85');sun.addColorStop(1,'#fff4bf00');ctx.fillStyle=sun;ctx.fillRect(0,0,w,h);
    for(let i=0;i<5;i++){ctx.fillStyle='#fff7ca22';const x=w*(.04+i*.065)+Math.sin(time*.2+i)*8;ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x+12,0);ctx.lineTo(x+185,h);ctx.lineTo(x+120,h);ctx.closePath();ctx.fill();}
    for(let i=0;i<7;i++){const phase=(time*.12+i*.143)%1;ctx.globalAlpha=(1-phase)*.45;ctx.strokeStyle='#6fb4c0';ctx.lineWidth=1.4;ctx.beginPath();ctx.ellipse(w*(.09+(i*.173)% .85),h*(.76+(i%3)*.06),18+phase*85,4+phase*17,0,0,Math.PI*2);ctx.stroke();}ctx.globalAlpha=1;
  }else{
    // Individual leaves collect into loose piles along the lower corners.
    for(let i=0;i<58;i++){const side=i%2,x=side?w-((i*37)%210):((i*31)%230),y=h-45-((i*19)%70);ctx.save();ctx.translate(x,y);ctx.rotate(i*1.7);ctx.fillStyle=['#b87c4d8a','#d8ab5c9c','#bd955d90'][i%3];ctx.beginPath();ctx.ellipse(0,0,5+i%4,2.5,0,0,Math.PI*2);ctx.fill();ctx.strokeStyle='#8d6f4345';ctx.lineWidth=.7;ctx.beginPath();ctx.moveTo(-5,0);ctx.lineTo(5,0);ctx.stroke();ctx.restore();}
    for(let i=0;i<6;i++){const phase=(time*.055+i*.167)%1,x=phase*(w+300)-150,y=h*(.16+i*.12);ctx.globalAlpha=Math.sin(phase*Math.PI)*.42;ctx.strokeStyle='#bf995f';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x-80,y);ctx.bezierCurveTo(x,y-30,x+40,y+35,x+110,y-4);ctx.stroke();}ctx.globalAlpha=1;
  }ctx.restore();
}

function draw(dt){syncCamera();ctx.clearRect(0,0,w,h);ctx.save();ctx.beginPath();ctx.rect(0,0,w,h);if(camera&&!window.smartCart3D?.view){const m=camera;ctx.rect(m.e-14*m.a,m.f-110*m.d,1018*m.a,730*m.d);}ctx.clip('evenodd');atmosphere();snowContext.clearRect(0,0,w,h);if(season==='winter'){ctx.restore();ctx=snowContext;ctx.save();}
for(const p of (season==='winter'?particles.slice(0,snowCount()):particles)){if(p.cooldown>0){p.cooldown-=dt;continue;}if(dt&&!reduced.matches){if(season==='winter'){p.y+=dt*p.s*.58;if(p.y>1.03)placeSnow(p);}else p.y=(p.y+dt*p.s)%1.08;p.x=(p.x+dt*(season==='winter'?.008:.006)+1)%1;p.a+=dt;}const x=p.x*w+Math.sin(p.a)*12,y=p.y*h;ctx.save();const inside=season==='winter'&&!outsideStore(x,y);if(season==='winter')ctx.globalAlpha=inside?.42:.9;ctx.translate(x,y);ctx.rotate(p.a);if(season==='winter'){const radius=(5+p.r*2.3)*(inside?.58:1);ctx.strokeStyle='#5b94b475';ctx.lineWidth=2.8;crystal(radius);ctx.strokeStyle='#ffffff';ctx.lineWidth=1.45;crystal(radius);ctx.fillStyle='#ffffff';ctx.beginPath();ctx.arc(0,0,1.6,0,Math.PI*2);ctx.fill();}else if(season==='spring'){ctx.fillStyle='#dca8bb9c';ctx.beginPath();ctx.ellipse(0,0,p.r*1.5,p.r,0,0,Math.PI*2);ctx.fill();}else if(season==='autumn'){ctx.fillStyle=p.r>2?'#ba814582':'#d5a35490';ctx.beginPath();ctx.ellipse(0,0,p.r*2,p.r,0,0,Math.PI*2);ctx.fill();ctx.strokeStyle='#946b453f';ctx.beginPath();ctx.moveTo(-p.r,0);ctx.lineTo(p.r,0);ctx.stroke();}else{ctx.fillStyle='#fff4be90';ctx.beginPath();ctx.arc(0,0,p.r*1.3,0,Math.PI*2);ctx.fill();}ctx.restore();}
for(let i=bursts.length-1;i>=0;i--){const b=bursts[i];b.life+=dt;if(b.life>.85){bursts.splice(i,1);continue;}b.x+=b.vx*dt;b.y+=b.vy*dt;b.vy+=70*dt;ctx.save();ctx.translate(b.x,b.y);ctx.rotate(b.angle+b.life*2);ctx.globalAlpha=1-b.life/.85;ctx.fillStyle='#ffffff';ctx.strokeStyle='#79a7c4';ctx.lineWidth=.7;ctx.beginPath();ctx.moveTo(-b.size,0);ctx.lineTo(0,-b.size*.65);ctx.lineTo(b.size,b.size*.4);ctx.closePath();ctx.fill();ctx.stroke();ctx.restore();}
ctx.restore();ctx=backgroundContext;}
function tick(t){frame=requestAnimationFrame(tick);if(document.hidden||(reduced.matches&&!bursts.length)){last=t;return;}if(t-last<32)return;const dt=Math.min(.05,(t-last)/1000);last=t;draw(reduced.matches?Math.min(.05,dt):dt);}frame=requestAnimationFrame(tick);reduced.addEventListener('change',()=>draw(0));window.addEventListener('pagehide',()=>cancelAnimationFrame(frame));
})();
