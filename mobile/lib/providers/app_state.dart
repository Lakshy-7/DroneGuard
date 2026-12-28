import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../services/api_client.dart';
import '../services/biometric_service.dart';
import '../services/offline_cache.dart';
import '../services/push_service.dart';

class AppState extends ChangeNotifier {
  AppState() {
    cache = OfflineCache(api);
    biometrics = BiometricService(api);
    api.onSessionExpired = () {
      user = null;
      _closeSocket();
      notifyListeners();
    };
  }

  final api = ApiClient();
  final push = PushService();
  late final OfflineCache cache;
  late final BiometricService biometrics;

  Map<String, dynamic>? user;
  bool ready = false;
  String? banner; // latest live alert, shown as an in-app notification
  int alertVersion = 0;
  String? _challenge;
  WebSocketChannel? _socket;
  Timer? _retry;

  bool get isStaff => user?['role'] != 'VIEWER';

  Future<void> start() async {
    await api.restore();
    if (api.accessToken != null) {
      try {
        user = (await cache.fetch('/auth/me')).data as Map<String, dynamic>;
        _afterSignIn();
      } catch (_) {
        await api.clearTokens();
      }
    }
    ready = true;
    notifyListeners();
  }

  /// Returns true when a two-factor code is still required.
  Future<bool> login(String username, String password) async {
    final data = await api.post('/auth/login', {'username': username, 'password': password}) as Map<String, dynamic>;
    if (data['two_factor_required'] == true) {
      _challenge = data['challenge_token'] as String;
      return true;
    }
    await _complete(data);
    return false;
  }

  Future<void> verifyCode(String code) async {
    await _complete(
        await api.post('/auth/login/2fa', {'challenge_token': _challenge, 'code': code}) as Map<String, dynamic>);
  }

  Future<void> biometricLogin() async {
    final data = await biometrics.signIn();
    if (data != null) await _complete(data);
  }

  Future<void> _complete(Map<String, dynamic> data) async {
    await api.saveTokens(data);
    final next = data['user'] as Map<String, dynamic>;
    final previous = await api.storage.read(key: 'cache_owner');
    if (previous != next['username']) {
      await cache.clear(); // never show one user's cached records to another
      await api.storage.write(key: 'cache_owner', value: next['username'] as String);
    }
    user = next;
    _afterSignIn();
    notifyListeners();
  }

  void _afterSignIn() {
    _connect();
    push.register(api).then((_) => notifyListeners());
    cache.sync().catchError((_) => 0);
  }

  void _connect() {
    _closeSocket();
    final channel = WebSocketChannel.connect(api.webSocketUri);
    _socket = channel;
    channel.ready.then((_) {
      channel.sink.add(jsonEncode({'type': 'auth', 'token': api.accessToken}));
      cache.sync().catchError((_) => 0);
    }).catchError((_) {});
    channel.stream.listen((raw) {
      final message = jsonDecode(raw as String) as Map<String, dynamic>;
      if (message['topic'] != 'alerts') return;
      alertVersion++;
      if (message['event'] == 'created') {
        final alert = message['data'] as Map<String, dynamic>;
        final demo = alert['is_simulated'] == true ? 'SIMULATED ' : '';
        banner = '$demo${alert['severity']}: ${alert['description']}';
      }
      notifyListeners();
    }, onDone: _scheduleReconnect, onError: (_) => _scheduleReconnect(), cancelOnError: true);
  }

  void _scheduleReconnect() {
    if (user == null) return;
    _retry?.cancel();
    _retry = Timer(const Duration(seconds: 5), () async {
      try {
        await api.get('/auth/me'); // refreshes an expired access token
      } catch (_) {
        // still offline; the socket attempt below will schedule another retry
      }
      if (user != null) _connect();
    });
  }

  void _closeSocket() {
    _retry?.cancel();
    final old = _socket;
    _socket = null;
    old?.sink.close();
  }

  Future<void> logout() async {
    user = null;
    _closeSocket();
    try {
      await api.post('/auth/logout');
    } catch (_) {
      // offline sign-out still removes local data
    }
    await api.clearTokens();
    await cache.clear();
    notifyListeners();
  }
}
