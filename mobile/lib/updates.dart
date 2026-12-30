import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import 'alerts.dart' as alerts;
import 'link.dart';

const feed = 'https://raw.githubusercontent.com/hamzahayriburan-bit/PC-Guardian/updates/mobile';
const sourceUrl = '$feed/source.json';
const installer = MethodChannel('pcguardian/updates');

List<int> parts(String version) {
  if (!RegExp(r'^(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})\.(0|[1-9]\d{0,4})$').hasMatch(version)) {
    throw const FormatException();
  }
  return version.split('.').map(int.parse).toList();
}

bool newer(String candidate, String running) {
  final a = parts(candidate), b = parts(running);
  for (var i = 0; i < 3; i++) {
    if (a[i] != b[i]) return a[i] > b[i];
  }
  return false;
}

Data manifest(List<int> raw) {
  final Data value = jsonDecode(utf8.decode(raw));
  parts(value['version']);
  if (value['size'] is! int || value['size'] < 1 || value['size'] > 300000000 ||
      !RegExp(r'^[a-f0-9]{64}$').hasMatch(value['sha256']) || value['history'] is! List) {
    throw const FormatException();
  }
  for (final row in value['history']) {
    parts(row['version']);
    if (row['tr'] is! String || row['en'] is! String) throw const FormatException();
  }
  return value;
}

Future<HttpClientResponse> fetch(HttpClient client, Uri url) async {
  final req = await client.getUrl(url).timeout(const Duration(seconds: 12));
  final res = await req.close().timeout(const Duration(seconds: 20));
  if (res.statusCode != 200 || res.redirects.any((r) => r.location.scheme == 'http')) {
    throw const HttpException('Download failed');
  }
  return res;
}

class UpdateButton extends StatefulWidget {
  final String running;
  final bool en;
  const UpdateButton(this.running, this.en, {super.key});
  @override
  State<UpdateButton> createState() => _UpdateButtonState();
}

class _UpdateButtonState extends State<UpdateButton> with WidgetsBindingObserver {
  final revision = ValueNotifier<int>(0);
  Data? current;
  bool checking = false, downloading = false, automatic = true;
  double progress = 0;
  String status = '';
  DateTime? last;
  Timer? timer;
  HttpClient? transport;
  bool get available => current != null && newer(current!['version'], widget.running);
  String t(String tr,String en) => widget.en ? en : tr;

  void refresh() {
    if (!mounted) return;
    setState(() {});
    revision.value++;
  }

  @override
  void initState() {
    super.initState();
    if (!Platform.isAndroid && !Platform.isIOS) return;
    WidgetsBinding.instance.addObserver(this);
    unawaited(start());
    timer = Timer.periodic(const Duration(hours: 6), (_) => resume());
  }

  Future<void> start() async {
    try {
      automatic = await alerts.vault.read(key:'update.auto') != 'off';
    } catch (_) {}
    if (mounted) resume();
  }

  void resume() {
    if (automatic && WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed &&
        (last == null || DateTime.now().difference(last!).inHours >= 6)) {
      unawaited(check());
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) resume();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    timer?.cancel();
    transport?.close(force:true);
    revision.dispose();
    super.dispose();
  }

