import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/services.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'link.dart';

const vault = FlutterSecureStorage();
const slot = 'pcguardian.push.2';
final local = FlutterLocalNotificationsPlugin();
const channel = MethodChannel('pcguardian/actions');
final outcomes = StreamController<String>.broadcast();
bool ready = false;
Future<void> androidInit({bool main = false}) async {
  await local.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@mipmap/ic_launcher'),
    ),
    onDidReceiveNotificationResponse: main ? handleLocal : null,
  );
}

void handleLocal(NotificationResponse r) {
  if (r.payload != null && r.actionId != null) {
    unawaited(act(r.actionId!, jsonDecode(r.payload!)));
  }
}

Future<void> act(String op, Data msg) async {
  if (!['approve', 'reject'].contains(op) || msg['kind'] != 'ask') return;
  try {
    final row = jsonDecode(await vault.read(key: slot) ?? 'null');
    if (row == null) throw const FormatException();
    final d = Device(row['ip'], row['code'], row['pw']);
    final req = decision(msg, op);
    final r = await d.request(action: req['action'], minutes: req['minutes']);
    outcomes.add(r['stale'] == true ? 'stale' : 'ok');
  } catch (_) {
    outcomes.add('failed');
  }
}

Data decision(Data m, String op) {
  final id = m['id'];
  final n = int.tryParse(m['minutes'].toString()) ?? 0;
  if (!['approve', 'reject'].contains(op) ||
      !['true', 'false'].contains(m['game']) ||
      id is! String ||
      !RegExp('^[0-9a-f]{32}\$').hasMatch(id) ||
      n < 1 ||
      n > 1440) {
    throw const FormatException();
  }
  return {
    'action': operation(m['game'] == 'true', op, {'request_id': id}),
    'minutes': n,
  };
}

@pragma('vm:entry-point')
Future<void> background(RemoteMessage message) async {
  if (!Platform.isAndroid) return;
  await androidInit();
  await display(message);
}

Future<void> display(RemoteMessage message) async {
  final m = message.data;
  if (!['ask', 'done','activity'].contains(m['kind'])) return;
  final ask = m['kind'] == 'ask';
  await local.show(
    id: m['kind']=='activity'?3:m['game'] == 'true' ? 2 : 1,
    title: m['title'],
    body: m['body'],
    payload: jsonEncode(m),
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        'requests',
        'PC Guardian',
        importance: Importance.high,
        priority: Priority.high,
        visibility: NotificationVisibility.private,
        actions: ask
            ? const [
                AndroidNotificationAction(
                  'approve',
                  'Kabul et',
                  showsUserInterface: true,
                ),
                AndroidNotificationAction(
                  'reject',
                  'Reddet',
                  showsUserInterface: true,
                ),
              ]
            : null,
      ),
    ),
  );
}

Future<void> setupAlerts() async {
  if (!Platform.isIOS && !Platform.isAndroid) return;
  try {
    if(Platform.isAndroid){
      final Data options=jsonDecode(await rootBundle.loadString('mobile-config.json'));
      if(options.isEmpty){await Firebase.initializeApp();}else{
      await Firebase.initializeApp(options:FirebaseOptions(apiKey:options['apiKey'],appId:options['appId'],messagingSenderId:options['messagingSenderId'],projectId:options['projectId']));
      }
    }else{await Firebase.initializeApp();}
    if (Platform.isAndroid) {
      FirebaseMessaging.onBackgroundMessage(background);
      await androidInit(main: true);
      final launch = await local.getNotificationAppLaunchDetails();
      if (launch?.didNotificationLaunchApp == true &&
          launch?.notificationResponse != null) {
        handleLocal(launch!.notificationResponse!);
      }
      FirebaseMessaging.onMessage.listen(display);
    } else {
      await FirebaseMessaging.instance
          .setForegroundNotificationPresentationOptions(
            alert: true,
            sound: true,
          );
      channel.setMethodCallHandler((call) async {
        if (call.method == 'decision') {
          final m = Data.from(call.arguments);
          await act(m['op'], m);
        }
      });
      final waiting = await channel.invokeMapMethod<String, dynamic>('ready');
      if (waiting != null) {
        unawaited(act(waiting['op'], waiting));
      }
    }
    ready = true;
    // The Windows sender targets FCM registration tokens, not FIDs.
    // ignore: deprecated_member_use
    FirebaseMessaging.instance.onTokenRefresh.listen((token) async {
      try {
        final r = jsonDecode(await vault.read(key: slot) ?? 'null');
        if (r != null && r['token'] != token) {
          await subscribe(
            Device(r['ip'], r['code'], r['pw']),
            token,
            r['token'],
          );
        }
      } catch (_) {
        outcomes.add('registration');
      }
    });
  } catch (_) {
    ready = false;
  }
}

Future<void> subscribe(Device d, String token, String previous) async {
  await d.request(action: 'subscribe', token: token, previous: previous);
  await vault.write(key: slot, value: jsonEncode(d.subscription(token)));
}

Future<bool> enabled(Device d) async {
  if (!ready) return false;
  final r = jsonDecode(await vault.read(key: slot) ?? 'null');
  return r != null && r['code'] == d.code;
}

Future<void> waitForApple(
  Future<String?> Function() token,
  Future<String?> Function() failure, {
  int tries = 40,
  Duration interval = const Duration(milliseconds: 500),
}) async {
  for (var i = 0; i < tries; i++) {
    if ((await token())?.isNotEmpty == true) return;
    final error = await failure();
    if (error != null) throw StateError('APNs · $error');
    await Future<void>.delayed(interval);
  }
  if ((await token())?.isNotEmpty != true) throw StateError('APNs timeout');
}

Future<void> toggleAlerts(Device d, bool on) async {
  if (!ready) throw StateError('Firebase');
  final r = jsonDecode(await vault.read(key: slot) ?? 'null');
  if (r != null && r['code'] != d.code) throw StateError('other');
  if (on) {
    final f = FirebaseMessaging.instance;
    final perm = await f.requestPermission();
    if (perm.authorizationStatus != AuthorizationStatus.authorized) {
      throw StateError('permission');
    }
    if (Platform.isIOS) {
      final bundle = await channel.invokeMethod<String>('registerAPNs');
      if (bundle != 'com.pcguardian.guardianMobile') {
        throw StateError('Bundle ID · $bundle ≠ com.pcguardian.guardianMobile');
      }
      await waitForApple(
        f.getAPNSToken,
        () => channel.invokeMethod<String>('apnsFailure'),
      );
    }
    // ignore: deprecated_member_use
    final token = await f.getToken();
    if (token == null) throw StateError('token');
    await subscribe(d, token, r?['token'] ?? '');
  } else if (r != null) {
    await d.request(action: 'unsubscribe', token: r['token']);
    await vault.delete(key: slot);
  }
}
