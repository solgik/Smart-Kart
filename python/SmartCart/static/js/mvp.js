(() => {
  'use strict';
  const $=id=>document.getElementById(id),device=document.body.dataset.device;
  let state={profile:null,items:[],preview_route:null,cart:null},connected=false,page='home',filter='all',zoom=1,socket=null;
  let simPhone=null,simHeartbeatTimer=null,noticeTimer=null,catalogTimer=null,searchVersion=0,completedRevision=null;
  const faults=new Set(['WAITING_USER','OBSTACLE_STOP','LOW_BATTERY','ERROR','EMERGENCY_STOP']);
  function text(id,value){if($(id))$(id).textContent=value;}
  function hidden(id,value){if($(id))$(id).hidden=value;}
  function notice(message){if(!$('notice'))return;clearTimeout(noticeTimer);text('notice',message);hidden('notice',!message);if(message)noticeTimer=setTimeout(()=>hidden('notice',true),7000);}
  async function api(path,data,method){
    const options={credentials:'same-origin',cache:'no-store'};
    if(data!==undefined){options.method=method||'POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(data);}
    const response=await fetch(path,options);let result;
    try{result=await response.json();}catch{throw new Error('서버 응답이 올바르지 않습니다, 연결을 확인하세요.');}
    if(!response.ok)throw new Error(result.error||'작업에 실패했습니다, 다시 시도하세요.');
    return result;
  }
  async function guarded(fn){try{return await fn();}catch(error){notice(error.message);}}
  function go(next){
    if(device!=='app')return;
    if(next==='navigation'&&(state.cart?.mode||'guide')==='follow')next='follow';
    hidden('shoppingTabs',!['list','modes','navigation','follow','completed'].includes(next));
    document.querySelectorAll('#shoppingTabs [data-go]').forEach(button=>{if(button.dataset.go===next||(next==='follow'&&button.dataset.go==='navigation'))button.setAttribute('aria-current','page');else button.removeAttribute('aria-current');});
    page=next;document.querySelectorAll('[data-page]').forEach(panel=>panel.hidden=panel.dataset.page!==next);
    document.querySelectorAll('.mvp-bottom [data-go]').forEach(button=>{
      if(button.dataset.go===next||(['modes','navigation','follow','completed'].includes(next)&&button.dataset.go==='list')||(next==='marketDetail'&&button.dataset.go==='nearby'))button.setAttribute('aria-current','page');
      else button.removeAttribute('aria-current');
    });window.scrollTo({top:0,behavior:'auto'});render();
  }
  function duration(seconds){return `${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`;}
  function targetName(cart){
    if(cart.state==='COMPLETED')return '이번 작업이 종료되었습니다';
    if(cart.mode==='follow')return cart.active&&cart.speed_mps===0?'사용자 정지, 거리 유지':'시뮬레이션 사용자 따라가기';
    const target=cart.target||cart.route?.next_stop;
    if(target?.kind==='exit')return '계산대로 이동';
    return target?.items?.map(item=>{const own=cart.items.find(row=>row.id===item.id);return `${item.name} × ${own?.quantity||1}`;}).join('、')||'쇼핑 목록을 기다리는 중';
  }
  function button(id,{show=true,enabled=true,label}={}){if(!$(id))return;$(id).hidden=!show;$(id).disabled=!enabled;if(label)text(id,label);}
  function renderActions(){
    const cart=state.cart,paired=!!cart?.paired,online=connected&&paired;
    const healthy=online&&cart.phone_online&&!cart.safety_inputs.emergency_stop&&!cart.safety_inputs.obstacle&&cart.safety_inputs.battery_percent>=15&&cart.safety_inputs.localization_ok&&cart.safety_inputs.sensor_ok&&cart.safety_inputs.communication_ok&&cart.safety_inputs.user_present;
    const running=!!cart?.running_task,active=!!cart?.active,arrived=cart?.state==='ARRIVED',resume=running&&!active&&!arrived;
    ['startTask','screenStart'].forEach(id=>button(id,{show:!running,enabled:healthy&&(cart?.mode==='follow'||(cart?.progress.remaining>0||cart?.route?.next_stop?.kind==='exit')),label:cart?.mode==='follow'?'따라가기 시작':'쇼핑 시작'}));
    ['pauseTask','screenPause'].forEach(id=>button(id,{show:active,enabled:online}));
    ['resumeTask','screenResume'].forEach(id=>button(id,{show:resume,enabled:healthy}));
    ['takenTask','screenTaken','laterTask','screenLater'].forEach(id=>button(id,{show:arrived,enabled:online}));
    ['finishTask','screenFinish','finishFollow'].forEach(id=>button(id,{enabled:online&&running}));
    button('startFollow',{show:!running,enabled:healthy});button('pauseFollow',{show:active,enabled:online});button('resumeFollow',{show:resume,enabled:healthy});
  }
  function renderPersonal(){
    if(device!=='app')return;
    const items=state.items,done=items.filter(item=>item.purchased).length;
    text('personalIdentity',state.profile?.name||'로컬 체험');text('profileName',state.profile?.name||'체험 사용자');text('homeTotal',items.length);text('homeDone',done);
    text('listSummary',`${items.length} 종 / ${items.reduce((sum,item)=>sum+item.quantity,0)} 개`);
    const list=$('shoppingList'),focused=document.activeElement,focusId=focused?.dataset.item,focusAction=focused?.dataset.kind;
    list.replaceChildren();
    const visible=items.filter(item=>filter==='all'||(filter==='done'?item.purchased:!item.purchased));
    hidden('personalEmpty',visible.length>0);text('personalEmpty',items.length?'이 조건에 해당하는 상품이 없습니다.':'목록이 비어 있습니다, 구매할 상품을 먼저 추가하세요.');
    visible.forEach(item=>{
      const row=document.createElement('li'),copy=document.createElement('div'),label=document.createElement('label');copy.className='personal-item-name';
      const check=document.createElement('input');check.type='checkbox';check.checked=item.purchased;check.dataset.item=item.id;check.dataset.kind='check';
      check.addEventListener('change',()=>guarded(async()=>{check.checked=item.purchased;await api('/api/items/'+encodeURIComponent(item.id),{purchased:!item.purchased},'PATCH');await refresh();}));
      const name=document.createElement('span');name.textContent=item.name;if(item.purchased)name.className='done';label.append(check,name);
      const location=document.createElement('small');location.textContent=item.location?`${item.category} · ${item.location.shelf_code}`:'위치 미등록 · 목록에 보관할 수 있습니다';
      copy.append(label,location);
      const qty=document.createElement('div');qty.className='quantity-controls';
      for(const delta of [-1,1]){
        const control=document.createElement('button');control.type='button';control.textContent=delta<0?'−':'＋';control.disabled=delta<0?item.quantity<=1:item.quantity>=99;
        control.dataset.item=item.id;control.dataset.kind=delta<0?'minus':'plus';control.setAttribute('aria-label',`${delta<0?'줄이기':'늘리기'} ${item.name} 수량`);
        control.addEventListener('click',()=>{qty.querySelectorAll('button').forEach(button=>button.disabled=true);guarded(async()=>{try{await api('/api/items/'+encodeURIComponent(item.id),{quantity:item.quantity+delta},'PATCH');await refresh();}finally{renderPersonal();}});});
        if(delta>0){const amount=document.createElement('output');amount.textContent=item.quantity;qty.append(amount);}qty.append(control);
      }
      const remove=document.createElement('button');remove.type='button';remove.className='remove-personal';remove.textContent='삭제';remove.setAttribute('aria-label','삭제 '+item.name);
      remove.addEventListener('click',()=>guarded(async()=>{if(confirm(`삭제“${item.name}”?`)){await api('/api/items/'+encodeURIComponent(item.id),{},'DELETE');await refresh();}}));
      row.append(copy,qty,remove);list.append(row);
    });
    if(focusId){const candidate=[...list.querySelectorAll('[data-item]')].find(element=>element.dataset.item===focusId&&element.dataset.kind===focusAction);candidate?.focus();}
  }
  function renderMap(){
    if(!$('supermarketMap'))return;const cart=state.cart,route=cart?.route||state.preview_route;
    const points=cart?.mode==='follow'?cart.movement_path:(route?.points||[]);
    $('routePath').setAttribute('points',(points||[]).map(point=>point.join(',')).join(' '));
    $('motionTrail').setAttribute('points',(cart?.trail||[]).map(point=>point.join(',')).join(' '));
    $('virtualPosition').toggleAttribute('hidden',!cart||!cart.position_valid);
    if(cart){$('virtualPosition').setAttribute('cx',cart.position[0]);$('virtualPosition').setAttribute('cy',cart.position[1]);}
    $('simUser').toggleAttribute('hidden',!cart||!cart.safety_inputs.user_present);
    if(cart){$('simUser').setAttribute('cx',cart.user_position[0]);$('simUser').setAttribute('cy',cart.user_position[1]);}
    $('simObstacle').toggleAttribute('hidden',!cart?.obstacle_position);
    if(cart?.obstacle_position){$('simObstacle').setAttribute('cx',cart.obstacle_position[0]);$('simObstacle').setAttribute('cy',cart.obstacle_position[1]);}
    const code=cart?.mode==='follow'?null:(cart?.target||route?.next_stop)?.shelf_code;
    document.querySelectorAll('[data-shelf]').forEach(shelf=>shelf.classList.toggle('shelf-active',shelf.dataset.shelf===code));
    $('routeWaypoints').replaceChildren();
  }
  function renderHomePreview(){
    const list=$('homeItemPreview');if(!list)return;
    const items=state.items,visible=[...items.filter(i=>!i.purchased),...items.filter(i=>i.purchased)].slice(0,5);
    const signature=JSON.stringify(visible.map(i=>[i.id,i.name,i.quantity,i.purchased]));
    hidden('homeListEmpty',items.length>0);hidden('homeListMore',items.length<=5);
    if(list.dataset.signature===signature)return;list.dataset.signature=signature;list.replaceChildren();
    visible.forEach(item=>{const row=document.createElement('li'),label=document.createElement('label'),check=document.createElement('input'),name=document.createElement('span'),quantity=document.createElement('span');
      check.type='checkbox';check.checked=item.purchased;check.setAttribute('aria-label','담기 완료 '+item.name);check.addEventListener('change',()=>guarded(async()=>{check.checked=item.purchased;check.disabled=true;try{await api('/api/items/'+encodeURIComponent(item.id),{purchased:!item.purchased},'PATCH');await refresh();}finally{check.disabled=false}}));name.textContent=item.name;if(item.purchased)name.className='done';label.append(check,name);quantity.textContent='× '+item.quantity;quantity.className='home-item-quantity';row.append(label,quantity);list.append(row);});
  }
  function renderApp(){
    const cart=state.cart,items=state.items;renderHomePreview();
    text('homeConnection',cart?.paired?'연결됨 · SC-001':'연결된 카트가 없습니다');
    text('homeConnectionHint',cart?.paired?`${cart.mode==='guide'?'안내 쇼핑':'자유 쇼핑'} · ${cart.state_label}`:'카트 화면의 QR 코드를 스캔하세요');
    const link=document.querySelector('.scan-link');link.querySelector('span').textContent=cart?.paired?'해제':'QR 스캔';link.setAttribute('aria-label',cart?.paired?'현재 카트 연결 해제':'카트 QR 코드 스캔');
    text('homeBattery',cart?`${Math.round(cart.battery_percent)}%`:'—');
    text('modeLabel',cart?.mode==='follow'?'자유 쇼핑':'안내 쇼핑');text('taskBattery',cart?`SIM 배터리 ${Math.round(cart.battery_percent)}%`:'연결 안 됨');
    text('taskState',cart?`${cart.state} / ${cart.state_label}`:'SIMULATION PREVIEW / 연결 안 됨');
    text('taskTitle',cart?targetName(cart):'쇼핑 경로 미리보기');
    text('taskMessage',!connected?'서버 연결이 끊겼습니다, 조작할 수 없습니다.':cart?cart.message:'목록을 미리 볼 수 있습니다; QR 코드로 연결한 후 이동할 수 있습니다.');
    const safety=cart&&faults.has(cart.state);hidden('safetyBanner',!safety);text('safetyBanner',cart?.message||'');$('safetyBanner').classList.toggle('emergency',cart?.state==='EMERGENCY_STOP');
    text('targetDistance',cart&&cart.position_valid&&cart.target_distance_m!==null?`목표까지 ${cart.target_distance_m.toFixed(2)} m · SIM`:'거리: 정보 없음');
    text('taskProgress',cart?`담기 완료 ${cart.progress.done}/${cart.progress.total}`:`담기 전 ${items.filter(item=>!item.purchased).length} 종`);
    const route=cart?.route||state.preview_route;$('routeStops').replaceChildren();$('routeWarnings').replaceChildren();
    (route?.stops||[]).forEach(stop=>{const li=document.createElement('li');li.textContent=stop.kind==='exit'?'계산대':`${stop.shelf_code} · ${stop.items.map(item=>item.name).join('、')}`;$('routeStops').append(li);});
    (route?.warnings||[]).forEach(warning=>{const li=document.createElement('li');li.textContent=warning.name+': '+warning.reason;$('routeWarnings').append(li);});hidden('routeWarnings',!route?.warnings?.length);
    text('followState',cart?.mode==='follow'?(cart.active&&cart.speed_mps===0?'사용자 정지, 거리 유지':cart.state_label):'따라가기 준비');
    text('followMessage',cart?.mode==='follow'?cart.message:'연결 후 자유 쇼핑을 선택하세요, 콘솔에서 시뮬레이션 사용자를 이동하세요.');
    text('followDistance',cart&&cart.user_distance_m!==null?cart.user_distance_m.toFixed(2):'—');text('followSpeed',cart?cart.speed_mps.toFixed(2):'—');text('followBattery',cart?Math.round(cart.battery_percent):'—');
    text('completedCount',cart?.progress.done||0);text('uncompletedCount',cart?.progress.remaining||0);text('completedDuration',duration(cart?.duration_seconds||0));
    text('completionMessage',cart?.progress.remaining?'이번 작업이 종료되었습니다; 담지 않은 상품은 개인 목록에 유지됩니다.':'목록을 완료했습니다, 이용해 주셔서 감사합니다 SmartCart.');
    $('disconnectCart').disabled=!cart?.paired;hidden('modePairPrompt',!!cart?.paired);
    document.querySelectorAll('[data-select-mode]').forEach(button=>button.classList.toggle('selected',button.dataset.selectMode===(cart?.mode||'guide')));
    renderMap();renderActions();
    if(cart?.state==='COMPLETED'&&completedRevision!==cart.duration_seconds+':'+cart.progress.done){
      if(completedRevision===null){completedRevision=cart.duration_seconds+':'+cart.progress.done;go('completed');}
    }else if(cart?.state!=='COMPLETED')completedRevision=null;
  }
  function renderScreen(){
    const cart=state.cart;if(!cart)return;
    hidden('screenWaiting',cart.paired);hidden('screenWork',!cart.paired);text('standbyBattery',`시뮬레이션 배터리 ${Math.round(cart.battery_percent)}%`);
    if(cart.paired&&$('pairingDialog')?.open&&(!$('pendingPair')||$('pendingPair').hidden))$('pairingDialog').close();
    text('screenMode',cart.mode==='guide'?'안내 쇼핑 · 목적형':'자유 쇼핑 · 자유형');
    text('screenState',connected?cart.state_label:'연결 끊김, 서버 상태를 기다리는 중');text('screenTarget',targetName(cart));text('screenMessage',cart.message);
    text('screenDistance',cart.mode==='follow'?(cart.user_distance_m!==null?cart.user_distance_m.toFixed(2):'—'):(cart.position_valid&&cart.target_distance_m!==null?cart.target_distance_m.toFixed(2):'—'));
    text('screenDistanceLabel',cart.mode==='follow'?'사용자 거리 · m / SIM':'목표까지 · m / SIM');text('screenProgress',`${cart.progress.done} / ${cart.progress.total}`);text('screenBattery',Math.round(cart.battery_percent));
    hidden('screenSafety',!faults.has(cart.state));text('screenSafety',cart.message);$('screenSafety').classList.toggle('emergency',cart.state==='EMERGENCY_STOP');
    const list=$('screenList');list.replaceChildren();
    cart.items.forEach(item=>{const row=document.createElement('li'),name=document.createElement('span'),done=document.createElement('small');name.textContent=`${item.name} × ${item.quantity}`;done.textContent=item.purchased?'담기 완료':item.location?.shelf_code||'위치 미등록';row.append(name,done);list.append(row);});
    renderMap();renderActions();
  }
  function renderSimulator(){
    const cart=state.cart;if(!cart)return;
    text('simStatus',cart.state+' / '+cart.state_label);text('simPairStatus',cart.paired?'이미 연결된 기기가 있습니다.':'실제 QR 스캔 또는 로컬 체험 연결을 기다리는 중.');
    text('simTelemetry',JSON.stringify({source:cart.source,mode:cart.mode,state:cart.state,position:cart.position,user_position:cart.user_position,speed_mps:cart.speed_mps,battery_percent:cart.battery_percent,phone_online:cart.phone_online,velocity:cart.velocity,message:cart.message},null,2));
    if(!$('simUserNode').options.length)cart.user_nodes.forEach(node=>{const option=document.createElement('option');option.value=node.id;option.textContent=`${node.id}  (${node.x}, ${node.y})`;$('simUserNode').append(option);});
    document.querySelectorAll('[data-sim-flag]').forEach(input=>{if(document.activeElement!==input)input.checked=input.dataset.inverted==='true'?!cart.safety_inputs[input.dataset.simFlag]:cart.safety_inputs[input.dataset.simFlag];});
    $('simulatePair').disabled=cart.paired;
  }
  function render(){if(device==='app')renderApp();else if(device==='screen')renderScreen();else if(device==='simulator')renderSimulator();}
  async function refresh(){
    const result=await api('/api/mvp/state'+(device==='app'?'':'?role=screen'));
    if(result.profile){state.profile=result.profile;state.items=result.items;state.preview_route=result.preview_route;}
    if('cart'in result)state.cart=result.cart;
    renderPersonal();render();return result;
  }
  async function action(name,extra={}){
    const result=await api('/api/task/action',{action:name,role:device==='app'?'app':'screen',...extra});
    state.cart=result.cart;await refresh();
  }
  function connectSocket(){
    socket=io({autoConnect:false,auth:{role:device==='app'?'app':'screen'}});
    socket.on('connect',()=>{connected=true;text('networkStatus',state.cart?'카트와 목록이 동기화되었습니다':'개인 목록이 동기화되었습니다');text('screenNetwork','로컬 서비스 연결됨');render();});
    socket.on('app_updated',data=>{state.profile=data.profile;state.items=data.items;state.preview_route=data.preview_route;if(!data.bound_to_account)state.cart=null;renderPersonal();render();});
    socket.on('system_updated',data=>{state.cart=data;render();});
    socket.on('pairing_status',data=>document.dispatchEvent(new CustomEvent('smartcart:pairing',{detail:data})));
    socket.on('disconnect',reason=>{connected=false;text('networkStatus','서버 연결이 끊겼습니다');text('screenNetwork','서버 연결이 끊겼습니다');render();if(device==='app'&&reason==='io server disconnect')setTimeout(()=>socket.connect(),150);});
    socket.on('connect_error',()=>{connected=false;text('networkStatus','다시 연결하는 중…');render();});
    socket.on('pairing_revoked',()=>{state.cart=null;connected=false;notice('카트 연결이 해제되었습니다.개인 App 및 목록은 계속 사용할 수 있습니다.');guarded(async()=>{await refresh();socket.connect();go('home');});});
    socket.on('action_error',data=>notice(data.message));socket.connect();
    setInterval(()=>{if(socket.connected&&device==='app'&&state.cart?.paired)socket.emit('app_heartbeat');},2000);
  }
  if(device==='login'){
    $('demoLogin').addEventListener('submit',event=>{event.preventDefault();guarded(async()=>{await api('/api/account/demo',{name:$('demoName').value});location.replace('/');});});
    $('createDemoAccount').addEventListener('click',()=>guarded(async()=>{await api('/api/account/demo',{name:$('demoName').value,new:true});location.replace('/');}));return;
  }
  document.querySelectorAll('[data-go]').forEach(button=>button.addEventListener('click',()=>go(button.dataset.go)));
  document.querySelectorAll('[data-action]').forEach(button=>button.addEventListener('click',()=>guarded(async()=>{
    if(button.dataset.action==='finish'&&!confirm('이번 작업을 종료할까요?담지 않은 상품은 유지됩니다.'))return;
    await action(button.dataset.action);
  })));
  document.querySelectorAll('[data-zoom]').forEach(button=>button.addEventListener('click',()=>{
    zoom=Math.max(1,Math.min(2.5,zoom+Number(button.dataset.zoom)*.5));$('mapCanvas').style.width=(zoom*100)+'%';text('mapZoom',Math.round(zoom*100)+'%');
  }));
  if(device==='app'){
    $('homeQuickAdd')?.addEventListener('submit',event=>{event.preventDefault();const field=$('homeItemName'),button=event.currentTarget.querySelector('button'),name=field.value.trim();if(!name)return;button.disabled=true;guarded(async()=>{try{await api('/api/items',{name,quantity:1});field.value='';await refresh();}finally{button.disabled=false}});});
    const markets=[{id:'campus',name:'캠퍼스 생활마트',address:'캠퍼스 시연 구역 A · 실제 주소 아님',hours:'08:00–22:00',products:[['사과','과일 코너 A01','6.80 / 500g'],['우유','유제품 코너 B02','5.50 / 팩'],['소고기','정육 코너 C01','39.90 / 500g']]},{id:'neighborhood',name:'동네 생활마트',address:'동네 시연 구역 B · 실제 주소 아님',hours:'09:00–21:00',products:[['사과','과일 코너','7.20 / 500g'],['우유','아침식사 코너 · 신상품 예시','6.00 / 팩'],['빵','베이커리 코너 · 신상품 예시','9.90 / 봉']]}];
    function openMarket(id){const market=markets.find(row=>row.id===id);if(!market)return;text('marketName',market.name);text('marketAddress',market.address);text('marketHours','시연 영업시간 '+market.hours+' · 거리 확인 전');$('marketProducts').replaceChildren();market.products.forEach(product=>{const row=document.createElement('article'),name=document.createElement('h3'),detail=document.createElement('p'),price=document.createElement('strong');name.textContent=product[0];detail.textContent=product[1];price.textContent='¥ '+product[2];row.append(name,detail,price);$('marketProducts').append(row);});go('marketDetail');}
    markets.forEach(market=>{const card=document.createElement('article'),name=document.createElement('h3'),address=document.createElement('p'),hours=document.createElement('p'),button=document.createElement('button');name.textContent=market.name+' · 시연';address.textContent=market.address;hours.textContent='거리 확인 전 · 시연 영업시간 '+market.hours;button.className='secondary wide';button.textContent='매장 보기 · 상품 가격 확인 →';button.addEventListener('click',()=>openMarket(market.id));card.append(name,address,hours,button);$('marketList').append(card);});
    document.querySelectorAll('[data-open-market]').forEach(button=>button.addEventListener('click',()=>openMarket(button.dataset.openMarket)));
    async function accountAction(action){await api('/api/account/'+action,{username:$('accountName').value,password:$('accountPassword').value});location.replace('/#personal');}
    $('localAccountForm').addEventListener('submit',event=>{event.preventDefault();guarded(()=>accountAction('login'));});
    $('registerAccount').addEventListener('click',()=>{if($('localAccountForm').reportValidity())guarded(()=>accountAction('register'));});
    try{$('compactView').checked=localStorage.getItem('smartcart.compact')==='true';}catch{}
    const compact=()=>document.body.classList.toggle('compact-list',$('compactView').checked);compact();$('compactView').addEventListener('change',()=>{compact();try{localStorage.setItem('smartcart.compact',String($('compactView').checked));}catch{}});
    if(location.hash==='#personal')go('personal');
    document.querySelector('.scan-link').addEventListener('click',event=>{if(state.cart?.paired){event.preventDefault();guarded(async()=>{if(confirm('현재 카트 연결 해제?개인 목록은 유지됩니다.')){await api('/api/pairing/disconnect',{});state.cart=null;await refresh();socket.connect();go('home');}});}});
    $('addPersonalItem').addEventListener('submit',event=>{event.preventDefault();guarded(async()=>{await api('/api/items',{name:$('itemName').value,quantity:1});$('itemName').value='';await refresh();});});
    document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{filter=button.dataset.filter;document.querySelectorAll('[data-filter]').forEach(other=>other.setAttribute('aria-pressed',String(other===button)));renderPersonal();}));
    async function searchCatalog(){
      const version=++searchVersion;const result=await api('/api/catalog?q='+encodeURIComponent($('catalogQuery').value.trim()));if(version!==searchVersion)return;
      $('catalogResults').replaceChildren();result.products.forEach(product=>{const button=document.createElement('button');button.type='button';const name=document.createElement('span'),location=document.createElement('small');name.textContent='＋ '+product.name;location.textContent=product.category+' · '+product.shelf_code;button.append(name,location);button.addEventListener('click',()=>guarded(async()=>{await api('/api/items',{product_id:product.id,quantity:1});await refresh();}));$('catalogResults').append(button);});
    }
    $('catalogQuery').addEventListener('input',()=>{clearTimeout(catalogTimer);catalogTimer=setTimeout(()=>guarded(searchCatalog),200);});guarded(searchCatalog);
    document.querySelectorAll('[data-select-mode]').forEach(button=>button.addEventListener('click',()=>guarded(async()=>{
      if(!state.cart){notice('모드를 선택했습니다.QR 코드로 먼저 연결한 후, 쇼핑을 시작하세요.');go(button.dataset.selectMode==='follow'?'follow':'navigation');return;}
      await action('mode',{mode:button.dataset.selectMode});go(button.dataset.selectMode==='follow'?'follow':'navigation');
    })));
    $('startFollow').addEventListener('click',()=>guarded(async()=>{if(state.cart?.mode!=='follow')await action('mode',{mode:'follow'});await action('start');}));
    $('disconnectCart').addEventListener('click',()=>guarded(async()=>{if(confirm('카트 연결을 해제할까요?개인 목록은 유지됩니다.')){await api('/api/pairing/disconnect',{});state.cart=null;await refresh();socket.connect();go('home');}}));
    $('logoutDemo').addEventListener('click',()=>guarded(async()=>{if(confirm('현재 로컬 체험 계정에서 로그아웃할까요?')){await api('/api/account/logout',{});socket.disconnect();location.replace('/');}}));
  }
  if(device==='screen'){
    $('viewScreenList').addEventListener('click',()=>$('screenListDialog').showModal());$('closeScreenList').addEventListener('click',()=>$('screenListDialog').close());
  }
  if(device==='simulator'){
    document.querySelectorAll('[data-sim-flag]').forEach(input=>input.addEventListener('change',()=>guarded(async()=>{
      const value=input.dataset.inverted==='true'?!input.checked:input.checked;state.cart=(await api('/api/simulation',{[input.dataset.simFlag]:value})).cart;render();
    })));
    $('applyBattery').addEventListener('click',()=>guarded(async()=>{state.cart=(await api('/api/simulation',{battery_percent:Number($('simBattery').value)})).cart;render();}));
    $('moveUser').addEventListener('click',()=>guarded(async()=>{state.cart=(await api('/api/simulation',{user_node:$('simUserNode').value})).cart;render();}));
    $('userCatchUp').addEventListener('click',()=>guarded(async()=>{state.cart=(await api('/api/simulation',{user_present:true,user_auto_follow:true})).cart;render();}));
    $('resetSimulation').addEventListener('click',()=>guarded(async()=>{if(confirm('시뮬레이션 위치와 센서를 초기화할까요?개인 목록은 유지됩니다.')){state.cart=(await api('/api/simulation',{reset:true})).cart;render();}}));
    $('simulatePair').addEventListener('click',()=>guarded(async()=>{
      await api('/api/account/demo',{name:'이 컴퓨터의 체험 사용자'});
      const qr=await api('/api/pairing/qr',{public_origin:location.origin});const token=new URLSearchParams(new URL(qr.pair_url).hash.slice(1)).get('token');
      await api('/api/pairing/claim',{token,device_name:'로컬 시뮬레이션 휴대폰'});const pending=(await api('/api/pairing/status?role=screen')).pending;
      await api('/api/pairing/approve',{pending_id:pending.id});
      if(simPhone)simPhone.disconnect();simPhone=io({auth:{role:'app'}});
      if(!simHeartbeatTimer)simHeartbeatTimer=setInterval(()=>{if(simPhone?.connected)simPhone.emit('app_heartbeat');},2000);
      notice('시뮬레이션 QR 연결 완료.이 콘솔은 명시된 시뮬레이션 휴대폰 연결을 유지합니다.이제 열 수 있습니다 App.');await refresh();
    }));
  }
  guarded(refresh);if(typeof io==='function')connectSocket();else notice('로컬 통신 구성요소를 불러오지 못했습니다, 정적 파일을 확인하세요.');
  window.addEventListener('pagehide',()=>{simPhone?.disconnect();socket?.disconnect();if(simHeartbeatTimer)clearInterval(simHeartbeatTimer);});
})();
