(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const role = document.body.dataset.pairingRole || (document.body.classList.contains('cart') ? 'screen' : 'mobile');
  let status = null, pollBusy = false, qrBusy = false, imageUrl = null, qrExpires = 0, serverOffset = 0;
  let pendingId = '', claimBusy = false, awaiting = false, stream = null, scanFrame = 0, scanEpoch = 0, lastScan = 0;
  const screenMessage = text => { if ($('pairScreenMessage')) $('pairScreenMessage').textContent = text; };
  const mobileMessage = text => { if ($('mobilePairMessage')) $('mobilePairMessage').textContent = text; };
  async function api(path, data) {
    const options = {credentials:'same-origin', cache:'no-store'};
    if (data !== undefined) { options.method='POST';options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(data); }
    const response = await fetch(path, options);
    let value; try { value = await response.json(); } catch { throw new Error('서버에서 올바른 응답을 받지 못했습니다, 연결을 확인하세요.'); }
    if (!response.ok) throw new Error(value.error || '작업을 완료하지 못했습니다, 다시 시도하세요.');
    return value;
  }
  function updateCountdown() {
    if (!$('qrExpiry') || !status) return;
    if (status.bound) { $('qrExpiry').textContent='휴대폰이 연결되어 있습니다';return; }
    if (status.pending) { $('qrExpiry').textContent='사용된 QR 코드 · 승인 대기';return; }
    const seconds = Math.max(0, Math.ceil(qrExpires - (Date.now()/1000 + serverOffset)));
    $('qrExpiry').textContent = seconds ? `QR 코드 남은 시간 ${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}` : 'QR 코드가 만료되었습니다, 새로고침하세요';
  }
  async function createQr() {
    if (qrBusy || status?.bound || status?.pending) return;
    qrBusy=true;screenMessage('');
    try {
      const value=await api('/api/pairing/qr',{public_origin:$('pairOrigin').value.trim()});
      if(imageUrl) URL.revokeObjectURL(imageUrl);
      imageUrl=URL.createObjectURL(new Blob([value.qr_svg],{type:'image/svg+xml'}));
      $('pairQr').src=imageUrl;$('pairQr').hidden=false;$('qrPlaceholder').hidden=true;
      $('pairLink').value=value.pair_url;qrExpires=value.expires_at;
      serverOffset=value.server_time-Date.now()/1000;updateCountdown();
    } catch(error){screenMessage(error.message);} finally {qrBusy=false;}
  }
  function renderScreen(value) {
    if(status?.pending&&!value.pending&&!value.bound){if(imageUrl)URL.revokeObjectURL(imageUrl);imageUrl=null;qrExpires=0;}
    status=value;serverOffset=value.server_time-Date.now()/1000;
    $('openPairing').textContent=value.bound ? (value.mobile_online ? '휴대폰 연결됨 · SC-001' : '연결 완료 · 휴대폰 오프라인') : value.pending ? '휴대폰 연결 요청' : 'QR 코드로 휴대폰 연결';
    $('pendingPair').hidden=!value.pending;$('boundPair').hidden=!value.bound;
    $('refreshQr').disabled=!!value.bound || !!value.pending;
    if(value.pending){
      pendingId=value.pending.id;$('pendingDevice').textContent=value.pending.name;
      $('pairQr').hidden=true;$('qrPlaceholder').hidden=false;$('qrPlaceholder').textContent='오른쪽에서 이 휴대폰을 승인하세요';
      if(!$('pairingDialog').open)$('pairingDialog').showModal();
    } else pendingId='';
    if(value.bound){
      $('boundDevice').textContent=value.device_name+' · 연결 완료';
      $('boundOnline').textContent=value.mobile_online?'휴대폰 동기화 중, 쇼핑을 시작할 수 있습니다.':'휴대폰이 오프라인입니다, 연결 정보는 유지됩니다.';
      $('pairQr').hidden=true;$('qrPlaceholder').hidden=false;$('qrPlaceholder').textContent='연결되었습니다';
    }
    if(!$('pairOrigin').value)$('pairOrigin').value=value.public_origin;
    updateCountdown();
    if(!value.bound&&!value.pending&&$('pairingDialog').open&&(!imageUrl||qrExpires<=Date.now()/1000+serverOffset))createQr();
  }
  async function poll() {
    if(pollBusy)return;pollBusy=true;
    try {
      const value=await api('/api/pairing/status'+(role==='screen'?'?role=screen':''));
      if(role==='screen')renderScreen(value);
      else if(role==='mobile'){
        if(!value.paired)location.replace('/');
        else if($('mobilePairBadge'))$('mobilePairBadge').textContent='SC-001 · 연결 완료';
      } else {
        if(value.paired){stopCamera();location.replace('/');return;}
        if(value.pending){stopCamera();if($('scanDialog').open)$('scanDialog').close();awaiting=true;$('mobileWaiting').hidden=false;$('startScan').disabled=true;$('scanPhoto').disabled=true;mobileMessage('QR 코드를 인식했습니다, 카트 화면에서 이 휴대폰을 승인하세요.');}
        else if(awaiting){awaiting=false;$('mobileWaiting').hidden=true;$('startScan').disabled=false;$('scanPhoto').disabled=false;mobileMessage('연결 요청이 만료되었거나 거절되었습니다, 화면의 QR 코드를 다시 스캔하세요.');}
      }
    } catch(error){if(role==='screen')screenMessage(error.message);else if(role==='landing')mobileMessage(error.message);}
    finally{pollBusy=false;}
  }
  async function disconnectPair() {
    if(!confirm('휴대폰과 연결 해제 SC-001 연결?쇼핑 목록과 가상 위치는 유지됩니다.'))return;
    try{
      await api('/api/pairing/disconnect',{});
      if(role==='mobile')location.replace('/');
      else {imageUrl && URL.revokeObjectURL(imageUrl);imageUrl=null;qrExpires=0;await poll();}
    }catch(error){if(role==='screen')screenMessage(error.message);else alert(error.message);}
  }
  if(role==='screen'){
    $('openPairing').addEventListener('click',async()=>{$('pairingDialog').showModal();await poll();if(!status?.bound&&!status?.pending)await createQr();});
    $('closePairing').addEventListener('click',()=>$('pairingDialog').close());
    $('refreshQr').addEventListener('click',()=>createQr());
    $('pairAddressForm').addEventListener('submit',event=>{event.preventDefault();createQr();});
    $('approvePair').addEventListener('click',async()=>{
      $('approvePair').disabled=true;try{await api('/api/pairing/approve',{pending_id:pendingId});await poll();screenMessage('연결 완료.창을 닫으면 쇼핑을 시작할 수 있습니다.');}catch(error){screenMessage(error.message);}finally{$('approvePair').disabled=false;}
    });
    $('rejectPair').addEventListener('click',async()=>{try{await api('/api/pairing/reject',{pending_id:pendingId});imageUrl && URL.revokeObjectURL(imageUrl);imageUrl=null;qrExpires=0;await poll();}catch(error){screenMessage(error.message);}});
    $('screenUnpair').addEventListener('click',disconnectPair);
    poll().then(()=>{if(document.body.dataset.autoPair!=='false'&&status&&!status.bound){$('pairingDialog').showModal();if(!status.pending)createQr();}});
    document.addEventListener('smartcart:pairing',()=>poll());
    setInterval(()=>{if(!document.hidden)poll();},2000);setInterval(updateCountdown,1000);
  } else if(role==='mobile'){
    $('mobileUnpair')?.addEventListener('click',disconnectPair);
    $('mobilePairBadge')?.addEventListener('click',()=>{
      const tab=document.querySelector('[data-tab="control"]');if(tab)tab.click();
    });
    poll();setInterval(()=>{if(!document.hidden)poll();},5000);
  }
  function stopCamera(){
    scanEpoch++;if(scanFrame)cancelAnimationFrame(scanFrame);scanFrame=0;
    if(stream)stream.getTracks().forEach(track=>track.stop());stream=null;
    if($('scanVideo'))$('scanVideo').srcObject=null;
  }
  function parseQr(text){
    let url;try{url=new URL(text);}catch{throw new Error('올바르지 않은 SmartCart 연결 QR 코드.');}
    const token=new URLSearchParams(url.hash.slice(1)).get('token');
    if(url.origin!==location.origin||url.pathname!=='/pair'||!token||!/^[A-Za-z0-9_-]{43}$/.test(token))throw new Error('현재 서비스의 SmartCart 유효한 연결 코드가 아닙니다.이 카트 화면의 QR 코드를 스캔하세요.');
    return token;
  }
  async function claimQr(text){
    if(claimBusy||awaiting)return;
    let token;try{token=parseQr(text);}catch(error){mobileMessage(error.message);return;}
    claimBusy=true;stopCamera();if($('scanDialog')?.open)$('scanDialog').close();
    mobileMessage('연결 요청 중…');
    try{
      await api('/api/pairing/claim',{token,device_name:$('deviceName').value.trim()||'내 휴대폰'});
      awaiting=true;await poll();
    }catch(error){mobileMessage(error.message);}finally{claimBusy=false;}
  }
  function decodeCanvas(canvas){
    if(typeof window.jsQR!=='function')throw new Error('QR 스캔 구성요소를 불러오지 못했습니다, 페이지를 새로고침하고 다시 시도하세요.');
    const image=canvas.getContext('2d',{willReadFrequently:true}).getImageData(0,0,canvas.width,canvas.height);
    return window.jsQR(image.data,image.width,image.height,{inversionAttempts:'attemptBoth'});
  }
  function drawImage(source,width,height){
    const canvas=$('decodeCanvas'),scale=Math.min(1,1400/Math.max(width,height));
    canvas.width=Math.max(1,Math.round(width*scale));canvas.height=Math.max(1,Math.round(height*scale));
    canvas.getContext('2d',{willReadFrequently:true}).drawImage(source,0,0,canvas.width,canvas.height);
    return canvas;
  }
  async function startCamera(){
    if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia){
      mobileMessage('화면의 QR 코드를 촬영하거나, QR 코드 이미지를 선택하세요.');$('qrPhoto').click();return;
    }
    stopCamera();const epoch=scanEpoch;
    $('scanDialog').showModal();mobileMessage('카메라 사용을 허용하세요, 화면의 QR 코드를 비춰 주세요.');
    try{
      const camera=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});
      if(epoch!==scanEpoch||!$('scanDialog').open){camera.getTracks().forEach(track=>track.stop());return;}
      stream=camera;$('scanVideo').srcObject=stream;await $('scanVideo').play();
      function frame(now){
        if(epoch!==scanEpoch)return;
        const video=$('scanVideo');
        if(video.readyState>=2&&now-lastScan>180){
          lastScan=now;
          try{const found=decodeCanvas(drawImage(video,video.videoWidth,video.videoHeight));if(found){
            let valid=true;try{parseQr(found.data);}catch(error){valid=false;mobileMessage(error.message);}
            if(valid){claimQr(found.data);return;}
          }}
          catch(error){mobileMessage(error.message);stopCamera();if($('scanDialog').open)$('scanDialog').close();return;}
        }
        scanFrame=requestAnimationFrame(frame);
      }
      scanFrame=requestAnimationFrame(frame);
    }catch(error){stopCamera();if($('scanDialog').open)$('scanDialog').close();mobileMessage('카메라가 꺼져 있습니다.카메라 권한을 허용하거나, 선택하세요“촬영 / QR 코드 이미지 선택”.');}
  }
  if(role==='landing'){
    $('startScan').addEventListener('click',startCamera);$('scanPhoto').addEventListener('click',()=>$('qrPhoto').click());
    $('closeScan').addEventListener('click',()=>$('scanDialog').close());$('scanDialog').addEventListener('close',stopCamera);
    $('pairLinkForm').addEventListener('submit',event=>{event.preventDefault();claimQr($('mobilePairLink').value.trim());});
    $('qrPhoto').addEventListener('change',async()=>{
      const file=$('qrPhoto').files[0];if(!file)return;stopCamera();const url=URL.createObjectURL(file);
      try{
        const image=new Image();image.src=url;await image.decode();
        const found=decodeCanvas(drawImage(image,image.naturalWidth,image.naturalHeight));
        if(!found)throw new Error('QR 코드를 찾지 못했습니다, QR 코드 전체가 보이도록 다시 촬영하세요.');
        await claimQr(found.data);
      }catch(error){mobileMessage(error.message);}finally{URL.revokeObjectURL(url);$('qrPhoto').value='';}
    });
    const url=new URL(location.href),token=new URLSearchParams(url.hash.slice(1)).get('token');
    if(token){history.replaceState(null,'',url.pathname);claimQr(`${location.origin}/pair#token=${encodeURIComponent(token)}`);}
    else poll();
    setInterval(()=>{if(!document.hidden)poll();},1500);
  }
  window.addEventListener('pagehide',()=>{stopCamera();if(imageUrl)URL.revokeObjectURL(imageUrl);});
  document.addEventListener('visibilitychange',()=>{if(document.hidden)stopCamera();else poll();});
})();
