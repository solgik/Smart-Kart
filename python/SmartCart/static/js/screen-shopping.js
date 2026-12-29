(() => {
  'use strict';
  const $=id=>document.getElementById(id),faults=new Set(['WAITING_USER','OBSTACLE_STOP','LOW_BATTERY','ERROR','EMERGENCY_STOP']);
  function setBasket(open){document.body.classList.toggle('basket-collapsed',!open);$('basketToggle').setAttribute('aria-expanded',String(open));$('basketToggle').setAttribute('aria-label',open?'쇼핑 목록 접기':'쇼핑 목록 펼치기');$('basketToggle').firstChild.textContent=open?'›':'‹';document.dispatchEvent(new Event('smartcart:layout'));}
  $('basketToggle').addEventListener('click',()=>setBasket(document.body.classList.contains('basket-collapsed')));
  let mapScene=null,catalogPage=0;
  const pageSize=()=>innerHeight<780?4:6;
  let cart=null,products=[],category='전체',connected=false,view='map',socket,listSignature='',noticeTimer,zoom=1,busy=false;
  const setText=(id,value)=>{$(id).textContent=value;};
  const show=(id,visible)=>{$(id).hidden=!visible;};
  function message(value){clearTimeout(noticeTimer);setText('notice',value);show('notice',!!value);if(value)noticeTimer=setTimeout(()=>show('notice',false),6500);}
  async function api(path,data,method){const options={credentials:'same-origin',cache:'no-store'};if(data!==undefined){options.method=method||'POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(data);}const response=await fetch(path,options);const result=await response.json();if(!response.ok)throw Error(result.error||'작업에 실패했습니다, 다시 시도하세요.');return result;}
  async function run(fn){if(busy)return;busy=true;renderActions();try{await fn();}catch(error){message(error.message);}finally{busy=false;renderActions();}}
  function icon(name){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),use=document.createElementNS(svg.namespaceURI,'use');svg.setAttribute('class','icon');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');use.setAttribute('href','#i-'+name);svg.append(use);return svg;}
  function go(next){view=next;document.body.dataset.screenView=next;document.body.classList.remove('shelf-half-open');setText('previewRoute',next==='navigation'?'계속 고르기':'경로 만들기');$('previewRoute').classList.toggle('store-primary',next!=='navigation');$('previewRoute').classList.toggle('store-secondary',next==='navigation');show('browsePanel',view==='browse');show('navigationPanel',true);show('screenTaskActions',true);document.body.classList.toggle('is-guiding-view',view==='navigation');for(const [id,name] of [['showBrowse','browse'],['showNavigation','navigation']]){if(next===name)$(id).setAttribute('aria-current','page');else $(id).removeAttribute('aria-current');}renderActions();}
  function renderCatalog(){
    const query=$('screenSearch').value.trim().toLowerCase();
    const visible=products.filter(p=>(category==='전체'||p.category===category)&&[p.name,p.category,p.shelf_code||''].some(value=>value.toLowerCase().includes(query)));
    setText('catalogCount',`매장 상품 / ${visible.length} 종`);show('catalogEmpty',!visible.length);$('screenProducts').replaceChildren();
    const size=pageSize(),pages=Math.max(1,Math.ceil(visible.length/size));catalogPage=Math.min(catalogPage,pages-1);setText('catalogPage',`${catalogPage+1} / ${pages}`);$('catalogPrev').disabled=catalogPage===0;$('catalogNext').disabled=catalogPage>=pages-1;
    visible.slice(catalogPage*size,(catalogPage+1)*size).forEach(product=>{const card=document.createElement('article');card.className='store-product';card.dataset.product=product.id;
      const code=document.createElement('span');code.className='product-shelf';code.textContent=product.shelf_code||'위치 등록 예정';
      const art=icon('cart');art.classList.add('product-art');const name=document.createElement('h3');name.textContent=product.name;
      const area=document.createElement('p');area.textContent=product.category;const bottom=document.createElement('div');bottom.className='product-bottom';
      const selected=document.createElement('span');selected.dataset.selected=product.id;
      const add=document.createElement('button');add.type='button';add.className='product-add';add.textContent='＋ 추가';add.setAttribute('aria-label','추가'+product.name);
      add.addEventListener('click',()=>run(async()=>{const wasRunning=cart?.running_task;update((await api('/api/screen/items',{product_id:product.id,quantity:1})).cart);if(wasRunning)message('목록을 수정하고 안내를 일시정지했습니다, 확인 후 직접 계속을 눌러 주세요.');}));
      bottom.append(selected,add);card.append(code,art,name,area,bottom);$('screenProducts').append(card);
    });renderSelected();renderActions();
  }
  function renderCategories(){const names=['전체',...new Set(products.map(p=>p.category))];$('screenCategories').replaceChildren();names.forEach(name=>{const button=document.createElement('button'),label=document.createElement('span'),count=document.createElement('small');button.type='button';label.textContent=({'유제품 코너':'유제품','여행용품 코너':'여행용품','스포츠·아웃도어 코너':'스포츠·아웃도어'}[name]||name.replace(/코너$/,''));button.setAttribute('aria-label',name);button.title=name;count.textContent=String(name==='전체'?products.length:products.filter(p=>p.category===name).length).padStart(2,'0');button.setAttribute('aria-pressed',String(name===category));button.append(label,count);button.addEventListener('click',()=>{category=name;catalogPage=0;renderCategories();renderCatalog();});$('screenCategories').append(button);});}
  function renderSelected(){document.querySelectorAll('[data-selected]').forEach(element=>{const row=cart?.items.find(item=>item.product_id===Number(element.dataset.selected));element.textContent=row?`선택됨 ${row.quantity} 개`:'눌러서 목록에 추가';element.closest('.store-product')?.classList.toggle('is-selected',!!row);});}
  async function editItem(item,data,method){const wasRunning=cart?.running_task;update((await api('/api/screen/items/'+encodeURIComponent(item.id),data,method||'PATCH')).cart);if(wasRunning)message('안내가 일시정지되었습니다, 목록 수정 후 직접 계속을 눌러 주세요.');}
  function renderList(){
    const items=cart?.items||[],signature=JSON.stringify(items);if(signature===listSignature)return;listSignature=signature;
    const focused=document.activeElement,focusId=focused?.dataset.item,focusKind=focused?.dataset.kind;
    $('screenList').replaceChildren();show('screenBasketEmpty',!items.length);show('screenList',!!items.length);
    items.forEach(item=>{const row=document.createElement('div');row.className='basket-item'+(item.purchased?' purchased':'');row.dataset.shelf=item.location?.shelf_code||'';
      const copy=document.createElement('div');copy.className='basket-item-copy';const name=document.createElement('strong');name.textContent=item.name;
      const location=document.createElement('small');location.textContent=item.purchased?'✓ 담기 완료':item.location?`${item.location.area} · ${item.location.shelf_code}`:'위치 미등록';copy.append(name,location);
      const controls=document.createElement('div');controls.className='basket-item-actions';
      for(const delta of [-1,1]){if(delta>0){const qty=document.createElement('output');qty.textContent=item.quantity;controls.append(qty);}const button=document.createElement('button');button.type='button';button.textContent=delta<0?'−':'＋';button.dataset.item=item.id;button.dataset.kind=String(delta);button.dataset.minmax=String(delta<0?item.quantity<=1:item.quantity>=99);button.setAttribute('aria-label',(delta<0?'줄이기':'늘리기')+item.name+'수량');button.addEventListener('click',()=>run(()=>editItem(item,{quantity:item.quantity+delta})));controls.append(button);}
      const remove=document.createElement('button');remove.type='button';remove.className='remove';remove.textContent='삭제';remove.dataset.item=item.id;remove.dataset.kind='delete';remove.setAttribute('aria-label','삭제'+item.name);remove.addEventListener('click',()=>run(async()=>{if(confirm('이번 목록에서 삭제“'+item.name+'”?'))await editItem(item,{},'DELETE');}));controls.append(remove);row.append(copy,controls);$('screenList').append(row);
    });renderSelected();
    if(focusId)[...$('screenList').querySelectorAll('[data-item]')].find(el=>el.dataset.item===focusId&&el.dataset.kind===focusKind)?.focus();
  }
  let directionSignature='',selectedShelf=null;
  function drawDirections(routePoints){
    const currentLeg=cart?.movement_path||[];let points=currentLeg.length>1?currentLeg:routePoints;
    if(currentLeg.length<=1){const target=(cart?.target||cart?.route?.next_stop)?.point;if(target){const end=points.findIndex(p=>Math.hypot(p[0]-target[0],p[1]-target[1])<.1);if(end>=0)points=points.slice(0,end+1);}}
    const svg=$('supermarketMap');let flow=$('routeFlow'),arrows=$('routeDirections');
    if(!flow){flow=document.createElementNS(svg.namespaceURI,'polyline');flow.id='routeFlow';flow.setAttribute('class','route-flow');$('routePath').after(flow);arrows=document.createElementNS(svg.namespaceURI,'g');arrows.id='routeDirections';flow.after(arrows);}
    flow.setAttribute('points',points.map(p=>p.join(',')).join(' '));
    svg.classList.toggle('route-paused',(!!cart?.running_task&&!cart.active)||cart?.state==='COMPLETED'||!connected);svg.classList.toggle('route-preview',!cart?.running_task);
    const signature=JSON.stringify(points);if(signature!==directionSignature){directionSignature=signature;arrows.replaceChildren();for(let i=1;i<points.length;i++){const a=points[i-1],b=points[i],dx=b[0]-a[0],dy=b[1]-a[1],length=Math.hypot(dx,dy),angle=Math.atan2(dy,dx)*180/Math.PI;for(let d=22;d<length;d+=42){const marker=document.createElementNS(svg.namespaceURI,'path');marker.setAttribute('d','M -5 -5 L 1 0 L -5 5');marker.setAttribute('class','route-chevron');marker.setAttribute('transform',`translate(${a[0]+dx*d/length},${a[1]+dy*d/length}) rotate(${angle})`);arrows.append(marker);}}}
    const leg=cart?.movement_path||[],a=leg[0]||points[0],b=leg.find((p,i)=>i&&Math.hypot(p[0]-a[0],p[1]-a[1])>.1)||points[1];
    let direction=cart?.active?'화살표를 따라 이동하세요':'경로 생성 완료 · 화살표가 다음 목적지를 가리킵니다';
    if(a&&b){const dx=b[0]-a[0],dy=b[1]-a[1],arrow=Math.abs(dx)>Math.abs(dy)?(dx>0?'→':'←'):(dy>0?'↓':'↑');direction=arrow+' 통로를 따라 이동하세요'+(cart?.target?.kind==='exit'?' · 계산대로 이동':'');}
    if(cart?.state==='PAUSED'||faults.has(cart?.state))direction='정지됨 · 확인 후 직접 계속하세요';
    if(cart?.state==='ARRIVED')direction='진열대에 도착했습니다 · 담기를 확인해 주세요';if(cart?.state==='COMPLETED')direction='이번 안내가 종료되었습니다';
    setText('screenDirection',direction);
  }
  function clearShelfSelection(){selectedShelf=null;$('mapFocusArea')?.remove();mapScene?.clear();document.querySelectorAll('[data-shelf]').forEach(el=>{el.classList.remove('shelf-inspected','shelf-group-selected');el.setAttribute('aria-pressed','false');});show('mapInspector',false);show('catalogPanel',true);}
  function selectShelf(code){selectedShelf=code;
    const shelf=[...document.querySelectorAll('[data-shelf]')].find(el=>el.dataset.shelf===code),face=shelf?.querySelector('rect');
    const x=face?Number(face.getAttribute('x'))+Number(face.getAttribute('width'))/2:495;
    const y=face?Number(face.getAttribute('y'))+Number(face.getAttribute('height'))/2:560;
    go('browse');document.body.classList.add('shelf-half-open');show('mapInspector',true);show('catalogPanel',false);mapScene?.select(x,y);
    const svg=$('supermarketMap');$('mapTapFeedback')?.remove();const feedback=document.createElementNS(svg.namespaceURI,'circle');feedback.id='mapTapFeedback';feedback.setAttribute('class','map-tap-feedback');feedback.setAttribute('cx',x);feedback.setAttribute('cy',y);feedback.setAttribute('r','23');feedback.setAttribute('aria-hidden','true');$('storeWorld').append(feedback);
    const category=products.find(p=>p.shelf_code===code)?.category;
    const codes=new Set(category?products.filter(p=>p.category===category).map(p=>p.shelf_code):[code]);
    document.querySelectorAll('[data-shelf]').forEach(el=>{el.classList.toggle('shelf-inspected',el.dataset.shelf===code);const raised=codes.has(el.dataset.shelf);el.classList.toggle('shelf-group-selected',raised);el.setAttribute('aria-pressed',String(raised));});
    $('mapFocusArea')?.remove();
    if(face){const area=document.createElementNS($('supermarketMap').namespaceURI,'rect');area.id='mapFocusArea';area.setAttribute('x',Number(face.getAttribute('x'))-6);area.setAttribute('y',Number(face.getAttribute('y'))-6);area.setAttribute('width',Number(face.getAttribute('width'))+12);area.setAttribute('height',Number(face.getAttribute('height'))+12);area.setAttribute('rx','13');area.setAttribute('class','terminal-focus-area');area.setAttribute('aria-hidden','true');shelf.before(area);}
    const rows=products.filter(p=>p.shelf_code===code);setText('mapShelfTitle',code==='checkout'?'계산대':code+' · '+(rows[0]?.category||'상품 진열대'));
    setText('mapShelfHint',code==='checkout'?'상품을 모두 담으면, 카트가 통로를 따라 이곳으로 안내합니다.도착 후 직접 결제해 주세요.':'누르기“추가”이번 목록에 추가; 현재 안내 목적지는 바로 변경되지 않습니다.');$('mapShelfProducts').replaceChildren();
    rows.forEach(product=>{const row=document.createElement('div'),name=document.createElement('span'),button=document.createElement('button');row.className='inspector-product';name.textContent=product.name;button.type='button';button.textContent='＋ 추가';button.setAttribute('aria-label','지도에서 추가'+product.name);button.addEventListener('click',()=>run(async()=>{const wasRunning=cart?.running_task;update((await api('/api/screen/items',{product_id:product.id,quantity:1})).cart);message(wasRunning?'안내를 일시정지하고 목록을 수정했습니다, 직접 계속을 눌러 주세요.':'추가됨 '+product.name);}));row.append(name,button);$('mapShelfProducts').append(row);});
  }
  function renderMap(){if(!cart)return;const route=cart.route,points=cart.mode==='follow'?cart.movement_path:route.points;
    $('routePath').setAttribute('points',(points||[]).map(p=>p.join(',')).join(' '));drawDirections(points||[]);$('motionTrail').setAttribute('points',(cart.trail||[]).map(p=>p.join(',')).join(' '));
    for(const [id,point,visible] of [['virtualPosition',cart.position,cart.position_valid],['simUser',cart.user_position,cart.safety_inputs.user_present],['simObstacle',cart.obstacle_position,!!cart.obstacle_position]]){$(id).toggleAttribute('hidden',!visible);if(point){$(id).setAttribute('cx',point[0]);$(id).setAttribute('cy',point[1]);}}
    let presence=$('cartPresenceRing');if(!presence){presence=document.createElementNS($('supermarketMap').namespaceURI,'circle');presence.id='cartPresenceRing';presence.setAttribute('class','cart-presence-ring');presence.setAttribute('r','14');presence.setAttribute('aria-hidden','true');$('virtualPosition').before(presence);}presence.setAttribute('cx',cart.position[0]);presence.setAttribute('cy',cart.position[1]);presence.toggleAttribute('hidden',!cart.position_valid||!connected);
    document.querySelectorAll('.map-door').forEach(door=>door.classList.toggle('checkout-target',Number(door.getAttribute('x'))>300&&(cart.target||route.next_stop)?.kind==='exit'));
    const shelf=(cart.target||route.next_stop)?.shelf_code;document.querySelectorAll('[data-shelf]').forEach(el=>el.classList.toggle('shelf-active',cart.mode==='guide'&&el.dataset.shelf===shelf));
    const warnings=route.warnings||[];show('screenRouteWarnings',!!warnings.length);setText('screenRouteWarnings',warnings.map(w=>w.name+': '+w.reason).join('; '));
  }
  function renderActions(){const data=cart,local=data?.shopping_source==='screen',ready=connected&&(local?data.screen_control_ready:data?.paired&&data.phone_control_ready),inputs=data?.safety_inputs;
    const healthy=ready&&inputs.communication_ok&&inputs.sensor_ok&&inputs.localization_ok&&inputs.user_present&&inputs.battery_percent>=15&&!inputs.emergency_stop&&!inputs.obstacle;
    const running=!!data?.running_task,active=!!data?.active,arrived=data?.state==='ARRIVED';
    const rules={screenStart:[!running&&view==='navigation',healthy&&(data?.mode==='follow'||(data?.progress.remaining>0||data?.route?.next_stop?.kind==='exit'))],screenPause:[active,ready],screenResume:[running&&!active&&!arrived,healthy],screenTaken:[arrived,ready],screenLater:[arrived,ready],screenFinish:[running,ready]};

    for(const [id,[visible,enabled]] of Object.entries(rules)){show(id,visible);$(id).disabled=busy||!enabled;}
    setText('previewRoute',view==='navigation'?'계속 고르기':running?'안내로 돌아가기':'경로 만들기');$('previewRoute').classList.toggle('store-primary',view==='browse'&&!running);$('previewRoute').classList.toggle('store-secondary',view!=='browse'||running);
    $('previewRoute').disabled=busy||!connected||!data?.items.length;$('newScreenSession').disabled=busy||!connected||running||!!data?.paired;
    document.querySelectorAll('.product-add,.basket-item-actions button,.inspector-product button').forEach(button=>button.disabled=busy||!connected||button.dataset.minmax==='true');
    setText('screenStart',data?.mode==='follow'?'자유 따라가기 시작':data?.route?.next_stop?.kind==='exit'?'계산대로 이동':'안내 시작');
  }
  function update(data){document.body.dataset.taskState=data.state;document.body.classList.toggle('has-shopping-items',!!data.items.length);if($('expandedMapStatus')){setText('expandedMapStatus',data.message);$('expandedMapStatus').classList.toggle('map-alert',faults.has(data.state));}const previous=cart;if(data.paired&&data.items.length&&(!previous?.paired||!previous?.items.length))setBasket(true);cart=data;renderList();renderActions();renderMap();const local=data.shopping_source==='screen',items=data.items;
    setText('screenItemCount',items.length);setText('shoppingProgressText',`${data.progress.done} / ${data.progress.total} 종`);$('shoppingProgressBar').max=Math.max(1,data.progress.total);$('shoppingProgressBar').value=data.progress.done;setText('screenSource',data.paired?'App 가져오기 완료':'화면에서 선택');
    setText('screenImportInfo',data.paired?'휴대폰에서 가져옴 App · 목록 실시간 동기화':local?'화면에서 상품 선택, 선택 후 경로를 만드세요.':'진열대를 눌러 쇼핑을 시작하거나, QR 코드로 목록을 가져오세요.');
    setText('basketSummary',items.length?`${items.length} 종 / ${items.reduce((n,i)=>n+i.quantity,0)} 개 · 담기 완료 ${data.progress.done} 종`:'선택한 상품 없음');
    setText('screenState',(data.mode==='follow'?'자유 따라가기 · ':'')+data.state_label);
    const target=data.target||data.route.next_stop;let title=target?`${target.shelf_code} · ${target.items.map(i=>i.name).join('、')}`:'구매할 상품부터 골라 보세요';
    if(target?.kind==='exit')title='계산대 · 상품을 모두 담았습니다';
    document.querySelectorAll('.basket-item').forEach(row=>row.classList.toggle('is-next-stop',data.mode==='guide'&&!row.classList.contains('purchased')&&!!target?.shelf_code&&row.dataset.shelf===target.shelf_code));
    if(data.mode==='follow')title='자유 쇼핑 · 시뮬레이션 사용자 따라가기';if(data.state==='COMPLETED')title=data.message.includes('계산대')?'계산대 도착 · 직접 결제해 주세요':'이번 쇼핑이 종료되었습니다';
    setText('screenTarget',title);setText('screenMessage',!connected?'화면과 서버 연결이 끊겼습니다, 조작할 수 없습니다.':data.running_task||data.state==='COMPLETED'||faults.has(data.state)?data.message:items.length?(view==='navigation'?'경로가 준비되었습니다, 누르세요“안내 시작”출발.':'누르세요“경로 만들기”경로 확인.'):'지도에서 진열대를 선택하거나, 왼쪽에서 상품을 검색하세요.');
    show('screenSafety',faults.has(data.state));setText('screenSafety',data.message);$('screenSafety').classList.toggle('emergency',data.state==='EMERGENCY_STOP');
    setText('screenDistance',data.mode==='follow'?`사용자 거리 ${data.user_distance_m??'—'} m · SIM`:`목표까지 ${data.target_distance_m??'—'} m · SIM`);setText('screenProgress',`담기 완료 ${data.progress.done} / ${data.progress.total}`);setText('screenBattery',`시뮬레이션 배터리 ${Math.round(data.battery_percent)}%`);
    if(data.paired&&!previous?.paired){go('navigation');if($('pairingDialog').open)$('pairingDialog').close();message('App 목록을 가져왔습니다, 확인 후 안내 시작을 눌러 주세요.');}
    if(previous?.paired&&!data.paired){go('browse');message('휴대폰 연결이 해제되었습니다, 이제 화면에서 직접 상품을 고를 수 있습니다.');}
  }
  document.addEventListener('pointerup',e=>{if(view!=='browse'||e.target.closest('#browsePanel,.store-basket,.sao-command-rail,.store-footer,.store-header,dialog,#supermarketMap,.atlas-map-tools'))return;clearShelfSelection();go('map');});
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('pairingDialog').open){clearShelfSelection();go('map');}});
  async function refresh(){update((await api('/api/mvp/state?role=screen')).cart);}
  go('map');
  $('catalogBackdrop').addEventListener('click',()=>{clearShelfSelection();go('map');});
  $('catalogPrev').addEventListener('click',()=>{catalogPage--;renderCatalog();});$('catalogNext').addEventListener('click',()=>{catalogPage++;renderCatalog();});let resizeTimer;window.addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(renderCatalog,150);});
  $('showBrowse').addEventListener('click',()=>{clearShelfSelection();go('browse');});$('mapHome').addEventListener('click',()=>go('map'));$('showNavigation').addEventListener('click',()=>go('navigation'));$('previewRoute').addEventListener('click',()=>go(view==='navigation'?'browse':'navigation'));
  $('screenSearch').addEventListener('input',()=>{catalogPage=0;clearShelfSelection();renderCatalog();});
  $('clearMapShelf').addEventListener('click',clearShelfSelection);$('backToCatalog').addEventListener('click',clearShelfSelection);
  $('newScreenSession').addEventListener('click',()=>run(async()=>{if(confirm('다음 고객 쇼핑 시작?현재 화면의 목록이 사라집니다, App 목록에는 영향을 주지 않습니다.')){update((await api('/api/screen/new-session',{})).cart);clearShelfSelection();go('browse');}}));
  document.querySelectorAll('[data-screen-action]').forEach(button=>button.addEventListener('click',()=>run(async()=>{const action=button.dataset.screenAction;if(action==='finish'&&!confirm('이번 작업을 종료할까요?담지 않은 상품은 유지됩니다.'))return;update((await api('/api/task/action',{action,role:'screen'})).cart);}))); 
  mapScene=window.createStoreMap({onSelect:selectShelf,onClear:()=>{clearShelfSelection();go('map');},getPosition:()=>cart?.position_valid?cart.position:null,notify:message});
  $('screenFullscreen').addEventListener('click',()=>{const result=document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen?.();result?.catch(()=>message('브라우저의 전체 화면 기능을 사용하세요.'));});
  socket=io({auth:{role:'screen'}});socket.on('connect',()=>{connected=true;setText('screenNetwork','화면 서비스 연결됨');socket.emit('screen_heartbeat');refresh().catch(e=>message(e.message));});socket.on('system_updated',update);socket.on('pairing_status',data=>document.dispatchEvent(new CustomEvent('smartcart:pairing',{detail:data})));
  socket.on('disconnect',()=>{connected=false;setText('screenNetwork','연결이 끊겼습니다');renderActions();});socket.on('connect_error',()=>{connected=false;setText('screenNetwork','재연결 중…');renderActions();});socket.on('action_error',data=>message(data.message));
  const heartbeat=setInterval(()=>{if(socket.connected)socket.emit('screen_heartbeat');},2000);
  api('/api/screen/catalog').then(result=>{products=result.products;renderCategories();renderCatalog();}).catch(e=>message(e.message));refresh().catch(e=>message(e.message));
  window.addEventListener('pagehide',()=>{clearInterval(heartbeat);socket.disconnect();});
})();

