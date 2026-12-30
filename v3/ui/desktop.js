window.mount=({state,render,showToast,fmtClock})=>{
 const $=id=>document.getElementById(id), all=q=>document.querySelectorAll(q);
 const click=(id,fn)=>$(id).onclick=fn;
 const admin=!!$('admin-clock');
 let live={},prev='',drafts={},devices='',lang;
 const t=(tr,en)=>lang==='en'?en:tr;
 const text=(id,value)=>{const el=$(id);if(el.textContent!==String(value))el.textContent=value};
 let lastLeft=null;
 const insert=(el,html)=>el.insertAdjacentHTML('beforeend',html);
 click('btn-updates',()=>send('updates'));
 click('btn-lang',()=>send('language'));
 click('toggle-startup',()=>send('startup'));
 if(admin){
  insert($('shell'),`<form id="login" autocomplete="off" hidden><div class="login-title"><h2></h2><span id="login-version"></span></div><small></small>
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
   document.documentElement.classList.remove('steady');state.activeCat=b.dataset.adminCat;send('category',{category:state.activeCat});$('input-minutes').value='';draw();
  });
  const command=(action,minutes)=>send(action,{minutes,category:state.activeCat,day:live.day});
  all('[data-quick-min]').forEach(b=>b.onclick=()=>command('add',Number(b.dataset.quickMin)));
  for(const [id,action] of [['btn-add-today','add'],['btn-deduct-today','subtract']]){
   click(id,()=>{const n=$('input-minutes');n.required=true;if(n.reportValidity()){command(action,Number(n.value));n.value=''}});
  }
  const reset=document.createElement('button');
  reset.type='button';reset.id='btn-reset-time';reset.className=$('btn-change-limit').className;
  $('btn-change-limit').parentElement.before(reset);
  insert(document.body,'<dialog class="sheet" id="reset-time"><h2></h2><p></p><div><button id="refill"></button><button id="exhaust" style="background:#ffabae;color:#461519"></button><button id="cancel-reset" style="background:#26344f;color:white"></button></div></dialog>');
  const box=$('reset-time');
  click('cancel-reset',()=>box.close());
  reset.onclick=()=>{
   const category=state.activeCat,day=live.day;
   const title=category==='gaming'?t('Oyun','Gaming'):t('Normal kullanım','Everyday');
   box.querySelector('h2').textContent=title+' · '+day;
   const limit=live.budgets[category].base;
   box.querySelector('p').textContent=t('Günlük hakkı yenilersen bugünkü ek süre, kesintiler ve bekleyen talep temizlenir. Kalanı sıfırlarsan süre şimdi biter. Kullanım geçmişi, program ve uyku saati korunur.','Refilling clears today’s adjustments and pending request. Setting time to zero ends the allowance now. History, schedule and bedtime are preserved.');
   text('refill',t('Hakkı yenile','Refill')+' · '+limit+t(' dk',' min'));
   text('exhaust',t('Kalanı 0 yap','Set remaining to 0'));
   text('cancel-reset',t('Vazgeç','Cancel'));
   for(const action of ['refill','exhaust'])click(action,()=>{
    box.close();
    if(live.day!==day||!live.online||live.busy)return showToast(t('Bilgileri yenileyip tekrar dene','Refresh and retry'));
    send(action,{category,day});
   });
   box.showModal();
  };
  click('btn-change-limit',()=>{
   if(live.budgets.everyday.plus?.rules.week){showToast(t('Haftalık program aktif. Araçlar → Program bölümünden düzenle.','Weekly schedule active. Edit it in Tools → Schedule.'));return}
   $('input-new-limit').value=live.budgets[state.activeCat].defaultBase??live.budgets[state.activeCat].base;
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
    if(d.version)text('login-version','v'+d.version);
    $('input-minutes').value='';
    state.activeCat='everyday';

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
   const reset=$('btn-reset-time');
   reset.hidden=!d.budgets.everyday.plus?.canReset;
   reset.disabled=!d.online||d.busy||!d.day;
   reset.textContent=t('Süreyi sıfırla','Reset time');
   if(!d.online||!d.budgets.everyday.plus?.canReset)$('reset-time').close();
   $('btn-deduct-today').disabled||=!b.remaining||!d.day;
   const h=$('history'),[days,events]=h.querySelectorAll('pre');
   h.querySelector('h2').textContent=t('Kullanım geçmişi','Usage history');
   h.querySelector('p').textContent=t('Bağlantı ve etkinlik geçmişi','Connection and activity history');
   h.querySelector('button').textContent=t('Tamam','Close');
   days.textContent=t('Tarih           Normal       Oyun         Toplam','Date            Everyday     Gaming       Total')+'\n'+d.days.map(([date,n,g])=>[date,fmtClock(n),fmtClock(g),fmtClock(n+g)].join('     ')).join('\n');
   events.textContent=d.events.join('\n')||t('Kayıt yok','No events');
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
 const tools=window.tools({admin,t,$,get:()=>live,fmtClock});
 const extra=window.extras({admin,t,insert,$,click});
 window.receive=data=>{if(data.version&&!data.settings)text("app-version","v"+data.version);const e={data};if(extra(data))return;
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
  if(e.data.toast){if(e.data.updated)tools(true);if(e.data.close)$('modal-request').close();showToast(e.data.toast);return}
  const next=e.data;
  const left=admin?next.budgets?.[state.activeCat]?.remaining:next.timers?.everydayLeft;
  const game=admin?0:next.timers?.gamingLeft;
  document.documentElement.classList.toggle('steady',!!lastLeft&&Math.abs(lastLeft.left-left)<=2&&Math.abs(lastLeft.game-game)<=2);
  lastLeft={left,game};
  if(admin&&next.login&&!live.login)for(const dialog of all('dialog[open]'))dialog.close();
  live=next;lang=state.lang=live.lang;
  $('btn-updates').querySelector('[data-i18n]').textContent=/^v\d/.test(live.update)?live.update+' ↻':t('Güncellemeler','Updates');
  if(prev&&prev!==live.update)showToast(live.update);
  prev=live.update;
  draw();tools();if(/^v\d/.test(live.update))$('btn-updates').querySelector('[data-i18n]').textContent=live.update+' ↻';if(!window.painted){window.painted=true;send('painted')}
 };
 send('ready');
};
