import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import 'api_client.dart';

class Cached {
  Cached(this.data, {required this.fromCache, this.savedAt});
  final dynamic data;
  final bool fromCache;
  final String? savedAt;
}

/// Read-through cache for offline use, plus a queue of incident notes written while offline.
class OfflineCache {
  OfflineCache(this.api);
  final ApiClient api;

  Future<Cached> fetch(String path) async {
    final prefs = await SharedPreferences.getInstance();
    try {
      final data = await api.get(path);
      await prefs.setString('cache:$path', jsonEncode({'at': DateTime.now().toIso8601String(), 'data': data}));
      return Cached(data, fromCache: false);
    } on OfflineException {
      final stored = prefs.getString('cache:$path');
      if (stored == null) rethrow;
      final decoded = jsonDecode(stored) as Map<String, dynamic>;
      return Cached(decoded['data'], fromCache: true, savedAt: decoded['at'] as String);
    }
  }

  Future<void> queueNote(int incidentId, String text) async {
    final prefs = await SharedPreferences.getInstance();
    final queue = prefs.getStringList('pending_notes') ?? [];
    queue.add(jsonEncode({'id': incidentId, 'text': text}));
    await prefs.setStringList('pending_notes', queue);
  }

  /// Send queued notes. Returns how many were delivered.
  Future<int> sync() async {
    final prefs = await SharedPreferences.getInstance();
    final queue = prefs.getStringList('pending_notes') ?? [];
    var sent = 0;
    while (queue.isNotEmpty) {
      final note = jsonDecode(queue.first) as Map<String, dynamic>;
      try {
        await api.post('/incidents/${note['id']}/notes', {'text': note['text']});
        sent++;
      } on OfflineException {
        break;
      } on ApiException {
        // The server refused it (for example the incident was closed): drop it.
      }
      queue.removeAt(0);
      await prefs.setStringList('pending_notes', queue);
    }
    return sent;
  }

  Future<void> clear() async => (await SharedPreferences.getInstance()).clear();
}
