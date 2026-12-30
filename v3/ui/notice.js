const send=(action,data={})=>window.__TAURI__.core.invoke('dispatch',{data:{action,...data}});
let timer;
window.display=(d,en)=>{
 const t=(a,b)=>en?b:a, $=id=>document.querySelector(id);
 const yes=$('#yes'),no=$('#no'),later=$('#later'),input=$('input');
 const req=d.type==='request', grace=d.type==='grace';
 input.hidden=no.hidden=!req;yes.hidden=!(req||grace||d.type==='lost');
 input.value='';input.placeholder=t('Yanıtın (isteğe bağlı)','Reply (optional)');
 $('strong').textContent='PC Guardian   /   '+(d.gaming?t('Oyun','Gaming'):t('Normal kullanım','Everyday use'));
 $('h2').textContent=({break:t('Mola zamanı','Break time'),activity:t('Etkinlik','Activity'),request:t('Ek süre talebi','Extra time request')+' · '+d.minutes+t(' dk',' min'),decision:d.accepted?'+'+d.minutes+t(' dakika verildi',' minutes granted'):t('Talep reddedildi','Request declined'),warning:t('Kalan süre','Time left')+' · '+d.clock,grace:t('İlerlemeni kaydet','Save your progress'),lost:t('Bağlantı uyarısı','Connection alert')})[d.type];
 $('p').textContent=d.reason||d.reply||d.text||(req?t('Neden belirtilmedi','No reason supplied'):'');
 later.textContent=req?t('Sonra','Later'):t('Tamam','OK');later.onclick=()=>send('dismiss');
 yes.textContent=req?t('Kabul et','Approve'):grace?t('Ek süre iste','Request time'):t('Paneli aç','Open panel');
 no.textContent=t('Reddet','Decline');
 yes.onclick=()=>send(req?'approve':grace?'openRequest':'show',{ident:d.ident,reply:input.value});
 no.onclick=()=>send('reject',{ident:d.ident,reply:input.value});
 clearInterval(timer);
 if(grace){
  const tick=()=>{const n=Math.max(0,Math.ceil(d.deadline-Date.now()/1000));$('p').textContent=t('Desteklenen oyunlar için kapatma isteği: ','Close request for supported games: ')+Math.floor(n/60)+':'+String(n%60).padStart(2,'0');if(!n){clearInterval(timer);send('dismiss')}};
  timer=setInterval(tick,1000);tick();
 }else if(!req)timer=setTimeout(()=>send('dismiss'),20000);
};
send('noticeReady');
