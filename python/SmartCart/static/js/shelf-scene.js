import * as THREE from '../vendor/three/three.module.min.js';

// All fixtures are authored as geometry in the same metre-free map coordinates as SQLite.
const host=document.getElementById('inlineMapHost'),svg=document.getElementById('supermarketMap'),world=document.getElementById('storeWorld');
let renderer;
try {
  renderer=new THREE.WebGLRenderer({alpha:true,antialias:true,powerPreference:'high-performance'});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.75));
  renderer.setClearColor(0x000000,0);renderer.outputColorSpace=THREE.SRGBColorSpace;
  renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=.93;
  renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  const canvas=renderer.domElement;canvas.id='shelfSceneCanvas';canvas.setAttribute('aria-hidden','true');host.prepend(canvas);
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(40,1,1,5000);
  scene.add(new THREE.HemisphereLight(0xf3f7ff,0x56616e,1.25));
  const key=new THREE.DirectionalLight(0xffffff,3.1);key.position.set(-80,1150,700);key.target.position.set(495,0,305);key.castShadow=true;
  key.shadow.mapSize.set(2048,2048);Object.assign(key.shadow.camera,{left:-760,right:760,top:650,bottom:-650,near:100,far:2000});key.shadow.bias=-.0003;key.shadow.normalBias=.35;key.shadow.radius=3;scene.add(key,key.target);
  const fill=new THREE.DirectionalLight(0xc2d6ed,.65);fill.position.set(1100,400,-300);scene.add(fill);
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(6000,6000),new THREE.ShadowMaterial({opacity:.13}));ground.rotation.x=-Math.PI/2;ground.position.set(495,-.15,305);ground.receiveShadow=true;scene.add(ground);
  const grid=new THREE.GridHelper(6000,200,0xaeb8a8,0xaeb8a8);grid.position.set(495,-.05,305);grid.material.transparent=true;grid.material.opacity=.012;grid.material.depthWrite=false;scene.add(grid);
  const material=(color,roughness=.55,metalness=.05)=>new THREE.MeshStandardMaterial({color,roughness,metalness});
  const mat={frame:material('#697580',.55,.3),silver:material('#d9e0e7',.45,.36),shelf:material('#c1ccd6',.62,.2),dark:material('#343f4b'),wood:material('#b3aaa0',.9),woodDark:material('#776f67',.86),tray:material('#f1eee4'),glass:new THREE.MeshPhysicalMaterial({color:'#d4e9e3',roughness:.07,metalness:.06,transparent:true,opacity:.16,depthWrite:false,side:THREE.DoubleSide}),screen:material('#447c93',.23,.18),white:material('#edf1f5'),rubber:material('#303946'),fabric:material('#7a8c97',.95),fruitA:material('#d6b869',.82),fruitB:material('#8fac65',.83),fruitC:material('#cb8a65',.78),meat:material('#ba8b82',.85),light:new THREE.MeshStandardMaterial({color:'#ecffff',emissive:'#b4e3e9',emissiveIntensity:.55}),stock0:material('#90a4ad'),stock1:material('#b9afa2'),stock2:material('#a0adb4'),stock3:material('#ab9990')};
  const boxGeo=new THREE.BoxGeometry(1,1,1),sphereGeo=new THREE.SphereGeometry(1,10,7),cylinderGeo=new THREE.CylinderGeometry(1,1,1,12),coneGeo=new THREE.ConeGeometry(1,1,4),torusGeo=new THREE.TorusGeometry(1,.16,6,18);
  const batches=new Map(),fadeMaterials=new Map();let code='';
  function part(geo,material,x,y,z,sx,sy,sz,rx=0,ry=0,rz=0){const wall=(!code&&y>3&&(sx>300||sz>300||z<20&&y>25))||(code&&sy>30&&(sx<5||sz<5));if(wall&&!material.transparent){if(!fadeMaterials.has(material.uuid)){const copy=material.clone();copy.transparent=true;copy.userData.occluder=true;fadeMaterials.set(material.uuid,copy);}material=fadeMaterials.get(material.uuid);}if(code&&code!=='checkout'){y*=1.28;sy*=1.28;}const key=geo.uuid+material.uuid;if(!batches.has(key))batches.set(key,{geo,material,rows:[]});const p=new THREE.Vector3(x,y,z),q=new THREE.Quaternion().setFromEuler(new THREE.Euler(rx,ry,rz));batches.get(key).rows.push({matrix:new THREE.Matrix4().compose(p,q,new THREE.Vector3(sx,sy,sz)),code});}
  const box=(x,y,z,w,h,d,m,rx=0,ry=0,rz=0)=>part(boxGeo,m,x,y,z,w,h,d,rx,ry,rz);
  // Store footprint: a raised floor with open entrance/checkout and low perimeter edges.
  const floorMat=material('#a7b1bd',.82),edgeMat=material('#6c7b8a',.52,.25),stripeMat=material('#ced7df',.6);
  box(495,-5,300,990,9,600,edgeMat);box(495,-.8,300,984,1.5,594,floorMat);
  box(495,7,4,990,14,8,mat.silver);box(4,7,300,8,14,600,mat.silver);box(986,7,300,8,14,600,mat.silver);
  for(const [x,w] of [[30,60],[290,260],[745,490]])box(x,3,596,w,6,8,edgeMat);
  box(495,.2,14,960,.6,2,stripeMat);box(14,.2,300,2,.6,570,stripeMat);box(976,.2,300,2,.6,570,stripeMat);
  const ball=(x,y,z,r,m,squash=1)=>part(sphereGeo,m,x,y,z,r,r*squash,r);
  const cylinder=(x,y,z,r,h,m,rx=0)=>part(cylinderGeo,m,x,y,z,r,h,r,rx);
  // A continuous landscape around the store, deliberately excluded from product picking.
  const paving=material('#c9d3dc',.95),stone=material('#b4c2ca',.9),foliage=material('#7d9590',.95);
  const landscape=material('#d9e5e9',.95),leaves=material('#aabcb8',.94),bark=material('#8c9495',.9),pathMat=material('#bdccd4',.94),buildingMat=material('#d6dfe5',.85);
  function island(cx,cz,rx,rz,index){const shape=new THREE.Shape();for(let i=0;i<=32;i++){const a=i/32*Math.PI*2,k=1+Math.sin(a*3+index)*.10;const x=cx+Math.cos(a)*rx*k,z=cz+Math.sin(a)*rz*k;if(!i)shape.moveTo(x,-z);else shape.lineTo(x,-z);}const g=new THREE.ExtrudeGeometry(shape,{depth:4,bevelEnabled:true,bevelSegments:1,steps:1,bevelSize:2,bevelThickness:2,curveSegments:24});g.rotateX(-Math.PI/2);const mesh=new THREE.Mesh(g,landscape);mesh.position.y=-14;mesh.receiveShadow=true;scene.add(mesh);}
  function walkway(points,width){const curve=new THREE.CatmullRomCurve3(points.map(p=>new THREE.Vector3(p[0],-9,p[1]))),vertices=[],normals=[];for(let i=0;i<80;i++){for(const [j,side] of [[i,-1],[i,1],[i+1,-1],[i,1],[i+1,1],[i+1,-1]]){const q=curve.getPoint(j/80),d=curve.getTangent(j/80);vertices.push(q.x-d.z*width/2*side,q.y,q.z+d.x*width/2*side);normals.push(0,1,0);}}const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(vertices,3));geometry.setAttribute('normal',new THREE.Float32BufferAttribute(normals,3));const mesh=new THREE.Mesh(geometry,pathMat);mesh.receiveShadow=true;scene.add(mesh);}
  box(495,-17,300,1260,7,850,paving);
  walkway([[-600,780],[-220,710],[160,790],[620,780],[1100,740],[1580,900]],48);
  walkway([[-450,-430],[-280,-80],[-245,350],[-220,710],[-430,1150]],40);
  walkway([[1460,-420],[1250,-80],[1250,320],[1300,710],[1540,1130]],40);
  walkway([[-450,-430],[0,-255],[480,-265],[1000,-230],[1460,-420]],46);
  const gardens=[[-225,120,120,200],[-205,585,115,170],[1210,130,125,210],[1215,620,120,170],[160,-245,230,120],[820,-250,245,120],[160,875,250,130],[850,900,260,145]];
  // Original branching models informed by the EZ-Tree reference; no third-party assets bundled.
  const branchGeo=new THREE.CylinderGeometry(.42,1,1,7),leafShape=new THREE.Shape();leafShape.moveTo(0,-1);leafShape.quadraticCurveTo(-.7,-.25,-.45,.45);leafShape.quadraticCurveTo(-.2,.9,0,1.2);leafShape.quadraticCurveTo(.8,.35,.4,-.3);leafShape.closePath();const leafGeo=new THREE.ShapeGeometry(leafShape,3);
  const leafMat=material('#8ca18c',.94),needleMat=material('#718a84',.95),snowMat=material('#eaf1f3',.94);leafMat.side=THREE.DoubleSide;needleMat.side=THREE.DoubleSide;leafMat.userData.seasonalLeaves=true;snowMat.userData.seasonalSnow=true;
  bark.color.set('#786f66');
  function twig(a,b,r,m=bark){const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b),delta=end.clone().sub(start),center=start.add(end).multiplyScalar(.5),q=new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),delta.clone().normalize()),rot=new THREE.Euler().setFromQuaternion(q);part(branchGeo,m,center.x,center.y,center.z,r,delta.length(),r,rot.x,rot.y,rot.z);}
  function tree(x,z,h,seed,evergreen){const rand=(()=>{let n=seed*173+19;return()=>{n=(Math.imul(n,1664525)+1013904223)>>>0;return n/4294967296;};})();
    const leanX=(rand()-.5)*8,leanZ=(rand()-.5)*7,trunk=[];for(let i=0;i<=5;i++)trunk.push([x+leanX*(i/5)**1.3,-10+h*i/5,z+leanZ*i/5]);for(let i=1;i<trunk.length;i++)twig(trunk[i-1],trunk[i],3.1*(1-(i-1)/6));
    const branchCount=evergreen?12:8;
    for(let j=0;j<branchCount;j++){const y=-10+h*(.32+j/branchCount*.61),angle=j*2.399+rand()*.65,length=h*(evergreen?.32*(1-j/branchCount)+.06:.23+rand()*.17),root=[x+leanX*(y+10)/h,y,z+leanZ*(y+10)/h],mid=[root[0]+Math.cos(angle)*length*.58,y+length*.12,root[2]+Math.sin(angle)*length*.58],end=[root[0]+Math.cos(angle)*length,y+length*.44,root[2]+Math.sin(angle)*length];twig(root,mid,1.25*(1-j/branchCount*.65));twig(mid,end,.7);
      if(j%2===0)twig([mid[0],mid[1]+1,mid[2]],[end[0],end[1]+1,end[2]],.65,snowMat);
      for(let fork=0;fork<3;fork++){const sign=fork-1,a=angle+sign*.6,tip=[end[0]+Math.cos(a)*length*.35,end[1]+length*(.16+rand()*.15),end[2]+Math.sin(a)*length*.35];twig(mid,tip,.38);
        for(let k=0;k<(evergreen?24:20);k++){const f=rand(),px=mid[0]+(tip[0]-mid[0])*f+(rand()-.5)*8,py=mid[1]+(tip[1]-mid[1])*f+(rand()-.5)*5,pz=mid[2]+(tip[2]-mid[2])*f+(rand()-.5)*8,size=evergreen?1.6:3.4+rand()*2.4;part(leafGeo,evergreen?needleMat:leafMat,px,py,pz,size*(evergreen?.45:1),size,1,rand()*2.4,rand()*6.28,rand()*6.28);}
      }
    }
  }
  for(let n=0;n<gardens.length;n++){const [x,z,rx,rz]=gardens[n];island(x,z,rx,rz,n);for(let i=0;i<3;i++){const a=i*2.4+n,px=x+Math.cos(a)*rx*.5,pz=z+Math.sin(a)*rz*.5;tree(px,pz,65+(n*7+i*13)%30,n*7+i,n%3===0&&i===0);}}
  // Two articulated pavilions: real window recesses, piers and roof edges, not painted boxes.
  const windowMat=new THREE.MeshPhysicalMaterial({color:'#718b9b',roughness:.18,metalness:.15,transparent:true,opacity:.65,side:THREE.DoubleSide});
  for(const [x,z,w] of [[-340,-520,175],[1290,-510,210]]){const d=85,base=-10,levels=2;box(x,base-1,z,w+12,5,d+12,stone);box(x,base+37,z-d/2, w,74,5,buildingMat);for(const side of [-1,1])box(x+side*w/2,base+37,z,5,74,d,buildingMat);
    for(let floor=0;floor<levels;floor++){const y=base+floor*36,front=z+d/2;box(x,y+5,front,w,10,5,buildingMat);box(x,y+32,front,w,8,5,buildingMat);for(let i=0;i<=4;i++)box(x-w/2+i*w/4,y+20,front,5,25,5,buildingMat);for(let i=0;i<4;i++){const px=x-w/2+(i+.5)*w/4;box(px,y+20,front-5,w/4-6,22,.8,windowMat);for(const dx of [-1,1])box(px+dx*(w/8-3),y+20,front-2,1,23,2,mat.frame);box(px,y+19,front-2,w/4-5,1,2,mat.frame);box(px,y+8,front+2,w/4-3,2,9,stone);}}
    box(x,base+76,z,w+12,4,d+12,mat.silver);box(x,base+79,z,w-8,2,d-8,stone);for(const dx of [-1,1])box(x+dx*(w/2+3),base+79,z,2,5,d+12,mat.silver);
    box(x,base+28,z+d/2+13,52,3,28,mat.silver);for(const dx of [-22,22])box(x+dx,base+12,z+d/2+23,2,30,2,mat.frame);box(x,base+1,z+d/2+25,70,4,38,stone);
  }
  // Three open shade pavilions and slatted benches frame the curved paths.
  for(const [x,z] of [[-230,340],[1240,440],[510,-240]]){for(const dx of [-35,35])for(const dz of [-24,24])box(x+dx,22,z+dz,2.3,65,2.3,mat.silver);for(let i=0;i<9;i++)box(x-42+i*10,56,z,4,2,68,stone);for(let i=0;i<4;i++)box(x,4,z-12+i*7,65,3,5,mat.woodDark);}
  for(const [x,z] of [[100,720],[850,730],[-220,10],[1250,30]]){for(let i=0;i<4;i++)box(x,3,z+i*5,70,3,3.5,mat.woodDark);for(const dx of [-25,25])box(x+dx,-4,z+8,3,12,16,mat.silver);}
  for(let i=0;i<18;i++){const x=-220+i*85,z=i%2?-180:720;cylinder(x,9,z,2,36,mat.silver);box(x,28,z,8,4,8,mat.light);}
  function landscapeSeason(){const season=document.body.dataset.season||'winter',colors={winter:['#dce8ed','#8da9a3'],spring:['#c8d7c1','#a0b2a0'],summer:['#b7ccbd','#8da89e'],autumn:['#d9cbb6','#baaa90']}[season];landscape.color.set(colors[0]);leaves.color.set(colors[1]);leafMat.color.set(season==='autumn'?'#b99861':season==='spring'?'#a7b997':'#819a89');for(const mesh of instances){if(mesh.material.userData.seasonalLeaves)mesh.visible=season!=='winter';if(mesh.material.userData.seasonalSnow)mesh.visible=season==='winter';}renderer.shadowMap.needsUpdate=true;if(typeof requestRender==='function')requestRender();}
  // The observer is installed after render state exists below.
  const stock=(n)=>mat['stock'+(n%4)];
  // Architecture stays outside the existing road graph and shelf pick targets.
  const wallWarm=material('#b3beca',.85),wallBlue=material('#6b8093',.7),green=material('#789b80',.9);
  box(495,31,3,982,62,6,wallWarm);box(495,64,4,990,4,11,mat.silver);
  box(495,51,8,970,2,1.5,mat.light);box(495,9,9,970,5,2,edgeMat);
  for(let x=24;x<980;x+=78){box(x,31,8,2,58,2,mat.silver);}
  for(const x of [115,310,505,700,895]){
    box(x,36,10,124,29,3,wallBlue);box(x,36,12,112,21,1,mat.white);
    box(x,36,13,76,1.5,1,mat.frame);
  }
  for(const x of [4,986]){box(x,13,300,7,26,588,wallWarm);box(x,28,300,11,3,592,mat.silver);for(let z=50;z<570;z+=100){box(x,17,z,9,20,3,edgeMat);box(x,25,z,9,2,68,mat.light);}}
  function planter(x,z){box(x,7,z,22,14,22,mat.white);box(x,15,z,19,2,19,mat.dark);for(let i=0;i<5;i++){const a=i*1.26;ball(x+Math.cos(a)*5,24+i%2*5,z+Math.sin(a)*5,6,green,1.8);}}
  for(const [x,z] of [[25,565],[180,565],[930,565]])planter(x,z);
  // Small canopy and striped welcome mat mark the entrance without blocking it.
  box(105,.4,574,72,.8,26,wallBlue);for(let x=73;x<140;x+=8)box(x,1,574,2,.5,22,mat.white);
  box(64,26,594,3,52,3,mat.silver);box(146,26,594,3,52,3,mat.silver);box(105,53,594,90,4,18,mat.silver);box(105,50,585,80,1,2,mat.light);
  function wallSign(text,x,w){const c=document.createElement('canvas');c.width=512;c.height=96;const ctx=c.getContext('2d');ctx.fillStyle='#f6f8f4';ctx.fillRect(0,0,512,96);ctx.fillStyle='#50717d';ctx.font='500 38px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(text,256,48);const texture=new THREE.CanvasTexture(c);texture.colorSpace=THREE.SRGBColorSpace;const sign=new THREE.Mesh(new THREE.PlaneGeometry(w,18),new THREE.MeshBasicMaterial({map:texture}));sign.position.set(x,43,13);scene.add(sign);}
  wallSign('SMARTCART',310,130);wallSign('MARKET / SC-001',797,130);
  function bottle(x,y,z,color){cylinder(x,y+4,z,2.35,8,color);ball(x,y+8,z,2.25,color,.55);cylinder(x,y+10,z,1.05,3,mat.silver);cylinder(x,y+4.5,z,2.39,2.8,mat.white);}
  function rack(x,z,toys=false,drinks=false){
    box(x+18,3,z+28,36,6,56,mat.dark);
    for(const px of [2,34])for(const pz of [2,54])box(x+px,25,z+pz,1.7,44,1.7,mat.frame);
    for(const h of [8,22,36]){
      box(x+18,h,z+28,35,1.7,55,mat.shelf);box(x+18,h+1,z+55,35,2.8,1.1,mat.silver);box(x+18,h+1.6,z+55.65,11,2.1,.3,mat.dark);box(x+18,h+1.6,z+55.84,6.5,.5,.1,mat.white);
      for(let row=0;row<3;row++)for(let col=0;col<2;col++){
        const px=x+10+col*15,pz=z+10+row*17;
        if(drinks)bottle(px,h+1,pz,stock(row+col));
        else if(toys){box(px,h+6,pz,11,9,12,stock(row+col));box(px,h+6,pz+6.1,7,3,.3,mat.white);}
        else{const ph=8+(row+col)%3;box(px,h+1+ph/2,pz,10,ph,12,stock(row+col));box(px,h+1+ph/2,pz+6.1,7,2.5,.3,mat.tray);}
      }
    }
    for(const pz of [2,54])box(x+18,48,z+pz,36,2.6,3,mat.silver);
    box(x+2,28,z+28,1,37,54,mat.shelf);
  }
  function produce(x,z){
    for(const [dx,dz] of [[6,3],[77,3],[24,35],[96,35]]){
      box(x+dx+20,6,z+dz+10,40,12,20,mat.woodDark);box(x+dx+20,12.5,z+dz+10,40,2,20,mat.wood);
      for(const ex of [0,40])box(x+dx+ex,16,z+dz+10,1.5,6,21,mat.wood);
      for(const ez of [0,20])box(x+dx+20,16,z+dz+ez,40,6,1.5,mat.wood);
      for(let n=0;n<8;n++){const px=x+dx+5+(n%4)*9.5,pz=z+dz+5+Math.floor(n/4)*9;ball(px,16,pz,3.7,[mat.fruitA,mat.fruitB,mat.fruitC][Math.floor(dx/30)%3]);cylinder(px,20,pz,.35,1.6,mat.woodDark);}
    }
  }
  function fridge(x,z){
    box(x+69,4,z+27,138,8,51,mat.frame);box(x+69,31,z+3,138,55,4,mat.frame);
    for(const px of [1,137])box(x+px,31,z+27,2,55,50,mat.silver);
    box(x+69,59,z+3,138,3,5,mat.silver);box(x+69,59,z+51,138,3,4,mat.silver);box(x+69,57,z+49,132,1.5,1.5,mat.light);
    for(const h of [13,28,43]){box(x+69,h,z+28,135,1.4,43,mat.shelf);for(let row=0;row<3;row++)for(let n=0;n<18;n++){box(x+5+n*7.4,h+5,z+14+row*12,5.2,8.5,7,mat.white);box(x+5+n*7.4,h+5,z+17.6+row*12,5.2,2.5,.2,stock(n));}}
    for(let n=0;n<7;n++){box(x+10+n*19.7,31,z+51,18,51,.7,mat.glass);box(x+1+n*19.7,31,z+51,1,52,1.2,mat.frame);box(x+17+n*19.7,30,z+52.3,.8,12,1,mat.silver);}
  }
  function meatCounter(x,z){
    box(x+69,10,z+27,138,20,48,mat.frame);box(x+69,20,z+27,138,2,49,mat.silver);box(x+69,9,z+51,137,9,1,mat.shelf);
    box(x+69,25,z+6,138,11,4,mat.shelf);
    for(let n=0;n<8;n++){box(x+10+n*16,23,z+30,13,2,23,mat.tray);ball(x+10+n*16,25,z+29,5.5,mat.meat,.35);}
    for(const px of [1,137])box(x+px,33,z+29,1,24,44,mat.glass);
    box(x+69,33,z+50,136,23,.7,mat.glass);box(x+69,45,z+29,138,.7,45,mat.glass);box(x+69,45,z+51,139,1.4,1.4,mat.silver);
  }
  function digital(x,z){
    for(const px of [6,130])for(const pz of [5,45])box(x+px,11,z+pz,3,22,3,mat.frame);
    box(x+68,23,z+25,138,4,50,mat.white);
    for(let n=0;n<4;n++){const px=x+17+n*33;box(px,26,z+30,23,1.5,18,mat.frame);box(px,34,z+21,22,16,1.7,mat.frame,-.12);box(px,34,z+22.05,19,12,.2,mat.screen,-.12);box(px,26.9,z+29,16,.2,9,mat.dark);box(px,26.9,z+35,6,.2,3,mat.silver);}
  }
  function luggage(x,z){
    box(x+69,1.5,z+28,139,3,51,mat.frame);
    for(let n=0;n<5;n++){const px=x+13+n*28;box(px,21,z+27,21,32,14,stock(n));for(const dx of [-6,0,6])box(px+dx,21,z+34.2,.7,24,.8,mat.silver);for(const dx of [-6,6]){box(px+dx,40,z+27,.7,8,.7,mat.silver);cylinder(px+dx,4,z+27,1.8,2,mat.rubber,Math.PI/2);}box(px,44,z+27,13,1.3,1.3,mat.frame);}
  }
  function car(x,y,z,n){box(x,y+3,z,14,4,8,stock(n));box(x,y+6,z-1,7,4,7,stock(n));box(x,y+6,z+2.7,5,2.5,.3,mat.screen);for(const dx of [-4.5,4.5])for(const dz of [-4.3,4.3])cylinder(x+dx,y+1,z+dz,2.3,1.5,mat.rubber,Math.PI/2);}
  function toys(x,z){
    for(let n=0;n<2;n++){const px=x+n*73;box(px+31,3,z+28,62,6,54,mat.frame);for(const dx of [2,60])for(const dz of [2,52])box(px+dx,22,z+dz,1.8,40,1.8,mat.silver);
      for(const h of [8,27]){box(px+31,h,z+27,62,2,54,mat.shelf);for(let k=0;k<2;k++){car(px+16+k*29,h+1,z+38,k+n);for(let t=0;t<3;t++)box(px+10+k*29+t*7,h+5,z+12,6,7,7,stock(t+n));}}
    }
  }
  function outdoors(x,z,chairs){
    box(x+69,1.5,z+27,137,3,52,mat.frame);
    if(!chairs){for(let n=0;n<3;n++){const px=x+22+n*45;part(coneGeo,mat.fabric,px,16,z+26,19,29,21,0,Math.PI/4);box(px,15,z+41,.8,28,.8,mat.silver);}}
    else for(let n=0;n<4;n++){const px=x+16+n*34;box(px,13,z+24,22,1.8,20,mat.fabric);box(px,25,z+15,22,21,1.3,mat.fabric,-.12);for(const dx of [-10,10]){box(px+dx,9,z+24,1.4,22,1.4,mat.silver,.7);box(px+dx,9,z+24,1.4,22,1.4,mat.silver,-.7);}}
  }
  const shelfMetrics=[];
  document.querySelectorAll('[data-shelf]').forEach(el=>{code=el.dataset.shelf;const r=el.querySelector('.fixture-hit'),x=Number(r.getAttribute('x')),z=Number(r.getAttribute('y'));const before=[...batches.values()].reduce((n,b)=>n+b.rows.length,0);
    if(code.startsWith('A'))produce(x,z);else if(code.startsWith('B'))fridge(x,z);else if(code.startsWith('C'))meatCounter(x,z);else if(code.startsWith('H'))digital(x,z);else if(code.startsWith('I'))luggage(x,z);else if(code.startsWith('J'))outdoors(x,z,code==='J02');else if(code.startsWith('G'))toys(x,z);else for(let n=0;n<3;n++)rack(x+5+n*47,z, false,code.startsWith('E'));
    shelfMetrics.push({code,parts:[...batches.values()].reduce((n,b)=>n+b.rows.length,0)-before});
  });
  code='checkout';for(const x of [285,340,395]){box(x+16,8,563,33,16,26,mat.shelf);box(x+13,17,563,23,1,20,mat.dark);box(x+29,23,558,8,8,1.2,mat.frame);box(x+29,23,559,6,5,.2,mat.screen);}
  const instances=[];let total=0;
  for(const batch of batches.values()){
    const mesh=new THREE.InstancedMesh(batch.geo,batch.material,batch.rows.length);mesh.userData.codes=batch.rows.map(r=>r.code);batch.rows.forEach((r,i)=>{mesh.setMatrixAt(i,r.matrix);mesh.setColorAt(i,new THREE.Color(1,1,1));});mesh.castShadow=!batch.material.transparent;mesh.receiveShadow=!batch.material.transparent;mesh.instanceMatrix.needsUpdate=true;mesh.instanceColor.needsUpdate=true;mesh.computeBoundingSphere();scene.add(mesh);instances.push(mesh);total+=batch.rows.length;
  }
  renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
  const raycaster=new THREE.Raycaster(),mouse=new THREE.Vector2();let renderFrame=0,lastSize='',lastView=null,contextLost=false;
  const target=new THREE.Vector3(495,0,300);let yaw=0,elevation=.85,distance=1300,fitDistance=1800;
  const labelLayer=document.createElementNS(svg.namespaceURI,'g');labelLayer.id='orbitLabels';svg.append(labelLayer);
  const labels=[...world.querySelectorAll('.shelf-code,.door-label')].map(source=>{const text=document.createElementNS(svg.namespaceURI,'text');text.textContent=source.textContent;text.setAttribute('class','orbit-label');text.setAttribute('text-anchor','middle');const code=source.closest('[data-shelf]')?.dataset.shelf;if(code){text.setAttribute('tabindex','0');text.setAttribute('role','button');text.setAttribute('aria-label','보기'+code+'진열대');text.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();window.smartCartMapOptions?.onSelect(code);}});}labelLayer.append(text);return {text,x:Number(source.getAttribute('x')),z:Number(source.getAttribute('y'))};});
  const routeLine=new THREE.Line(new THREE.BufferGeometry(),new THREE.LineBasicMaterial({color:'#168de0'}));scene.add(routeLine);
  const routePulse=new THREE.Mesh(new THREE.SphereGeometry(3,8,6),new THREE.MeshBasicMaterial({color:'#b6e9ff'}));scene.add(routePulse);let routePoints=[];
  const routeArrows=new THREE.LineSegments(new THREE.BufferGeometry(),new THREE.LineBasicMaterial({color:'#0876c4'}));scene.add(routeArrows);
  const cartMarker=new THREE.Mesh(new THREE.ConeGeometry(8,16,3),new THREE.MeshStandardMaterial({color:'#168bd3',emissive:'#116ba0',emissiveIntensity:.2}));cartMarker.rotation.x=Math.PI;scene.add(cartMarker);
  function screenPoint(x,y,z){const p=new THREE.Vector3(x,y,z).project(camera);return {x:(p.x+1)*host.clientWidth/2,y:(1-p.y)*host.clientHeight/2,z:p.z};}
  function updateLabels(){for(const label of labels){const p=screenPoint(label.x,3,label.z);label.text.setAttribute('x',p.x);label.text.setAttribute('y',p.y);label.text.hidden=p.z>1||p.z<-1;label.text.style.display=p.z>1||p.z<-1?'none':'';}}
  let routeSignature='';
  function updateRoute(){const source=document.getElementById('routeFlow')||document.getElementById('routePath'),value=source?.getAttribute('points')||'';if(value!==routeSignature){routeSignature=value;const points=value.trim().split(/\s+/).filter(Boolean).map(s=>s.split(',').map(Number));routePoints=points;routeLine.geometry.dispose();routeLine.geometry=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(p[0],1.5,p[1])));const segments=[];for(let i=1;i<points.length;i++){const [x,z]=points[i-1],dx=points[i][0]-x,dz=points[i][1]-z,len=Math.hypot(dx,dz);for(let d=20;d<len;d+=36){const px=x+dx*d/len,pz=z+dz*d/len;segments.push(new THREE.Vector3(px-dx/len*5-dz/len*4,2,pz-dz/len*5+dx/len*4),new THREE.Vector3(px,2,pz),new THREE.Vector3(px,2,pz),new THREE.Vector3(px-dx/len*5+dz/len*4,2,pz-dz/len*5-dx/len*4));}}routeArrows.geometry.dispose();routeArrows.geometry=new THREE.BufferGeometry().setFromPoints(segments);}
  const marker=document.getElementById('virtualPosition');cartMarker.visible=!marker.hidden&&!marker.hasAttribute('hidden');cartMarker.position.set(Number(marker.getAttribute('cx')),12,Number(marker.getAttribute('cy')));}
  function requestRender(){if(!renderFrame)renderFrame=requestAnimationFrame(()=>{renderFrame=0;updateRoute();updateLabels();routePulse.visible=routePoints.length>1&&!svg.classList.contains('route-paused');if(routePulse.visible){const edges=routePoints.slice(1).map((p,i)=>Math.hypot(p[0]-routePoints[i][0],p[1]-routePoints[i][1])),sum=edges.reduce((a,b)=>a+b,0);let along=(performance.now()*.06)%Math.max(1,sum);for(let i=0;i<edges.length;i++){if(along<=edges[i]){const a=routePoints[i],b=routePoints[i+1],q=along/Math.max(.001,edges[i]);routePulse.position.set(a[0]+(b[0]-a[0])*q,3,a[1]+(b[1]-a[1])*q);break;}along-=edges[i];}}renderer.render(scene,camera);if(routePulse.visible)setTimeout(requestRender,50);});}
  function sync(){const w=host.clientWidth,h=host.clientHeight;if(!w||!h)return;lastView={};if(lastSize!==w+'x'+h){renderer.setSize(w,h,false);lastSize=w+'x'+h;}camera.aspect=w/h;svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.setAttribute('preserveAspectRatio','none');
    const basket=document.body.classList.contains('basket-collapsed')?{left:host.getBoundingClientRect().right-35}:document.querySelector('.store-basket').getBoundingClientRect(),box=host.getBoundingClientRect(),panel=document.getElementById('browsePanel'),left=document.body.classList.contains('shelf-half-open')&&!panel.hidden?panel.getBoundingClientRect().right-box.left+20:80,center=(left+basket.left-box.left-20)/2;camera.setViewOffset(w,h,w/2-center,30,w,h);
    camera.position.set(target.x+Math.sin(yaw)*Math.cos(elevation)*distance,Math.sin(elevation)*distance,target.z+Math.cos(yaw)*Math.cos(elevation)*distance);camera.lookAt(target);camera.updateProjectionMatrix();camera.updateMatrixWorld();const fade=THREE.MathUtils.clamp((fitDistance-distance)/(fitDistance-550),0,1);for(const material of fadeMaterials.values()){material.opacity=1-fade*.82;material.depthWrite=fade<.4;}requestRender();}
  function reset(){target.set(495,0,300);yaw=0;elevation=.85;distance=1300;
    const box=host.getBoundingClientRect(),right=(document.body.classList.contains('basket-collapsed')?box.right-35:document.querySelector('.store-basket').getBoundingClientRect().left)-box.left-20,usableW=Math.max(220,right-80),usableH=Math.max(180,host.clientHeight-230);
    for(let i=0;i<8;i++){sync();const projected=[];for(const x of [0,990])for(const y of [0,85])for(const z of [0,600])projected.push(screenPoint(x,y,z));const width=Math.max(...projected.map(p=>p.x))-Math.min(...projected.map(p=>p.x)),height=Math.max(...projected.map(p=>p.y))-Math.min(...projected.map(p=>p.y));distance*=Math.max(width/usableW,height/usableH)/.92;distance=THREE.MathUtils.clamp(distance,800,3000);}
    fitDistance=distance;sync();}
  function orbit(dx,dy){yaw-=dx*.006;elevation=THREE.MathUtils.clamp(elevation+dy*.004,.28,1.40);sync();}
  function pan(dx,dy){const scale=distance*.00065;target.x=THREE.MathUtils.clamp(target.x-dx*Math.cos(yaw)*scale-dy*Math.sin(yaw)*scale,100,890);target.z=THREE.MathUtils.clamp(target.z+dx*Math.sin(yaw)*scale-dy*Math.cos(yaw)*scale,60,550);sync();}
  function floorAt(clientX,clientY){const box=canvas.getBoundingClientRect();mouse.set((clientX-box.left)/box.width*2-1,-(clientY-box.top)/box.height*2+1);raycaster.setFromCamera(mouse,camera);return raycaster.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,1,0),0),new THREE.Vector3());}
  function zoom(ratio,x,y){const box=host.getBoundingClientRect();x??=box.left+box.width/2;y??=box.top+box.height/2;const before=floorAt(x,y);distance=THREE.MathUtils.clamp(distance/ratio,550,fitDistance);sync();const after=floorAt(x,y);if(before&&after){target.add(before.sub(after));target.x=THREE.MathUtils.clamp(target.x,-150,1140);target.z=THREE.MathUtils.clamp(target.z,-100,700);sync();}}
  function focus(x,z){target.set(x,0,z);distance=Math.min(distance,1050);sync();}
  function pick(x,y){if(contextLost)return null;const b=canvas.getBoundingClientRect();mouse.set((x-b.left)/b.width*2-1,-(y-b.top)/b.height*2+1);raycaster.setFromCamera(mouse,camera);for(const hit of raycaster.intersectObjects(instances,false)){const value=hit.object.userData.codes[hit.instanceId];if(value)return value;}return null;}
  const selectionOutline=new THREE.LineLoop(new THREE.BufferGeometry(),new THREE.LineBasicMaterial({color:'#4a8aab',transparent:true,opacity:.9}));selectionOutline.visible=false;scene.add(selectionOutline);let outlinedCode=null;
  function highlight(){const chosen=document.querySelector('[data-shelf].shelf-inspected')?.dataset.shelf,target=document.querySelector('[data-shelf].shelf-active')?.dataset.shelf;
    const emphasized=chosen||target;
    if(emphasized!==outlinedCode){outlinedCode=emphasized;const shelf=[...document.querySelectorAll('[data-shelf]')].find(el=>el.dataset.shelf===emphasized),r=shelf?.querySelector('.fixture-hit');selectionOutline.visible=!!r;if(r){const x=Number(r.getAttribute('x')),z=Number(r.getAttribute('y'));selectionOutline.geometry.dispose();selectionOutline.geometry=new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(x-4,.4,z-4),new THREE.Vector3(x+144,.4,z-4),new THREE.Vector3(x+144,.4,z+69),new THREE.Vector3(x-4,.4,z+69)]);}}
    for(const mesh of instances){mesh.userData.codes.forEach((value,i)=>mesh.setColorAt(i,new THREE.Color(value===emphasized?.78:1,value===emphasized?.94:1,value===emphasized?1.12:1)));mesh.instanceColor.needsUpdate=true;}requestRender();
  }
  new MutationObserver(highlight).observe(world,{attributes:true,subtree:true,attributeFilter:['class']});
  document.addEventListener('smartcart:layout',sync);new ResizeObserver(sync).observe(host);new MutationObserver(requestRender).observe(world,{subtree:true,attributes:true,childList:true,attributeFilter:['points','cx','cy','hidden']});world.setAttribute('transform','matrix(1 0 0 1 0 0)');reset();
  canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();contextLost=true;document.body.classList.remove('has-real-shelves');document.body.dataset.mapRenderer='fallback';document.getElementById('mapRenderStatus').hidden=false;});
  canvas.addEventListener('webglcontextrestored',()=>{contextLost=false;renderer.shadowMap.needsUpdate=true;if(lastView)sync(lastView.m,lastView.w,lastView.h);document.body.classList.add('has-real-shelves');document.body.dataset.mapRenderer='webgl';document.getElementById('mapRenderStatus').hidden=true;});
  landscapeSeason();new MutationObserver(landscapeSeason).observe(document.body,{attributes:true,attributeFilter:['data-season']});
  window.smartCart3D={pick,orbit,pan,zoom,reset,focus,view:()=>({yaw,elevation,distance,target:target.toArray()}),stats:()=>({wallOpacity:[...fadeMaterials.values()][0]?.opacity,highlightedShelf:outlinedCode,revision:THREE.REVISION,shelves:shelfMetrics,instances:total,batches:instances.length,triangles:renderer.info.render.triangles,drawCalls:renderer.info.render.calls,shadowMap:renderer.shadowMap.enabled}),project:(x,y,z)=>{const p=new THREE.Vector3(x,y,z).project(camera);return {x:(p.x+1)*host.clientWidth/2,y:(1-p.y)*host.clientHeight/2};}};
  document.body.classList.add('has-real-shelves');document.body.dataset.mapRenderer='webgl';document.getElementById('mapRenderStatus').hidden=true;highlight();
} catch(error) {
  renderer?.dispose();document.getElementById('shelfSceneCanvas')?.remove();document.body.dataset.mapRenderer='fallback';document.getElementById('mapRenderStatus').hidden=false;
  const notice=document.getElementById('notice');notice.textContent='현재 브라우저에서 3D 렌더링을 사용할 수 없습니다, 간단한 지도를 표시합니다.';notice.hidden=false;
  console.warn('SmartCart 3D renderer could not initialize:',error.message);
}
