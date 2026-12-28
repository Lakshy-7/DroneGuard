import 'dart:convert';
import 'dart:math';

import 'package:local_auth/local_auth.dart';

import 'api_client.dart';

/// A random device key is stored in secure storage and released after a fingerprint check.
class BiometricService {
  BiometricService(this.api);
  final ApiClient api;
  final _auth = LocalAuthentication();

  Future<bool> _verify(String reason) async {
    if (!await _auth.isDeviceSupported()) return false;
    return _auth.authenticate(localizedReason: reason);
  }

  Future<bool> isRegistered() async => await api.storage.read(key: 'device_key') != null;

  Future<bool> enable(String username) async {
    if (!await _verify('Enable fingerprint sign-in')) return false;
    final random = Random.secure();
    final key = base64UrlEncode(List.generate(32, (_) => random.nextInt(256)));
    await api.post('/auth/biometric/register', {'device_key': key});
    await api.storage.write(key: 'device_key', value: key);
    await api.storage.write(key: 'device_user', value: username);
    return true;
  }

  Future<Map<String, dynamic>?> signIn() async {
    final key = await api.storage.read(key: 'device_key');
    final user = await api.storage.read(key: 'device_user');
    if (key == null || user == null || !await _verify('Sign in to DroneGuard')) return null;
    return await api.post('/auth/biometric/login', {'username': user, 'device_key': key}) as Map<String, dynamic>;
  }
}
