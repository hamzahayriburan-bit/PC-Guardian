import 'dart:convert';
import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'link.dart';

class Controls extends StatefulWidget{
 final Data d;
 final bool en;
 const Controls(this.d,this.en,{super.key});
 @override
 State<Controls> createState()=>_ControlsState();
}
class _ControlsState extends State<Controls>{
 late final Data info=widget.d['plus'];
 late final Data rules=jsonDecode(jsonEncode(info['rules']));
 late final bool extended=info['features32']==true;
 late final List week=rules['week']??List.generate(7,(_)=>[widget.d['defaultBase'],widget.d['game']['defaultBase']]);
 late bool weekly=rules['week']!=null,night=rules['night']!=null;
 late final List times=rules['night']??[1320,420];
 late String names=rules['games'].join('\n');
 int period=1;
 String t(String a,String b)=>widget.en?b:a;
 Widget group(IconData icon,String name,List<Widget> items)=>Card(child:ExpansionTile(leading:Icon(icon),title:Text(name),childrenPadding:const EdgeInsets.all(14),children:items));
 Widget toggle(String title,bool value,void Function(bool) change)=>SwitchListTile(contentPadding:EdgeInsets.zero,title:Text(title),value:value,onChanged:(v)=>setState(()=>change(v)));
 void warn(String msg)=>ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text(msg)));
 void save(){
 final games=names.split('\n').map((s)=>s.trim().toLowerCase()).where((s)=>s.isNotEmpty).toSet().toList();
 if(games.length>32||games.any((g)=>!RegExp(r'^[-a-z0-9 ._()]{1,60}\.exe$').hasMatch(g))){warn(t('EXE listesini kontrol et','Check EXE names'));return;}
 if((night&&times[0]==times[1])||(weekly&&week.any((pair)=>pair.any((v)=>v<1||v>1440)))){warn(t('Dakika 1–1440 olmalı. Uyku saatleri farklı olmalı.','Use 1–1440 minutes and distinct bedtime endpoints.'));return;}
 rules['games']=games;rules['week']=weekly?week:null;rules['night']=night?times:null;
 Navigator.pop(context,{'op':'rules','reply':jsonEncode(rules)});
 }
 Future<void> restore()async{
 final text=(await Clipboard.getData('text/plain'))?.text;
 if(!mounted)return;
 try{
 if(text==null||text.length>8000)throw const FormatException();
 final Data b=jsonDecode(text);
 if(b['format']!='pcguardian-1'||b['rules'] is! Data||b['limits'] is! List)throw const FormatException();
 final ok=await showDialog<bool>(context:context,builder:(c)=>AlertDialog(title:Text(t('Kurallar, bildirimler ve limitler değişsin mi?','Replace rules, alerts and limits?')),content:Text(b['limits'].toString()),actions:[TextButton(onPressed:()=>Navigator.pop(c,false),child:Text(t('Vazgeç','Cancel'))),FilledButton(onPressed:()=>Navigator.pop(c,true),child:Text(t('Geri yükle','Restore')))]));
 if(mounted&&ok==true)Navigator.pop(context,{'op':'restore','reply':jsonEncode(b)});
 }catch(_){if(mounted)warn(t('Geçersiz yedek','Invalid backup'));}
 }
 @override
 Widget build(BuildContext context){
 final labels=t('Pzt Sal Çar Per Cum Cmt Paz','Mon Tue Wed Thu Fri Sat Sun').split(' ');
 final alerts=[t('Oyun açılışı','Game starts'),t('Oyun kapanışı','Game ends'),t('15 ve 5 dakika kala','15 and 5 minutes left')];
 final today=DateTime.parse(widget.d['day']+'T00:00:00Z');
 final days=[1,7,30][period];
 final rows=(widget.d['history'] as List).where((r){final age=today.difference(DateTime.parse(r[0]+'T00:00:00Z')).inDays;return age>=0&&age<days;}).toList();
 final total=rows.fold<int>(0,(sum,r)=>sum+(r[1] as int)+(r[2] as int));
 return Scaffold(appBar:AppBar(title:Text(t('Araçlar','Tools'))),body:ListView(padding:const EdgeInsets.all(12),children:[
 Text('PC Guardian v'+info['version']+' · '+(info['game']??'—')),
 group(Icons.insights,t('İstatistik','Statistics'),[
 Wrap(children:[for(int i=0;i<3;i++)ChoiceChip(label:Text([1,7,30][i].toString()+t(' gün',' days')),selected:period==i,onSelected:(_)=>setState(()=>period=i))]),
 Text(t('Toplam','Total')+' · '+clock(total)),
 for(final r in rows)...[Text([r[0],clock(r[1]),clock(r[2])].join(' · ')),TweenAnimationBuilder<double>(tween:Tween(begin:0.0,end:total==0?0.0:((r[1] as int)+(r[2] as int))/total),duration:const Duration(milliseconds:350),builder:(_,v,child)=>LinearProgressIndicator(value:v))],
 for(final r in info['played'])if(r[1][period]>0)ListTile(title:Text(r[0]),trailing:Text(clock(r[1][period]))),
 ]),
 group(Icons.calendar_month,t('Program','Schedule'),[
 toggle(t('Haftalık limitler','Weekly limits'),weekly,(v)=>weekly=v),
 if(weekly)...[Text(t('Normal / Oyun · dakika','Everyday / Gaming · minutes')),
 for(int i=0;i<7;i++)Row(children:[SizedBox(width:48,child:Text(labels[i])),for(int j=0;j<2;j++)Expanded(child:TextFormField(initialValue:week[i][j].toString(),keyboardType:TextInputType.number,onChanged:(s)=>week[i][j]=int.tryParse(s)??0))])],
 toggle(t('Uyku saati','Bedtime'),night,(v)=>night=v),
 if(night)for(int i=0;i<2;i++)TextButton(onPressed:()async{final picked=await showTimePicker(context:context,initialTime:TimeOfDay(hour:times[i]~/60,minute:times[i]%60));if(mounted&&picked!=null)setState(()=>times[i]=picked.hour*60+picked.minute);},child:Text((i==0?t('Başlangıç','Start'):t('Bitiş','End'))+' · '+clock(times[i]*60).substring(0,5))),
 if(extended)toggle(t('60 dakikada bir 5 dk mola hatırlat','Suggest a 5 min break every hour'),rules['breaks']==true,(v)=>rules['breaks']=v)
 ]),
 group(Icons.sports_esports,t('Oyun takibi','Game detection'),[TextFormField(initialValue:names,maxLines:5,decoration:InputDecoration(hintText:'example.exe',labelText:t('Her satıra bir EXE','One EXE per line')),onChanged:(s)=>names=s)]),
 group(Icons.notifications,t('Bildirimler','Alerts'),[
 Text(t('Windows yönetici paneli','Windows admin panel')),
 for(int i=0;i<3;i++)toggle(alerts[i],rules['alerts'][i],(v)=>rules['alerts'][i]=v),
 if(extended)...[toggle(t('Telefonlara oyun adını Firebase ile gönder','Send game name to phones via Firebase'),rules['phone']==true,(v)=>rules['phone']=v),toggle(t('Saat değişikliği uyarısı','Clock change alert'),rules['clock']==true,(v)=>rules['clock']=v)]
 ]),
 group(Icons.monitor_heart,t('Tanılama','Diagnostics'),[Text([info['source'],info['reset'],info['night']==true?t('Uyku saati','Bedtime'):'',info['clockEvent']??''].join(' · '))]),
 if(extended)group(Icons.save_alt,t('Yedekleme','Backup'),[
 Text(t('Kayıtlı kurallar ve limitler. Şifre veya geçmiş içermez.','Saved rules and limits only. No password or history.')),
 TextButton(onPressed:()async{await Clipboard.setData(ClipboardData(text:jsonEncode({'format':'pcguardian-1','limits':[widget.d['defaultBase'],widget.d['game']['defaultBase']],'rules':info['rules']})));if(mounted)warn(t('Kopyalandı. Güvenli bir yere kaydet.','Copied. Save somewhere safe.'));},child:Text(t('Panoya kopyala','Copy backup'))),
 TextButton(onPressed:restore,child:Text(t('Panodan geri yükle','Restore clipboard backup')))
 ]),
 Text(t('0.3.0 · Program, raporlar, ödüller ve cihaz bilgileri','0.3.0 · Schedules, reports, rewards and device details')),
 ]),bottomNavigationBar:SafeArea(child:Padding(padding:const EdgeInsets.all(12),child:FilledButton(onPressed:save,child:Text(t('Kuralları kaydet','Save rules'))))));
 }
}