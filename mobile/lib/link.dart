import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

typedef Data = Map<String, dynamic>;
bool localIP(String value) {
  final ip = InternetAddress.tryParse(value);
  if (ip == null || ip.type != InternetAddressType.IPv4) return false;
  final b = ip.rawAddress;
  return (b[0] == 100 && b[1] >= 64 && b[1] <= 127) ||
      b[0] == 10 ||
      b[0] == 192 && b[1] == 168 ||
      b[0] == 172 && b[1] >= 16 && b[1] <= 31;
}

String fingerprint(X509Certificate cert) =>
    sha256.convert(cert.der).toString().substring(0, 32);

class Device {
  final String host, code, _password;
  Device(this.host, this.code, this._password);
  Data subscription(String token) => {
    'ip': host,
    'code': code,
    'pw': _password,
    'token': token,
  };
  Future<Data> request({
    String token = '',
    String previous = '',
    String action = 'status',
    int minutes = 0,
    String reply = '',
  }) async {
    if (!localIP(host) || !RegExp(r'^[a-f0-9]{32}$').hasMatch(code)) {
      throw const FormatException();
    }
    const timeout = Duration(seconds: 5);
    final socket = await SecureSocket.connect(
      InternetAddress(host),
      47836,
      context: SecurityContext(withTrustedRoots: false),
      onBadCertificate: (c) => fingerprint(c) == code,
      timeout: timeout,
    );
    try {
      final cert = socket.peerCertificate;
      if (cert == null || fingerprint(cert) != code) {
        throw const HandshakeException();
      }
      socket.add(
        utf8.encode(
          '${jsonEncode({if (token.isNotEmpty) 'token': token, if (previous.isNotEmpty) 'previous': previous, 'password': _password, 'action': action, 'minutes': minutes, 'reply': reply})}\n',
        ),
      );
      await socket.flush().timeout(timeout);
      final result = await readReply(socket).timeout(timeout);
      if (result['error'] != null) throw const HttpException('Rejected');
      if (token.isNotEmpty && result['registered'] == true) return result;
      if (result['remaining'] is! int ||
          result['game'] is! Data ||
          result['game']['remaining'] is! int ||
          result['history'] is! List) {
        throw const FormatException();
      }
      return result;
    } finally {
      socket.destroy();
    }
  }
}

Future<Data> readReply(Stream<List<int>> input) async {
  final bytes = <int>[];
  await for (final part in input) {
    for (final byte in part) {
      if (byte == 10) {
        final obj = jsonDecode(utf8.decode(bytes));
        if (obj is Data) return obj;
        throw const FormatException();
      }
      if (bytes.length >= 16384) throw const FormatException();
      bytes.add(byte);
    }
  }
  throw const FormatException();
}

String operation(bool game, String action, Data b) {
  final suffix = switch (action) {
    'approve' || 'reject' => ':${b["request_id"]}',
    'subtract' => ':${b["day"]}',
    _ => '',
  };
  return '${game ? 'game_' : ''}$action$suffix';
}

String clock(int s) => [
  s ~/ 3600,
  s ~/ 60 % 60,
  s % 60,
].map((v) => v.toString().padLeft(2, '0')).join(':');
