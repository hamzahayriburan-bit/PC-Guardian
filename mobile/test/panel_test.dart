import 'dart:convert';

import 'package:guardian_mobile/alerts.dart' as alerts;

import 'package:flutter_test/flutter_test.dart';
import 'package:guardian_mobile/link.dart';
import 'package:guardian_mobile/main.dart' as app;
import 'package:material_ui/material_ui.dart';

void main() {
  test('APNs delayed token, timeout and native rejection', () async {
    int steps = 0;
    await alerts.waitForApple(
      () async => ++steps == 3 ? 'token' : null,
      () async => null,
      tries: 3,
      interval: Duration.zero,
    );
    await expectLater(
      alerts.waitForApple(
        () async => null,
        () async => 'aps-environment',
        interval: Duration.zero,
      ),
      throwsA(
        isA<StateError>().having(
          (e) => e.message,
          'detail',
          contains('aps-environment'),
        ),
      ),
    );
    await expectLater(
      alerts.waitForApple(
        () async => null,
        () async => null,
        tries: 1,
        interval: Duration.zero,
      ),
      throwsA(
        isA<StateError>().having((e) => e.message, 'timeout', 'APNs timeout'),
      ),
    );
  });
  test('Notification decisions are restricted to a specific request', () {
    final m = {'game': 'true', 'id': 'a' * 32, 'minutes': '15'};
    expect(alerts.decision(m, 'approve')['action'], 'game_approve:${m["id"]}');
    expect(alerts.decision({...m, 'game': 'false'}, 'reject')['minutes'], 15);
    expect(() => alerts.decision(m, 'add'), throwsFormatException);
    expect(
      () => alerts.decision({...m, 'id': ''}, 'approve'),
      throwsFormatException,
    );
  });
  test('LAN addresses only', () {
    for (final v in [
      '100.64.0.1',
      '100.127.255.254',
      '10.0.0.1',
      '172.31.0.5',
      '192.168.1.2',
    ]) {
      expect(localIP(v), true);
    }
    for (final v in [
      '172.32.0.2',
      '100.63.255.255',
      '100.128.0.0',
      '8.8.8.8',
      '::1',
      'localhost',
      '127.0.0.1',
    ]) {
      expect(localIP(v), false);
    }
  });
  test('Budget and request routing', () {
    final b = {'request_id': 'abc', 'day': '2026-12-26'};
    expect(operation(true, 'approve', b), 'game_approve:abc');
    expect(operation(false, 'reject', b), 'reject:abc');
    expect(operation(false, 'subtract', b), 'subtract:2026-12-26');
    expect(operation(true, 'limit', b), 'game_limit');
    expect(clock(7385), '02:03:05');
  });
  test('Bounded, fragmented UTF8 JSON', () async {
    final parts = utf8.encode('{"reason":"çalışma"}\n').map((x) => [x]);
    expect((await readReply(Stream.fromIterable(parts)))['reason'], 'çalışma');
    await expectLater(
      readReply(Stream.value(List.filled(16385, 32))),
      throwsFormatException,
    );
  });
  testWidgets('Login checks input and changes language', (tester) async {
    app.main();
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    await tester.tap(find.byIcon(Icons.ac_unit));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Bağlan'));
    await tester.pump();
    expect(find.textContaining('IPv4'), findsOneWidget);
    await tester.tap(find.text('EN'));
    await tester.pumpAndSettle();
    expect(find.text('Connect'), findsOneWidget);
    await tester.pumpWidget(const SizedBox());
  });
  testWidgets('Switch budgets and approve a request with a message', (
    tester,
  ) async {
    final pc = TestPC();
    await tester.pumpWidget(
      MaterialApp(home: app.Panel(factory: (a, b, c) => pc)),
    );
    await tester.pump(const Duration(milliseconds: 500));
    await tester.tap(find.byIcon(Icons.ac_unit));
    await tester.pumpAndSettle();
    for (final (i, value) in [
      '192.168.0.1',
      'a' * 32,
      'test-password',
    ].indexed) {
      await tester.enterText(find.byType(TextField).at(i), value);
    }
    await tester.ensureVisible(find.text('Bağlan'));
    await tester.tap(find.text('Bağlan'));
    await tester.pumpAndSettle();
    expect(find.text('01:00:00'), findsOneWidget);
    await tester.tap(find.text('Oyun •'));
    await tester.pumpAndSettle();
    expect(find.text('00:10:00'), findsOneWidget);
    await tester.scrollUntilVisible(
      find.text('Kabul et'),
      150,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.ensureVisible(find.text('Kabul et'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Kabul et'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextFormField), 'Tamam');
    await tester.tap(find.text('Kabul et').last);
    await tester.pumpAndSettle();
    expect(pc.last, 'game_approve:abc 15 Tamam');
    await tester.pumpWidget(const SizedBox());
  });
}

class TestPC extends Device {
  TestPC() : super('192.168.0.1', 'a' * 32, 'test');
  String last = '';
  @override
  Future<Data> request({
    String token = '',
    String previous = '',
    String action = 'status',
    int minutes = 0,
    String reply = '',
  }) async {
    last = '$action $minutes $reply';
    final b = {
      'base': 60,
      'used': 0,
      'remaining': 3600,
      'day': '2026-12-26',
      'requested': 0,
    };
    return {
      ...b,
      'history': [],
      'game': {
        ...b,
        'remaining': 600,
        'requested': 15,
        'request_id': 'abc',
        'reason': 'Test',
      },
    };
  }
}
