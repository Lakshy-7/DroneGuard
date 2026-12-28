import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';

import 'api_client.dart';

/// Firebase Cloud Messaging, active only when the platform Firebase files are configured.
class PushService {
  String status = 'Demo mode: in-app notifications only (Firebase not configured)';

  Future<void> register(ApiClient api) async {
    try {
      await Firebase.initializeApp();
      await FirebaseMessaging.instance.requestPermission();
      final token = await FirebaseMessaging.instance.getToken();
      if (token == null) return;
      await api.post('/notifications/device-token', {'token': token});
      status = 'Firebase token registered (delivery not verified)';
    } catch (e) {
      debugPrint('Push unavailable: $e');
    }
  }
}
