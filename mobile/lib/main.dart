import 'dart:math' as math;
import 'dart:async';
import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import 'link.dart';
import 'controls.dart';
import 'updates.dart';
import 'alerts.dart' as alerts;

const mint = Color(0xff65edc7),
    violet = Color(0xffbbabff),
    surface = Color(0xff151f32);
void main() => runApp(
  MaterialApp(
    debugShowCheckedModeBanner: false,
    title: 'PC Guardian',
    theme: ThemeData.dark().copyWith(
      scaffoldBackgroundColor: const Color(0xff090f1e),
      colorScheme: ColorScheme.fromSeed(
        seedColor: mint,
        brightness: Brightness.dark,
      ).copyWith(primary: mint, surface: surface),
      inputDecorationTheme: const InputDecorationTheme(
        filled: true,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.all(Radius.circular(16)),
        ),
      ),
    ),
    home: const Panel(),
  ),
);

class Panel extends StatefulWidget {
  final Device Function(String, String, String) factory;
  const Panel({super.key, this.factory = Device.new});
  @override
  State<Panel> createState() => _PanelState();
}

class _PanelState extends State<Panel> with WidgetsBindingObserver {
  final ip = TextEditingController(),
      pin = TextEditingController(),
      password = TextEditingController();
  Device? device;
  Data? data;
  String error = '';
  bool busy = false, game = false, en = false, active = true, offline = false;
  String version = '';
  bool snow = true, toolsOpen=false;
  DateTime? seen;
  int style=0;
  Future<void> controls()async{
    toolsOpen=true;
    final Data? result=await Navigator.push<Data>(context,MaterialPageRoute(builder:(_)=>Controls(data!,en)));
    toolsOpen=false;
    if(mounted&&result!=null){await sync(op:result['op'],reply:result['reply']);}
  }
  Future<void> resetBudget(Data b)async{
    final prefix=game?'game_':'';
    final op=await showDialog<String>(context:context,builder:(c)=>AlertDialog(title:Text(category(game)),content:Text(t('Yenileme bugünkü ekleri ve kesintileri temizler. Geçmiş korunur.','Refill clears adjustments. History is preserved.')),actions:[
      TextButton(onPressed:()=>Navigator.pop(c),child:Text(t('Vazgeç','Cancel'))),
      TextButton(onPressed:()=>Navigator.pop(c,'exhaust'),child:Text(t('Kalanı 0 yap','Set to zero'))),
      FilledButton(onPressed:()=>Navigator.pop(c,'refill'),child:Text(t('Hakkı yenile','Refill')))]));
    if(mounted&&op!=null&&!busy){await sync(op:prefix+op+':'+b['day'],minutes:1);}
  }

