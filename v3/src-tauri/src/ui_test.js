(()=>{
 try{
  const el=id=>document.getElementById(id);
  const require=(ok,msg)=>{if(!ok)throw Error(msg)};
  require(el('btn-snow')&&el('btn-updates'),'header');
  const version="__VERSION__";
  require(el("app-version").textContent==="v"+version,"header version");
  window.receive({settings:true,version,automatic:false,pending:'3.1.0'});
  require(el('settings').open&&!el('restart').hidden,'update dialog');
  require(el("settings").querySelector("p").textContent.includes("· "+version),"dialog version");
  el("back").click();
  if(el('admin-clock')){
   require(el('login-version').textContent==='v'+version,'login version');
   require(!el('login').hidden,'login');
   const sample={remaining:7200,base:120,defaultBase:120,bonus:0,deducted:0,used:0,requested:0};
   window.receive({login:false,lang:'en',startup:true,online:true,connection:'Online',note:'',day:'2026-12-26',days:[['2026-12-26',60,30]],events:[],budgets:{everyday:{...sample,remaining:3600},gaming:sample}});
   document.querySelector('[data-admin-cat=gaming]').click();
   require(el('admin-clock').textContent==='02:00:00','gaming clock');
   el('btn-history').click();require(el('history').open,'history');el('history').close();
   sample.plus={features32:true,canReset:true,rules:{games:[],week:null,night:null,alerts:[false,false,false]},played:[['Minecraft',[5,5,5]]],source:'minecraft'};
   window.receive({login:false,lang:'tr',startup:true,online:true,connection:'Online',note:'',day:'2026-12-26',days:[['2026-12-26',60,30]],events:[],budgets:{everyday:sample,gaming:sample}});
   el('btn-reset-time').click();require(el('reset-time').open&&el('refill').textContent.includes('120'),'reset');
   el('cancel-reset').click();require(!el('reset-time').open,'cancel reset');
   el('tools').click();require(el('center').textContent.includes('Minecraft'),'report');
   for(let i=1;i<9;i++){
    el('center').querySelectorAll('nav:first-of-type button')[i].click();
    if(i===1)require(el('center').querySelectorAll('input[type=number]').length===14,'schedule');
    if(i===8){
     const backup=JSON.parse(el('center').querySelector('textarea').value);
     require(backup.format==='pcguardian-1'&&backup.limits.join(',')==='120,120'&&!backup.password&&!backup.history,'backup');
    }
    if(i===3)require(el('center').querySelectorAll('input[type=checkbox]').length===5,'phone and clock');
    if(i===5)require(el('center').textContent.includes('Son bağlantı'),'last seen');
    if(i===2)require(el('center').querySelector('textarea'),'games');
   }
   el('done').click();
   el('btn-change-limit').click();require(el('modal-limit').open,'limit');
  }else{
   el('tools').click();require(el('center').open,'client tools');el('done').click();
   window.receive({auth:'remote',create:true,required:false});
   require(el('auth').open,'remote');el('cancel').click();
   window.receive({lang:'en',timers:{mode:'gaming',everydayLeft:3600,everydayTotal:10800,gamingTotal:7200,gamingLeft:600,gamingElapsed:6600},game:'Test',requests:{gaming:[15,''],everyday:[0,'']},remote:true,remoteLabel:'Test',ask:'Test',badge:'Test',used:'02:00:00',status:'Active'});
   require(el('gaming-clock').textContent==='00:10:00','game clock');
   el('btn-request-time').click();require(el('modal-request').open,'request');
   document.querySelector('[data-req-min="30"]').click();require(el('duration').value==='30','request time');
  }
  send('verified');
 }catch(e){send('error',{message:String(e)})}
})();
