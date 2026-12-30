window.tools=({admin,t,$,get,fmtClock})=>{
 const button=document.createElement('button')
 button.id='tools';button.className=$('btn-updates').className;button.textContent='☷';
 $('btn-snow').before(button)
 const modal=document.createElement('dialog')
 modal.className='sheet';modal.id='center';document.body.append(modal)
 const titles=()=>[t('İstatistik','Stats'),t('Program','Schedule'),t('Oyunlar','Games'),t('Bildirimler','Alerts'),t('Ödül','Reward'),t('Tanılama','Diagnostics'),t('Görünüm','Style'),t('Yenilikler','Changes'),t('Yedek','Backup')]
 const source=k=>({manual:t('Elle eklenen EXE','Custom EXE'),known:t('Bilinen oyun işlemi','Known game process'),library:t('Oyun kütüphanesi','Game library'),minecraft:t('Minecraft Java işlemi','Minecraft Java process'),idle:t('Eşleşme yok','No match')})[k]||'—'
 const prefs=()=>{document.body.dataset.theme=localStorage.palette||'mint';document.body.classList.toggle('still',localStorage.motion==='off');window.dispatchEvent(new Event('performancechange'))}
 prefs()
 const open=(i,period=1)=>{
 const d=get(), b=d.budgets?.everyday, info=admin?b?.plus:d.diagnosis, rules=structuredClone(info?.rules||{}), linked=admin&&!!rules.games
 const tabs=linked?[0,1,2,3,4,5,6,7]:[5,6,7];if(linked&&info.features32)tabs.push(8)
 if(i==null)i=linked?0:5
 modal.innerHTML=`<header><strong>PC Guardian <small> / 3.2.0</small></strong><button id="done">×</button></header><nav></nav><section></section>`
 $('done').onclick=()=>modal.close()
 const main=modal.querySelector('section')
 function add(tag,msg='',parent=main){let el=document.createElement(tag);el.textContent=msg;parent.append(el);return el}
 function btn(label,fn,parent=main){const el=add('button',label,parent);el.onclick=fn;return el}
 for(const n of tabs)btn(titles()[n],()=>open(n),modal.querySelector('nav')).classList.toggle('sel',n===i)
 add('h2',titles()[i])
 function check(label,value){let l=add('label',label),c=add('input','',l);c.type='checkbox';c.checked=value;return c}
 function save(read){
 const msg=add('p')
 const el=btn(t('Kaydet','Save'),()=>{
 if(!get().online||get().busy){msg.textContent=t('Bağlantıyı kontrol edip tekrar dene','Check the connection and retry');return}
 if(JSON.stringify(get().budgets.everyday.plus?.rules)!==JSON.stringify(info.rules)){msg.textContent=t('Kurallar değişti. Sekmeyi tekrar aç.','Rules changed. Reopen this tab.');return}
 if(![...main.querySelectorAll('input')].every(x=>x.reportValidity()))return
 if(read()===false)return
 send('rules',{reply:JSON.stringify(rules)});modal.close()
 });el.className='sel';el.disabled=!d.online||d.busy
 }
 if(i===0){
 const periods=[1,7,30],days=periods[period]
 const bar=add('nav')
 periods.forEach((n,j)=>btn(n+t(' gün',' days'),()=>open(0,j),bar).classList.toggle('sel',j===period))
 const start=Date.parse(d.day+'T00:00:00Z')
 const rows=d.days.filter(([day])=>{let age=(start-Date.parse(day+'T00:00:00Z'))/86400000;return age>=0&&age<days})
 const total=k=>rows.reduce((sum,r)=>sum+r[k],0)
 add('p',t('Normal','Everyday')+'  '+fmtClock(total(1))+'   ·   '+t('Oyun','Gaming')+'  '+fmtClock(total(2)))
 const max=Math.max(1,...rows.map(r=>r[1]+r[2]))
 for(const [day,a,g] of rows){
 const row=add('article');add('small',day.slice(5),row)
 const rail=add('aside','',row)
 for(const n of [a,g])add('i','',rail).style.width=(100*n/max)+'%'
 add('small',fmtClock(a+g),row);row.title=fmtClock(a)+' / '+fmtClock(g)
 }
 add('h3',t('Oyun başına · İlk 32','Per game · Top 32'))
 const games=info.played.filter(x=>x[1][period]).sort((x,y)=>y[1][period]-x[1][period])
 for(const [name,n] of games)add('label',name).append(add('strong',fmtClock(n[period])))
 if(!games.length)add('p',t('Bu dönemde oyun kaydı yok. Ayrıntılar 3.1.0 ile başlar.','No games recorded for this period. Details start with 3.1.0.'))
 }
 if(i===1){
 const pause=info.features32&&check(t('60 dk aktif kullanımda 5 dk mola hatırlat','Suggest a 5 minute break every active hour'),rules.breaks)
 const week=check(t('Haftalık limitleri kullan','Use weekly limits'),!!rules.week)
 add('p',t('Gün / Normal dk / Oyun dk · Etkinken standart limitlerin yerini alır.','Day / Everyday min / Gaming min · Replaces default limits while active.'))
 const inputs=t('Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar','Monday Tuesday Wednesday Thursday Friday Saturday Sunday').split(' ').map((day,j)=>{
 const line=add('article');add('span',day,line)
 return (rules.week?.[j]||[b.defaultBase,d.budgets.gaming.defaultBase]).map(n=>{const x=add('input','',line);Object.assign(x,{type:'number',min:1,max:1440,required:true,value:n});return x})
 })
 const syncWeek=()=>inputs.flat().forEach(x=>x.disabled=!week.checked);week.onchange=syncWeek;syncWeek()
 const night=check(t('Uyku saatinde oyunu sınırla','Restrict gaming at bedtime'),!!rules.night)
 const times=(rules.night||[1320,420]).map((n,j)=>{const x=add('input','',add('label',j?t('Bitiş','End'):t('Başlangıç','Start')));x.type='time';x.required=true;x.value=fmtClock(n*60).slice(0,5);return x})
 const syncNight=()=>times.forEach(x=>{x.disabled=!night.checked;x.setCustomValidity('')});night.onchange=syncNight;times[0].oninput=syncNight;syncNight()
 add('p',t('Takip edilen PC’nin saati geçerli. 5 dk sonra desteklenen oyunlara kapatma isteği gider. Diğerlerinde uyarı gösterilir.','Uses the tracked PC clock. Supported games receive a close request after 5 min. Others get a warning.'))
 save(()=>{if(night.checked&&times[0].value===times[1].value){times[1].setCustomValidity(t('Farklı bir saat seç','Choose another time'));times[1].reportValidity();times[1].oninput=()=>times[1].setCustomValidity('');return false}
 if(pause)rules.breaks=pause.checked;rules.week=week.checked?inputs.map(pair=>pair.map(x=>Number(x.value))):null;rules.night=night.checked?times.map(x=>x.valueAsNumber/60000):null})
 }
 if(i===2){
 add('p',t('Görev Yöneticisi → Ayrıntılar bölümündeki EXE adını yaz. Her satıra bir oyun, en fazla 32. Yalnızca takip için.','Enter executable names from Task Manager → Details. One per line, up to 32. Tracking only.'))
 const box=add('textarea');box.placeholder='mygame.exe';box.value=rules.games.join('\n');box.oninput=()=>box.setCustomValidity('')
 save(()=>{const names=[...new Set(box.value.toLowerCase().split('\n').map(x=>x.trim()).filter(Boolean))]
 if(names.length>32||names.some(x=>!/^[-a-z0-9 ._()]{1,60}\.exe$/.test(x))){box.setCustomValidity(t('Listeyi kontrol et. Örnek: game.exe','Check the list. Example: game.exe'));box.reportValidity();return false}
 rules.games=names})
 }
 if(i===3){
 add('p',t('Bu cihaza bağlı Windows yönetici panellerinde gösterilir.','Shown in Windows admin panels connected to this PC.'))
 const flags=[t('Oyun açıldığında','Game started'),t('Oyun kapandığında','Game ended'),t('15 ve 5 dakika kala','15 and 5 minutes left')].map((name,j)=>check(name,rules.alerts[j]))
 const phone=info.features32&&check(t('Oyun açılışında kayıtlı telefonlara Firebase ile oyun adını gönder','Send game names to subscribed phones via Firebase at launch'),rules.phone)
 const clock=info.features32&&check(t('Saat değişirse paneli ve telefonları uyar','Alert panel and phones on clock changes'),rules.clock)
 save(()=>{rules.alerts=flags.map(x=>x.checked);if(phone){rules.phone=phone.checked;rules.clock=clock.checked}})
 }
 if(i===4){
 if(info.night)add('p',t('Uyku saati aktif. Ödül uyku saatini kaldırmaz.','Bedtime is active. A reward does not override it.'))
 add('p',t('Ödev tamamlandı mı? Bugün için ek oyun süresi ver.','Homework done? Grant extra gaming time for today.'))
 for(const n of [10,15,30,60])btn('+'+n+t(' dk',' min'),()=>{if(!get().online||get().day!==d.day)return;send('add',{category:'gaming',minutes:n,day:d.day});modal.close()}).disabled=!d.online
 }
 if(i===5){
 if(info){
 if(admin&&!d.online)add('p',t('Çevrimdışı · Son alınan bilgiler','Offline · Last known details'))
 const data=[[t('Sürüm','Version'),info.version||d.version],[t('Kayıt günü','Budget date'),d.day||info.day],[t('Son yenileme','Last reset'),info.reset||'—'],[t('Oyun','Game'),info.game||d.game||'—'],[t('Algılama','Detection'),source(info.source)],[t('Uyku saati','Bedtime'),info.night?t('Aktif','Active'):'—']]
 if(admin)data.push([t('Adres','Address'),d.address||'—'],[t('Bağlantı','Connection'),d.online?t('Bağlı','Connected'):t('Çevrimdışı','Offline')],[t('Son bağlantı','Last seen'),d.lastSeen||'—'])
 if(info.clockEvent)data.push([t('Saat değişikliği','Clock change'),info.clockEvent])
 for(const [label,value] of data)add('label',label).append(add('strong',value))
 btn(t('Yenile','Refresh'),()=>open(5))
 }else add('p',t('3.1.0 veya üstü bir istemciye bağlan.','Connect to a client running 3.1.0 or later.'))
 }
 if(i===6){
 const select=(label,key,options)=>{const x=add('select','',add('label',label));for(const [k,v]of options)x.add(new Option(v,k));x.value=localStorage[key]||options[0][0];x.onchange=()=>{localStorage[key]=x.value;prefs()}}
 select(t('Tema','Theme'),'palette',[['mint',t('Nane','Mint')],['violet',t('Mor','Violet')],['ocean',t('Okyanus','Ocean')],['amber',t('Kehribar','Amber')],['contrast',t('Yüksek kontrast','High contrast')]])
 select(t('Kar yoğunluğu','Snow density'),'flakeCount',[[40,t('Yoğun','Dense')],[24,t('Orta','Medium')],[10,t('Az','Light')]])
 select(t('Performans','Performance'),'motion',[['full','60 FPS'],['eco','30 FPS'],['off',t('Hareketi azalt','Reduce motion')]])
 }
 if(i===7){
 for(const [v,n] of [['3.2.0',t('Mola hatırlatıcıları, telefon uyarıları, saat kontrolü ve ayar yedekleme.','Break reminders, phone alerts, clock monitoring and settings backup.')],['3.1.0',t('Haftalık program, uyku saati, oyun listesi, grafikler, bildirimler, ödüller, tanılama ve görünüm seçenekleri.','Weekly schedules, bedtime, game list, charts, alerts, rewards, diagnostics and appearance.')],['3.0.4',t('Minecraft takibi, günlük limit onarımı ve otomatik yeniden başlatma.','Minecraft tracking, daily limit recovery and automatic restart.')],['3.0.3',t('CurseForge desteği.','CurseForge support.')]]){add('h3','v'+v);add('p',n)}
 }
 if(i===8){
 add('p',t('Limitler, program, oyun listesi ve uyarı tercihleri. Şifre, cihaz kodu ve geçmiş dahil edilmez. Aşağıdaki metni bir dosyaya kaydet.','Limits, schedule, games and alert preferences. No password, pairing code or history. Save the text to a file.'))
 const payload=JSON.stringify({format:'pcguardian-1',limits:[b.defaultBase,d.budgets.gaming.defaultBase],rules})
 const area=add('textarea');area.value=payload
 btn(t('Yedeği seç','Select backup'),()=>{area.focus();area.select()})
 btn(t('JSON indir','Download JSON'),()=>{const a=document.createElement('a');a.download='PCGuardian-'+d.day+'.json';a.href=URL.createObjectURL(new Blob([payload],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)})
 const file=add('input');file.type='file';file.accept='.json';file.onchange=async()=>{if(file.files[0]?.size<=8000)area.value=await file.files[0].text()}
 const msg=add('p')
 btn(t('Geri yükle','Restore'),()=>{
 try{
 const obj=JSON.parse(area.value)
 if(obj.format!=='pcguardian-1'||!obj.rules||obj.limits?.length!==2||area.value.length>8000)throw Error()
 msg.textContent=t('Mevcut program ve uyarı ayarları değişecek. Yeni limitler (dk) ','Schedule and alert settings will change. New limits (min) ')+obj.limits.join(' / ')
 btn(t('Değişiklikleri onayla','Confirm replacement'),()=>{if(get().online&&!get().busy){send('restore',{reply:JSON.stringify(obj)});modal.close()}},msg)
 }catch{msg.textContent=t('Geçersiz yedek','Invalid backup')}
 })
 }
 if(!modal.open)modal.showModal()
 modal.scrollTop=0
 }
 button.onclick=()=>open()
 return (announce=false)=>{button.textContent='☷ '+t('Araçlar','Tools');if(announce&&!modal.open)open(7)}
};