  Timer? timer;
  StreamSubscription<String>? notifications;
  bool subscribed = false;
  Future<void> enableAlerts(bool on) async {
    if (busy || device == null) return;
    setState(() => busy = true);
    try {
      await alerts.toggleAlerts(device!, on);
      subscribed = on;
    } catch (e) {
      if (mounted) {
        final message = e is StateError ? e.message : 'FCM / PC Guardian 3.0.1';
        final hint = message.startsWith('Bundle ID')
            ? t(
                'İmzalama sırasında uygulama kimliği değişmiş. Firebase ile aynı kimliği kullan.',
                'Sign with the same bundle ID as Firebase.',
              )
            : message == 'APNs timeout'
            ? t(
                'Apple kaydı 20 saniyede tamamlanmadı. İnternet bağlantısını kontrol edip yeniden dene.',
                'No APNs token after 20 seconds. Check connectivity and retry.',
              )
            : message.startsWith('APNs')
            ? t(
                'Apple Developer profilinde Push Notifications ve imzada aps-environment yetkisini kontrol et.',
                'Check Push Notifications in your provisioning profile and aps-environment in the app signature.',
              )
            : '';
        await showDialog<void>(
          context: context,
          builder: (ctx) => AlertDialog(
            scrollable: true,
            title: Text(
              t('Bildirim ayarı kaydedilemedi', 'Notification setup failed'),
            ),
            content: SelectableText(
              [message, hint].where((s) => s.isNotEmpty).join('\n\n'),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(ctx),
                child: Text(t('Tamam', 'OK')),
              ),
            ],
          ),
        );
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  String t(String tr, String eng) => en ? eng : tr;
  @override
  void initState() {
    super.initState();
    rootBundle.loadString('pubspec.yaml').then((manifest) {
      final value = RegExp(
        r'^version:\s*([^+\s]+)',
        multiLine: true,
      ).firstMatch(manifest)?.group(1);
      if (mounted && value != null) setState(() => version = 'v$value');
    });
    notifications = alerts.outcomes.stream.listen((s) {
      if (!mounted) return;
      final note = s == 'ok'
          ? t('Yanıt gönderildi', 'Decision sent')
          : s == 'stale'
          ? t(
              'Talep zaten yanıtlandı veya değişti',
              'Already answered or changed',
            )
          : t(
              'İşlem doğrulanamadı. Bağlantıyı ve süreyi kontrol et.',
              'Check the connection and balance.',
            );
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(note)));
      if (device != null && !busy) {
        sync();
      }
    });
    unawaited(alerts.setupAlerts());
    WidgetsBinding.instance.addObserver(this);
    timer = Timer.periodic(const Duration(seconds: 5), (_) {
      if (active && !toolsOpen && data != null && !busy) {
        sync();
      }
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    setState(() => active = state == AppLifecycleState.resumed);
    if (active && !toolsOpen && data != null && !busy) {
      sync();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    timer?.cancel();
    notifications?.cancel();
    for (final c in [ip, pin, password]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> sync({
    String op = 'status',
    int minutes = 0,
    String reply = '',
  }) async {
    if (busy || device == null) return;
    setState(() => busy = true);
    try {
      final next = await device!.request(
        action: op,
        minutes: minutes,
        reply: reply,
      );
      if (!mounted) return;
      if (data == null) {
        subscribed = await alerts.enabled(device!).catchError((_) => false);
      }
      if (!mounted) return;
      password.clear();
      data = next;
      seen=DateTime.now();
      offline = false;
      error = '';
      if (op != 'status') {
        final stale = next['stale'] == true || next['day_changed'] == true;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              stale
                  ? t(
                      'Talep veya gün değişti. İşlem uygulanmadı.',
                      'Request or date changed. No change made.',
                    )
                  : t('İşlem tamamlandı', 'Change applied'),
            ),
          ),
        );
      }
    } catch (e) {
      if (!mounted) return;
      offline = true;
      if (data == null) {
        device = null;
      }
      error = op != 'status'
          ? t(
              'Sonuç doğrulanamadı. Tekrar denemeden önce süreyi kontrol et.',
              'Result unknown. Check the balance before trying again.',
            )
          : e is HandshakeException
          ? t('Cihaz kodunu kontrol et.', 'Check the device code.')
          : e is HttpException
          ? t(
              'İstek reddedildi. Şifreyi kontrol et.',
              'Request denied. Check password.',
            )
          : t(
              'Bağlanılamadı. Yerel ağı ve IP adresini kontrol et.',
              'Check the local network and IP address.',
            );
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  void connect() {
    final host = ip.text.trim(), code = pin.text.trim().toLowerCase();
    if (!localIP(host) ||
        !RegExp(r'^[0-9a-f]{32}$').hasMatch(code) ||
        password.text.isEmpty) {
      setState(
        () => error = t(
          'Yerel IPv4 adresi, 32 karakterlik cihaz kodu ve şifre gerekiyor.',
          'Enter a private IPv4 address, 32-character code and password.',
        ),
      );
      return;
    }
    device = widget.factory(host, code, password.text);
    sync();
  }

  Widget card(List<Widget> children) => Material(
    color: const Color(0xed151f32),
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(24),
      side: const BorderSide(color: Color(0x385bdac4)),
    ),
    child: Padding(
      padding: const EdgeInsets.all(20),

      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        spacing: 14,
        children: children,
      ),
    ),
  );
  Widget title(String text) => Text(
    text,
    style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 21),
  );
  Widget field(
    TextEditingController c,
    String label,
    IconData icon, {
    bool secret = false,
  }) => TextField(
    controller: c,
    obscureText: secret,
    autocorrect: false,
    enableSuggestions: false,
    enabled: !busy,
    onSubmitted: secret ? (_) => connect() : null,
    decoration: InputDecoration(labelText: label, prefixIcon: Icon(icon)),
  );
  Widget login() => card([
    const Align(
      alignment: Alignment.centerLeft,
      child: Icon(Icons.devices_rounded, size: 48, color: mint),
    ),
    title(t('Bilgisayara bağlan', 'Connect to PC')),
    Text(
      t(
        'Evde yerel IP, mobil veride bilgisayarın Tailscale IP adresini kullan. Cihaz kodunu Uzaktan yönetim ekranından al.',
        'Use the local IP at home or the PC’s Tailscale IP on mobile data. Enter the code from Remote management.',
      ),
    ),
    field(
      ip,
      t('Yerel IP / Tailscale', 'Local IP / Tailscale'),
      Icons.wifi_rounded,
    ),
    field(pin, t('Cihaz kodu', 'Device code'), Icons.fingerprint_rounded),
    field(
      password,
      t('Yönetici şifresi', 'Admin password'),
      Icons.lock_outline,
      secret: true,
    ),
    FilledButton.icon(
      onPressed: busy ? null : connect,
      icon: const Icon(Icons.arrow_forward),
      label: Text(t('Bağlan', 'Connect')),
    ),
    Text(
      t(
        'Bildirimleri açarsan giriş bilgileri cihazda güvenli depoya kaydedilir.',
        'Enabling alerts stores login details in secure storage.',
      ),
      textAlign: TextAlign.center,
      style: const TextStyle(color: Colors.white60),
    ),
  ]);
  String category(bool g) =>
      g ? t('Oyun', 'Gaming') : t('Normal kullanım', 'Everyday');
  Future<void> edit(String action, String label, Data b) async {
    final g = game, decision = action == 'approve' || action == 'reject';
    var value = decision
        ? ''
        : action == 'limit'
        ? b['base'].toString()
        : '15';
    final result = await showDialog<String>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, redraw) {
          final n = int.tryParse(value) ?? 0;
          return AlertDialog(
            scrollable: true,
            title: Text('${category(g)} · $label'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (decision)
                  Text(
                    '${b["requested"]} ${t("dk", "min")} · ${b["reason"] ?? ""}',
                  ),
                if (!decision && action == 'add' && b['requested'] > 0)
                  Text(
                    t(
                      'Mevcut talep kapanacak.',
                      'This will clear the pending request.',
                    ),
                  ),
                const SizedBox(height: 12),
                TextFormField(
                  initialValue: value,
                  maxLength: decision ? 160 : 4,
                  keyboardType: decision
                      ? TextInputType.text
                      : TextInputType.number,
                  inputFormatters: decision
                      ? []
                      : [FilteringTextInputFormatter.digitsOnly],
                  decoration: InputDecoration(
                    labelText: decision
                        ? t('Mesaj (isteğe bağlı)', 'Optional message')
                        : t('Dakika (1–1440)', 'Minutes (1–1440)'),
                  ),
                  onChanged: (s) => redraw(() => value = s),
                ),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(ctx),
                child: Text(t('Vazgeç', 'Cancel')),
              ),
              FilledButton(
                onPressed: decision || (n >= 1 && n <= 1440)
                    ? () => Navigator.pop(ctx, value)
                    : null,
                child: Text(label),
              ),
            ],
          );
        },
      ),
    );
    if (result == null || !mounted || data == null) return;
    final fresh = g ? data!['game'] : data;
    if (busy ||
        offline ||
        fresh['day'] != b['day'] ||
        fresh['request_id'] != b['request_id']) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            t(
              'Bilgiler yenileniyor. Tekrar kontrol et.',
              'Refresh and check again.',
            ),
          ),
        ),
      );
      return;
    }
    await sync(
      op: operation(g, action, b),
      minutes: decision ? b['requested'] : int.parse(result),
      reply: decision ? result : '',
    );
  }

  List<Widget> dashboard(Data d) {
    final Data b = game ? d['game'] : d;
    final accent = game ? violet : mint;
    final int left = b['remaining'], used = b['used'];
    Widget button(String op, String name, IconData icon) => OutlinedButton.icon(
      onPressed: busy || offline ? null : () => edit(op, name, b),
      icon: Icon(icon),
      label: Text(name),
    );
    String tab(bool g) =>
        category(g) + (((g ? d['game'] : d)['requested'] ?? 0) > 0 ? ' •' : '');
    return [
      Row(
        children: [
          Icon(
            offline ? Icons.cloud_off : Icons.wifi,
            color: offline ? Colors.orange : mint,
          ),
          const SizedBox(width: 8),
          Expanded(child: Text('${device!.host} · ${d["day"]}')),
          IconButton(
            tooltip: t('Yenile', 'Refresh'),
            onPressed: busy ? null : () => sync(),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      card([
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          value: subscribed,
          onChanged: busy || offline ? null : enableAlerts,
          title: Text(t('Telefon bildirimleri', 'Phone alerts')),
          subtitle: Text(
            t(
              'Bildirimden yanıt için giriş bilgileri bu telefonda saklanır. Bağlantıyı kesmek bildirimleri kapatmaz.',
              'Credentials are saved on this phone to answer alerts. Disconnecting keeps alerts enabled.',
            ),
          ),
        ),
      ]),
      SegmentedButton<bool>(
        showSelectedIcon: false,
        segments: [
          ButtonSegment(value: false, label: Text(tab(false))),
          ButtonSegment(value: true, label: Text(tab(true))),
        ],
        selected: {game},
        onSelectionChanged: (s) => setState(() => game = s.first),
      ),
      card([
        Text(
          offline
              ? t('Son bilinen süre', 'Last known time')
              : t('KALAN SÜRE', 'TIME LEFT'),
          style: TextStyle(color: accent, letterSpacing: 2),
        ),
        FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(
            clock(left),
            style: TextStyle(
              color: accent,
              fontSize: 52,
              fontWeight: FontWeight.bold,
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ),
        TweenAnimationBuilder<double>(
          tween: Tween(
            begin: 0,
            end: left / (left + used == 0 ? 1 : left + used),
          ),
          duration: const Duration(milliseconds: 420),
          curve: Curves.easeOutCubic,
          builder: (context, v, _) => LinearProgressIndicator(
            value: v,
            minHeight: 8,
            borderRadius: BorderRadius.circular(5),
            color: accent,
          ),
        ),
        Text(
          '${t("Kullanılan", "Used")}  ${clock(used)}\n${t("Günlük limit", "Daily limit")}  ${b["base"]} ${t("dk", "min")}',
        ),
        if ((b['grace'] ?? 0) > 0)
          Text('${t("Kaydetme süresi", "Grace period")}  ${clock(b["grace"])}'),
        Wrap(
          spacing: 8,
          children: [
            button('add', t('Ekle', 'Add'), Icons.add),
            button('subtract', t('Düş', 'Deduct'), Icons.remove),
            button(
              'limit',
              t('Günlük limiti değiştir', 'Edit daily limit'),
              Icons.tune,
            ),
          ],
        ),
      ]),
      if(d['plus']!=null)card([
        Text([offline?t('Çevrimdışı','Offline'):t('Bağlı','Online'),'v'+d['plus']['version'],d['plus']['game']??'—'].join(' · ')),
        Text(t('Son bağlantı','Last seen')+' · '+seen.toString().split('.').first),
        Wrap(spacing:8,children:[
        FilledButton(onPressed:busy||offline?null:controls,child:Text(t('Araçlar','Tools'))),
        if(d['plus']['canReset']==true)OutlinedButton(onPressed:busy||offline?null:()=>resetBudget(b),child:Text(t('Süreyi sıfırla','Reset time')))]),
        Text(t('Oyun ödülü · dk','Gaming reward · min')),
        Wrap(children:[for(final n in [10,15,30,60])TextButton(onPressed:busy||offline?null:()=>sync(op:'game_add',minutes:n),child:Text('+'+n.toString()))]),
        TextButton(onPressed:()=>setState(()=>style=(style+1)%3),child:Text(t('Temayı değiştir','Change theme'))),
      ]),
      if (b['requested'] > 0)
        card([
          title(
            '${t("Ek süre talebi", "Request")} · ${b["requested"]} ${t("dk", "min")}',
          ),
          Text(b['reason'] ?? ''),
          Wrap(
            spacing: 8,
            children: [
              button('approve', t('Kabul et', 'Accept'), Icons.check),
              button('reject', t('Reddet', 'Decline'), Icons.close),
            ],
          ),
        ]),
      card([
        ExpansionTile(
          tilePadding: EdgeInsets.zero,
          title: Text(t('Kullanım geçmişi', 'Usage history')),
          children: [
            for (final row in d['history'])
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(row[0]),
                subtitle: Text(
                  '${category(false)}  ${clock(row[1])}\n${category(true)}  ${clock(row[2])}',
                ),
              ),
          ],
        ),
      ]),
      TextButton.icon(
        onPressed: busy
            ? null
            : () => setState(() {
                device = null;
                data = null;
                error = '';
                game = false;
                offline = false;
                pin.clear();
                ip.clear();
              }),
        icon: const Icon(Icons.logout),
        label: Text(t('Bağlantıyı kes', 'Disconnect')),
      ),
    ];
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: Stack(
      fit: StackFit.expand,
      children: [
        DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [const [Color(0xff123038), Color(0xff090f1e), Color(0xff211c3b)],const [Color(0xff38234b),Color(0xff110c22)],const [Color(0xff103455),Color(0xff060e20)]][style],
            ),
          ),
        ),
        if (active && snow && !MediaQuery.disableAnimationsOf(context))
          const Snow(),
        SafeArea(
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 560),
              child: TweenAnimationBuilder<double>(
                key: ValueKey(data == null),
                tween: Tween(begin: 0, end: 1),
                duration: Duration(
                  milliseconds: MediaQuery.disableAnimationsOf(context)
                      ? 0
                      : 420,
                ),
                curve: Curves.easeOutCubic,
                builder: (context, v, child) => Transform.translate(
                  offset: Offset(0, 18 * (1 - v)),
                  child: Opacity(opacity: v, child: child),
                ),
                child: ListView(
                  padding: const EdgeInsets.all(18),
                  children: [
                    Row(
                      children: [
                        const Icon(
                          Icons.verified_user_outlined,
                          color: mint,
                          size: 32,
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              FittedBox(
                                fit: BoxFit.scaleDown,
                                child: title('PC Guardian'),
                              ),
                              Text(
                                version,
                                style: const TextStyle(
                                  color: mint,
                                  fontSize: 13,
                                  letterSpacing: 1.4,
                                ),
                              ),
                            ],
                          ),
                        ),
                        if(version.isNotEmpty) UpdateButton(version.substring(1),en),
                        IconButton(
                          tooltip: t('Kar efekti', 'Snow'),
                          onPressed: () => setState(() => snow = !snow),
                          icon: Icon(
                            Icons.ac_unit,
                            color: snow ? mint : Colors.white38,
                          ),
                        ),
                        TextButton(
                          onPressed: () => setState(() => en = !en),
                          child: Text(en ? 'TR' : 'EN'),
                        ),
                      ],
                    ),
                    SizedBox(
                      height: 16,
                      child: busy
                          ? const Center(
                              child: LinearProgressIndicator(minHeight: 2),
                            )
                          : null,
                    ),
                    if (error.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: Text(
                          error,
                          style: const TextStyle(color: Colors.orangeAccent),
                        ),
                      ),
                    for (final child
                        in data == null ? [login()] : dashboard(data!))
                      Padding(
                        padding: const EdgeInsets.only(bottom: 14),
                        child: child,
                      ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ],
    ),
  );
}

class Snow extends StatefulWidget {
  const Snow({super.key});
  @override
  State<Snow> createState() => _SnowState();
}

class _SnowState extends State<Snow> with SingleTickerProviderStateMixin {
  late final AnimationController motion = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 60),
  )..repeat();
  @override
  void dispose() {
    motion.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => IgnorePointer(
    child: RepaintBoundary(child: CustomPaint(painter: Flakes(motion))),
  );
}

class Flakes extends CustomPainter {
  final Animation<double> time;
  Flakes(this.time) : super(repaint: time);
  @override
  void paint(Canvas canvas, Size size) {
    final brush = Paint();
    for (int i = 0; i < 44; i++) {
      final z = i % 3;
      final f = (i * 0.381966 + time.value * (3 + z)) % 1;
      brush.color = const [
        Color(0x667bffdf),
        Color(0x88bbabff),
        Color(0x99ffffff),
      ][z];
      canvas.drawCircle(
        Offset(
          ((i * .75487766) % 1) * size.width + 12 * math.sin(6.283185 * f + i),
          (size.height + 12) * f - 6,
        ),
        1 + z * .55,
        brush,
      );
    }
  }

  @override
  bool shouldRepaint(Flakes old) => old.time != time;
}