  Future<void> announce(String version) async {
    final msg = t('Mobil güncelleme hazır', 'Mobile update available');
    if (await alerts.vault.read(key:'update.seen') == version || !mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content:Text('$msg · v$version'),
      action:SnackBarAction(label:t('Göster','View'),onPressed:(){if(mounted) open();}),
    ));
    if (Platform.isAndroid) {
      if (!alerts.ready) await alerts.androidInit(main:true);
      await alerts.local.show(id:40,title:'PC Guardian v$version',body:msg,
        notificationDetails:const NotificationDetails(android:AndroidNotificationDetails('updates','PC Guardian updates',importance:Importance.high)));
    } else if (Platform.isIOS) {
      await alerts.channel.invokeMethod('notifyUpdate',{'version':version,'body':msg});
    }
    await alerts.vault.write(key:'update.seen',value:version);
  }

  Future<void> check() async {
    if (checking || downloading) return;
    checking = true;
    last = DateTime.now();
    status = t('Denetleniyor…','Checking…');
    refresh();
    final client = transport = HttpClient();
    try {
      final response = await fetch(client,Uri.parse('$feed/latest.json'));
      final bytes = <int>[];
      await for (final chunk in response.timeout(const Duration(seconds:12))) {
        if (bytes.length + chunk.length > 65536) throw const FormatException();
        bytes.addAll(chunk);
      }
      if(!mounted)return;
      current = manifest(bytes);
      status = available ? t('Yeni sürüm hazır','Update available') : t('Güncelsin','Up to date');
      if (available) {
        try { await announce(current!['version']); } catch (_) {}
      }
    } catch (_) {
      status = t('Kontrol başarısız. Tekrar dene.','Check failed. Try again.');
    } finally {
      client.close(force:true);
      checking = false;
      refresh();
    }
  }

  Future<bool> valid(File file,Data d) async =>
      await file.exists() && await file.length() == d['size'] &&
      (await sha256.bind(file.openRead()).first).toString() == d['sha256'];

  Future<void> install() async {
    if (downloading || checking || !available || !Platform.isAndroid) return;
    final d=current!;
    downloading=true;
    progress=0;
    status=t('Paket kontrol ediliyor','Checking package');
    refresh();
    final client=transport=HttpClient();
    try {
      final file=File((await installer.invokeMethod<String>('path'))!);
      if (!await valid(file,d)) {
        final v=d['version'];
        final url=Uri.parse('https://github.com/hamzahayriburan-bit/PC-Guardian/releases/download/mobile-v$v/PCGuardian-Mobile-$v.apk');
        final result=await fetch(client,url);
        int count=0;
        final int size=d['size'];
        final out=file.openWrite();
        try {
          await for(final chunk in result.timeout(const Duration(seconds:30))){
            count+=chunk.length;
            if(count>size)throw const FormatException();
            out.add(chunk);
            if(count/size-progress>=0.01){
              progress=count/size;
              status=t('İndiriliyor','Downloading');
              refresh();
            }
          }
        } finally {await out.close();}
        if(!await valid(file,d))throw const FormatException();
      }
      if(!mounted)return;
      progress=1;
      final ok=await installer.invokeMethod<bool>('install');
      status=ok==true?t('Android kurulumunu onayla','Confirm the Android installer'):t('Bu kaynağa izin verip tekrar Güncelle’ye dokun.','Allow this source and tap Update again.');
    } catch (_) {
      status=t('İndirme, doğrulama veya kurulum başarısız. Eski uygulamayı silmeden tekrar dene.','Download, verification or installation failed. Retry without uninstalling.');
    } finally {
      client.close(force:true);
      downloading=false;
      refresh();
    }
  }

  void open() {
    showModalBottomSheet<void>(context:context,isScrollControlled:true,useSafeArea:true,
      builder:(sheet)=>ValueListenableBuilder<int>(valueListenable:revision,builder:(ctx,value,child){
        final history=current?['history']??[];
        return SafeArea(child:SingleChildScrollView(padding:const EdgeInsets.all(22),child:Column(
          mainAxisSize:MainAxisSize.min,crossAxisAlignment:CrossAxisAlignment.stretch,children:[
          Text(t('Güncellemeler','Updates'),style:Theme.of(ctx).textTheme.headlineSmall),
          Text('PC Guardian · v'+widget.running+(available?'  →  v'+current!['version']:'')),
          SwitchListTile(contentPadding:EdgeInsets.zero,title:Text(t('Otomatik kontrol','Automatic checks')),
            subtitle:Text(t('Açılışta ve uygulama etkinken 6 saatte bir','At launch and every 6 hours while active')),
            value:automatic,onChanged:(on)async{
              automatic=on;refresh();
              try{await alerts.vault.write(key:'update.auto',value:on?'on':'off');}catch(_){}
              if(on&&mounted)resume();
            }),
          Text(status),
          if(downloading)...[LinearProgressIndicator(value:progress),Text('%'+(progress*100).floor().toString())],
          FilledButton.icon(onPressed:checking||downloading?null:check,icon:const Icon(Icons.refresh),label:Text(t('Şimdi denetle','Check now'))),
          if(Platform.isAndroid&&available)FilledButton(onPressed:downloading||checking?null:install,child:Text(t('Güncelle','Update'))),
          if(Platform.isIOS)...[
            Text(t('Kaynağı bir kez ekle. Yeni sürümü SideStore’da imzalayıp yükle.','Add the source once. Sign and install updates in SideStore.')),
            FilledButton(onPressed:()async{
              try{if(await alerts.channel.invokeMethod<bool>('source')==true)return;}catch(_){}
              status=t('Kaynağı kopyalayıp SideStore’a ekle.','Copy the source into SideStore.');refresh();
            },child:Text(t('SideStore’da aç','Open in SideStore'))),
            TextButton(onPressed:()async{await Clipboard.setData(const ClipboardData(text:sourceUrl));status=t('Kaynak kopyalandı','Source copied');refresh();},child:Text(t('Kaynağı kopyala','Copy source'))),
          ],
          const SizedBox(height:12),
          Text(t('Yenilikler ve sürüm geçmişi','Release history'),style:Theme.of(ctx).textTheme.titleLarge),
          for(final item in history)ListTile(contentPadding:EdgeInsets.zero,title:Text('v'+item['version']),subtitle:Text(item[widget.en?'en':'tr'])),
          if(current==null)Text(t('0.4.0 · GitHub güncellemeleri ve SideStore desteği','0.4.0 · GitHub updates and SideStore support')),
        ])));
      }));
  }

  @override
  Widget build(BuildContext context)=>IconButton(
    tooltip:t('Güncellemeler','Updates'),onPressed:open,
    icon:Badge(isLabelVisible:available,child:const Icon(Icons.system_update_alt)));
}
