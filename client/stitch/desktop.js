const send=(action,data={})=>window.chrome.webview.postMessage({action,...data});
window.onerror=(message,file,line)=>send('error',{message:String(message),line});
// Sleep entirely between visible effects. Click particles have a separate short lifetime.
window.manageEffects=(state,paint,ripples,particles,reduced)=>{
 let timer=0, nextSnow=0, dirtySnow=true, dirtyFx=false;
 const schedule=()=>{
  clearTimeout(timer);
  const active=!document.hidden && !document.documentElement.classList.contains('quiet');
  const snow=active && state.snowOn && !reduced;
  const fx=active && (ripples.length || particles.length);
  const now=performance.now();
  if(!active){ripples.length=particles.length=0}
  const refresh=dirtySnow || (snow && now>=nextSnow);
  if(refresh || fx || dirtyFx){
   paint(refresh,fx || dirtyFx);
   if(refresh) nextSnow=now+80;
   dirtySnow=false; dirtyFx=!!fx;
  }
  if(fx || snow)timer=setTimeout(schedule,fx?32:Math.max(1,Math.ceil(nextSnow-performance.now())));
 };
 const reset=()=>{dirtySnow=true;schedule()};
 for(const event of ['snowchange','resize','performancechange'])window.addEventListener(event,reset);
 document.addEventListener('visibilitychange',reset);
 document.addEventListener('pointerdown',schedule);
 schedule();
};
window.mount=({state,render,showToast,fmtClock})=>{
 const $=id=>document.getElementById(id), all=q=>document.querySelectorAll(q);
 const click=(id,fn)=>$(id).onclick=fn;
 const admin=!!$('admin-clock');
 let live={},prev='',drafts={},devices='',lang;
 const t=(tr,en)=>lang==='en'?en:tr;
 const text=(id,value)=>$(id).textContent=value;
 const insert=(el,html)=>el.insertAdjacentHTML('beforeend',html);
 click('btn-updates',()=>send('updates'));
 click('btn-lang',()=>send('language'));
 click('toggle-startup',()=>send('startup'));
 if(admin){
  insert($('shell'),`<form id="login" autocomplete="off" hidden><h2></h2><small></small>
    <select id="device"></select><input id="ip" required><input id="code" required maxlength="32">
    <input type="password" id="password" autocomplete="off" required>
    <button type="submit" id="connect"></button><div><button type="button" id="scan"></button>
    <button type="button" id="forget"></button></div><small id="login-note"></small></form>`);
  insert(document.body,`<dialog class="sheet" id="history"><h2></h2><pre></pre><p></p><pre></pre><button></button></dialog>`);
  $('device').onchange=()=>{
   const pair=live.options[$('device').value]||['',''];
   $('ip').value=pair[0];$('code').value=pair[1];
  };
  $('login').onsubmit=e=>{e.preventDefault();send('connect',{ip:$('ip').value,code:$('code').value,password:$('password').value})};
  click('scan',()=>send('scan'));
  click('forget',()=>send('forget',{code:$('code').value}));
  click('btn-sign-out',()=>send('logout'));
  click('btn-history',()=>$('history').showModal());
  $('history').querySelector('button').onclick=()=>$('history').close();
  all('[data-admin-cat]').forEach(b=>b.onclick=()=>{
   state.activeCat=b.dataset.adminCat;send('category',{category:state.activeCat});$('input-minutes').value='';draw();
  });
  const command=(action,minutes)=>send(action,{minutes,category:state.activeCat,day:live.day});
  all('[data-quick-min]').forEach(b=>b.onclick=()=>command('add',Number(b.dataset.quickMin)));
  for(const [id,action] of [['btn-add-today','add'],['btn-deduct-today','subtract']]){
   click(id,()=>{const n=$('input-minutes');n.required=true;if(n.reportValidity()){command(action,Number(n.value));n.value=''}});
  }
  click('btn-change-limit',()=>{
   $('input-new-limit').value=live.budgets[state.activeCat].base;
   $('modal-limit').showModal();
  });
  for(const id of ['close-limit-modal','cancel-limit-modal'])click(id,()=>$('modal-limit').close());
  $('form-limit').onsubmit=e=>{e.preventDefault();command('limit',Number($('input-new-limit').value));$('modal-limit').close()};
  for(const [id,action] of [['btn-approve-req','approve'],['btn-decline-req','reject'],['btn-msg-client','reply']]){
   click(id,()=>send(action,{ident:live.budgets[state.activeCat].request_id}));
  }
 }else{
  click('btn-exit',()=>send('exit'));
  insert(document.body,'<dialog id="pair" class="sheet"><h2></h2><pre></pre><p></p><pre></pre><button></button></dialog>');
  $('pair').querySelector('button').onclick=()=>$('pair').close();
  click('btn-remote',()=>send('remote'));
  const form=$('form-request'),dlg=$('modal-request'),reason=$('req-reason');
  reason.maxLength=160;
  reason.insertAdjacentHTML('beforebegin','<input id="duration" type="number" required min="1" max="1440">');
  insert(form,'<button type="button" id="withdraw"></button>');
  const select=cat=>{
   drafts[state.reqCategory]=[$('duration').value,reason.value];
   state.reqCategory=cat;
   const [minutes,note]=drafts[cat]||live.requests[cat];
   $('duration').value=minutes||15;reason.value=note;
   $('withdraw').hidden=!live.requests[cat][0];
   all('[data-req-cat]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.reqCat===cat));
   $('duration').oninput();
  };
  $('duration').oninput=()=>all('[data-req-min]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.reqMin===$('duration').value));
  all('[data-req-cat]').forEach(b=>b.onclick=()=>select(b.dataset.reqCat));
  all('[data-req-min]').forEach(b=>b.onclick=()=>{$('duration').value=b.dataset.reqMin;$('duration').oninput()});
  click('btn-request-time',()=>{
   if(!live.remote)return send('requestSetup');
   drafts={};state.reqCategory='';select(live.game?'gaming':'everyday');dlg.showModal();
  });
  for(const id of ['close-request-modal','cancel-request-modal'])click(id,()=>dlg.close());
  const ask=n=>send('ask',{category:state.reqCategory,minutes:n,reason:reason.value});
  form.onsubmit=e=>{e.preventDefault();ask(Number($('duration').value))};
  click('withdraw',()=>ask(0));
 }
 function draw(){
  const d=live;
  all('[data-quick-min],[data-req-min]').forEach(b=>{(b.querySelector('span')||b).textContent='+'+(b.dataset.quickMin||b.dataset.reqMin)+t(' dk',' min')});
  if(admin){
   $('login').hidden=!d.login;
   $('shell').classList.toggle('login',d.login);
   if(d.login){
    $('input-minutes').value='';
    state.activeCat='everyday';
    for(const dialog of all('dialog[open]'))dialog.close();
    text('lang-label',t('EN','TR'));
    document.querySelector('[data-i18n=snow]').textContent=t('Kar','Snow');
    $('btn-updates').querySelector('[data-i18n]').textContent=t('Güncellemeler','Updates');
    $('login').querySelector('h2').textContent=t('Cihaza bağlan','Connect a device');
    $('login').querySelector('small').textContent=t('Aynı ağdaki bilgisayarı seç veya bilgilerini gir.','Choose a PC on your network or enter its details.');
    $('ip').placeholder=t('Yerel IP adresi','Local IP address');
    $('code').placeholder=t('Cihaz kodu','Device code');
    $('password').placeholder=t('Yönetici şifresi','Administrator password');
    text('connect',d.connect);$('password').required=!d.resuming;
    $('ip').required=$('code').required=!d.resuming;
    text('scan',t('Cihazları ara','Find devices'));text('forget',t('Eşleştirmeyi unut','Forget pairing'));
    text('login-note',d.note);
    if(devices!==JSON.stringify(d.options)){
     devices=JSON.stringify(d.options);$('device').replaceChildren(new Option(t('Elle bağlan','Manual'),''));
     for(const key of Object.keys(d.options))$('device').add(new Option(key,key));
     if(!$('ip').value&&!$('code').value&&$('device').length>1){$('device').selectedIndex=1;$('device').onchange()}
    }
    text('lang-label',t('EN','TR'));return;
   }
   $('password').value='';
   const b=d.budgets[state.activeCat];
   for(const cat of ['everyday','gaming']){
    const x=d.budgets[cat];
    state.budgets[cat]={total:x.base*60,left:x.remaining,usedSec:x.used,deductedSec:x.deducted,extraMin:x.bonus};
   }
   state.pendingReqMin=b.requested;state.hasPendingReq=!!b.requested;
   render();
   if(!d.online){$('modal-limit').close();text('admin-clock','--:--:--');text('admin-summary-line1',t('Güncel veri yok','No current data'));text('admin-summary-line2','');text('header-conn-text',t('Çevrimdışı','Offline'));text('admin-pct','—')}
   text('conn-summary-text',d.online?d.connection+'   ·   '+d.day:d.connection);
   const feedback=document.querySelector('[data-i18n=refreshNote]');
   feedback.textContent=d.note;
   if(d.busy)showToast(t('İşleniyor…','Working…'));
   else if(feedback.dataset.busy==='yes'||feedback.dataset.note!==d.note&&feedback.dataset.note&& !d.note.includes('2 san')&&!d.note.includes('2 sec'))showToast(d.note);
   feedback.dataset.busy=d.busy?'yes':'no';feedback.dataset.note=d.note;
   all('[data-quick-min],#btn-add-today,#btn-deduct-today,#btn-change-limit').forEach(x=>x.disabled=!d.online||d.busy);
   $('btn-deduct-today').disabled||=!b.remaining||!d.day;
   const h=$('history'),[days,events]=h.querySelectorAll('pre');
   h.querySelector('h2').textContent=t('Kullanım geçmişi','Usage history');
   h.querySelector('p').textContent=t('Bağlantı geçmişi','Connection history');
   h.querySelector('button').textContent=t('Tamam','Close');
   days.textContent=t('Tarih           Normal       Oyun         Toplam','Date            Everyday     Gaming       Total')+'\n'+d.days.map(([date,n,g])=>[date,fmtClock(n),fmtClock(g),fmtClock(n+g)].join('     ')).join('\n');
   events.textContent=d.events.join('\n')||t('Kesinti yok','No outages');
  }else{
   Object.assign(state,d.timers);render();
   text('everyday-used',d.used);text('gaming-app-name',d.game||t('Oyun açık değil','No game running'));
   if(!d.game)text('gaming-elapsed',t('Oyun sayacı beklemede','Game timer on standby'));
   text('status-line-text',d.status);text('header-status-text',d.badge);
   text('withdraw',t('Talebi geri çek','Withdraw request'));
   $('req-reason').placeholder=t('Neden • isteğe bağlı, 160 karakter','Reason • optional, 160 characters');
   $('btn-request-time').querySelector('[data-i18n]').textContent=d.ask;
   $('btn-remote').querySelector('[data-i18n]').textContent=d.remoteLabel;
  }
  $('toggle-startup').setAttribute('aria-checked',String(d.startup));
  text('lang-label',t('EN','TR'));
 }
 window.chrome.webview.addEventListener('message',e=>{
  if('quiet' in e.data){
   document.documentElement.classList.toggle('quiet',e.data.quiet);
   window.dispatchEvent(new Event('performancechange'));
   return;
  }
  if(e.data.pairing){
   const box=$('pair'), [ip,code]=box.querySelectorAll('pre');
   box.querySelector('h2').textContent=t('Yerel ağ bağlantısı','Local network');
   ip.textContent=e.data.ips.join(', ')||t('Ağ bağlantısını kontrol edin','Check your network');
   box.querySelector('p').textContent=t('Kodu yönetici ekranıyla karşılaştır.','Compare the code on the admin screen.');
   code.textContent=e.data.pairing;box.querySelector('button').textContent=t('Tamam','OK');
   box.showModal();return;
  }
  if(e.data.toast){if(e.data.close)$('modal-request').close();showToast(e.data.toast);return}
  live=e.data;lang=state.lang=live.lang;
  if(prev&&prev!==live.update)showToast(live.update);
  prev=live.update;
  draw();if(!window.painted){window.painted=true;send('painted')}
 });
 send('ready');
};
