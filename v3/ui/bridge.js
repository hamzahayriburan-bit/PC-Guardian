const dispatch=(action,data={})=>window.__TAURI__.core.invoke('dispatch',{data:{action,...data}});
const send=(action,data={})=>dispatch(action,data).catch(err=>console.error(err));
window.onerror=(message,file,line)=>send('error',{message:String(message),line});
window.manageEffects=(state,paint,ripples,particles,reduced)=>{
 const snow=document.createElement('div');
 snow.className='snowfield';document.body.prepend(snow);
 const sprites=[];
 // Small composited sprites avoid repainting a full-window canvas.
 for(let i=0;i<40;i++){
  const dot=document.createElement('i');
  const depth=i%3;
  dot.style.cssText='left:'+Math.random()*100+'%;width:'+(3+depth)+'px;height:'+(3+depth)+'px;opacity:'+(0.28+0.13*depth)+';background:'+['#a1ffe2','#e8deff','#f2f6ff'][depth]+';animation-duration:'+(13+Math.random()*12)+'s;animation-delay:-'+Math.random()*26+'s';
  snow.append(dot);
  sprites.push([dot, Math.random(), 13000+Math.random()*11000]);

 }
 // Preserve motion speed at any refresh rate without rendering 360 frames/s.
 let snowTimer=0,lastReport=0,intervals=[];

 let nextFrame=0,step=1000/60,visible=40;
 function onFrame(timestamp){
  if(timestamp>=nextFrame-0.5){
   nextFrame=(timestamp-nextFrame>=step?timestamp:nextFrame)+step;
   snowfall();
  }else snowTimer=requestAnimationFrame(onFrame);
 }
 function snowfall(){
  const now=performance.now();
  const height=innerHeight+12;
  for(let i=0;i<visible;i++){const [dot,start,period]=sprites[i];
   const f=(start+now/period)%1;
   dot.style.transform='translate3d('+Math.round(16*Math.sin(6.283*f))+'px,'+(f*height).toFixed(2)+'px,0)';
  }
  if(window.measureSnow && lastReport)intervals.push(now-lastReport);
  lastReport=now;
  snowTimer=requestAnimationFrame(onFrame);
 }
 let frame=0,prevFrame=0;
 function burst(now){
  if(now-prevFrame<15){frame=requestAnimationFrame(burst);return}
  prevFrame=now;
  frame=0;paint(false,true);
  if(ripples.length||particles.length)frame=requestAnimationFrame(burst);
  else paint(false,true);
 }
 function sync(){
  const quiet=document.hidden||document.documentElement.classList.contains('quiet');
  step=1000/(localStorage.motion==='eco'?30:60);
  visible=Math.min(40,Number(localStorage.flakeCount)||40);
  sprites.forEach(([dot],i)=>dot.hidden=i>=visible);
  snow.hidden=localStorage.motion==='off'||quiet||!state.snowOn||reduced;
  cancelAnimationFrame(snowTimer);
  nextFrame=0;
  if(!snow.hidden){snowTimer=requestAnimationFrame(onFrame)}
  if(quiet&&frame){cancelAnimationFrame(frame);frame=0;ripples.length=particles.length=0;paint(false,true)}
 }
 for(const event of ['snowchange','performancechange'])window.addEventListener(event,sync);
 document.addEventListener('visibilitychange',sync);
 document.addEventListener('pointerdown',()=>{if(!reduced&&!frame&&localStorage.motion!=='off')frame=requestAnimationFrame(burst)});
 sync();
 Object.defineProperty(window,'collectFrames',{set(){
  setTimeout(()=>{window.measureSnow=true},16000);
  setTimeout(()=>{window.measureSnow=false;if(intervals.length){
    intervals.sort((a,b)=>a-b);
    send('frames',{fps:1000*intervals.length/intervals.reduce((a,b)=>a+b),p95:intervals[Math.floor(intervals.length*.95)]});
  }},45000);
 }});
};
window.extras=({admin,t,insert,$,click})=>{
 insert(document.body,'<dialog class="sheet" id="settings"><h2></h2><p></p><label><input type="checkbox"> <span></span></label><div><button id="check"></button><button id="restart"></button><button id="back"></button></div></dialog>');
 const box=$('settings'),auto=box.querySelector('input');
 auto.onchange=()=>send('auto',{on:auto.checked});
 click('check',()=>{box.close();send('check')});
 click('restart',()=>{box.close();send('restart')});
 click('back',()=>box.close());
 if(!admin){
 insert(document.body,'<dialog class="sheet" id="auth"><form autocomplete="off"><h2></h2><p></p><input type="password" id="pw"><input type="password" id="repeat"><div><button id="confirm"></button><button type="button" id="cancel"></button></div></form></dialog>');
 click('cancel',()=>$('auth').close());
 $('auth').onclose=()=>{$('pw').value=$('repeat').value=''};
 }
 return d=>{
 if(d.settings){
 box.querySelector('h2').textContent=t('Güncellemeler','Updates');
 box.querySelector('p').textContent=t('Çalışan sürüm','Running version')+' · '+d.version+(d.pending?'  →  '+d.pending:'');
 auto.checked=d.automatic;box.querySelector('span').textContent=t('İmzalı güncellemeleri açılışta ve 6 saatte bir indir ve uygulamayı yeniden başlat','Download signed updates at launch and every 6 hours and restart the app');
 $('check').textContent=t('Denetle ve varsa güncelleyip yeniden başlat','Check, update and restart if available');$('restart').hidden=!d.pending;
 $('restart').textContent=t('Yeniden başlat','Restart now');$('back').textContent=t('Kapat','Close');box.showModal();return true;
 }
 if(d.auth){
 const dialog=$('auth'),pw=$('pw'),again=$('repeat');
 dialog.querySelector('h2').textContent=d.create?t('Yönetici şifresi oluştur','Create administrator password'):t('Yönetici onayı','Administrator confirmation');
 dialog.querySelector('p').textContent=d.create?t('En az 12 karakter kullan. Windows şifreni kullanma.','Use at least 12 characters. Do not reuse your Windows password.'):d.required?t('Yönetici şifresini gir.','Enter the administrator password.'):t('Yönetici şifresi kurulmadı. Devam edilsin mi?','No password is set. Continue?');
 pw.hidden=!d.create&&!d.required;pw.required=!pw.hidden;pw.minLength=d.create?12:1;
 again.hidden=!d.create;again.required=d.create;again.placeholder=t('Şifreyi tekrarla','Repeat password');
 again.setCustomValidity('');again.oninput=()=>again.setCustomValidity('');
 $('confirm').textContent=t('Onayla','Confirm');$('cancel').textContent=t('Vazgeç','Cancel');
 dialog.querySelector('form').onsubmit=e=>{e.preventDefault();
 if(d.create&&pw.value!==again.value){again.setCustomValidity(t('Şifreler eşleşmiyor','Passwords differ'));again.reportValidity();return}
 send(d.auth,{confirmed:true,password:pw.value});dialog.close()};
 dialog.showModal();return true;
 }
 if(d.requestGame){$('btn-request-time').click();document.querySelector('[data-req-cat=gaming]').click();return true}
 return false;
 };
};

