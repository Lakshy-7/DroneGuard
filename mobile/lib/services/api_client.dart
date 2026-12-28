import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

/// The server could not be reached (as opposed to the server refusing a request).
class OfflineException implements Exception {
  @override
  String toString() => 'Server unreachable';
}

class ApiException implements Exception {
  ApiException(this.status, this.message);
  final int status;
  final String message;
  @override
  String toString() => message;
}

class ApiClient {
  static const defaultUrl = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8000');

  final storage = const FlutterSecureStorage();
  String baseUrl = defaultUrl;
  String? accessToken;
  String? refreshToken;
  Future<bool>? _refreshing;
  void Function()? onSessionExpired;

  Future<void> restore() async {
    baseUrl = await storage.read(key: 'base_url') ?? defaultUrl;
    accessToken = await storage.read(key: 'access');
    refreshToken = await storage.read(key: 'refresh');
  }

  Future<void> saveTokens(Map<String, dynamic> data) async {
    accessToken = data['access_token'] as String;
    refreshToken = data['refresh_token'] as String;
    await storage.write(key: 'access', value: accessToken);
    await storage.write(key: 'refresh', value: refreshToken);
  }

  Future<void> clearTokens() async {
    accessToken = refreshToken = null;
    await storage.delete(key: 'access');
    await storage.delete(key: 'refresh');
  }

  Future<void> setBaseUrl(String url) async {
    baseUrl = url.replaceAll(RegExp(r'/+$'), '');
    await storage.write(key: 'base_url', value: baseUrl);
  }

  Future<http.Response> _send(String method, String path, Object? body) async {
    final request = http.Request(method, Uri.parse('$baseUrl/api$path'));
    if (accessToken != null) request.headers['Authorization'] = 'Bearer $accessToken';
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    try {
      final streamed = await request.send().timeout(const Duration(seconds: 10));
      return await http.Response.fromStream(streamed);
    } on Exception {
      throw OfflineException();
    }
  }

  Future<bool> _refresh() async {
    final response = await _send('POST', '/auth/refresh', {'refresh_token': refreshToken});
    if (response.statusCode != 200) return false;
    await saveTokens(jsonDecode(response.body) as Map<String, dynamic>);
    return true;
  }

  Future<http.Response> _request(String method, String path, [Object? body]) async {
    var response = await _send(method, path, body);
    if (response.statusCode == 401 && refreshToken != null && !path.startsWith('/auth/login')) {
      // Share one refresh: reusing a rotated refresh token revokes the session.
      _refreshing ??= _refresh().whenComplete(() => _refreshing = null);
      if (await _refreshing!) {
        response = await _send(method, path, body);
      } else {
        await clearTokens();
        onSessionExpired?.call();
      }
    }
    if (response.statusCode >= 400) {
      var message = 'Request failed (${response.statusCode})';
      try {
        final detail = (jsonDecode(response.body) as Map)['detail'];
        if (detail is String) message = detail;
      } on FormatException {
        // keep the generic message
      }
      throw ApiException(response.statusCode, message);
    }
    return response;
  }

  Future<dynamic> get(String path) async => jsonDecode((await _request('GET', path)).body);
  Future<dynamic> post(String path, [Object? body]) async => jsonDecode((await _request('POST', path, body)).body);
  Future<dynamic> put(String path, Object body) async => jsonDecode((await _request('PUT', path, body)).body);
  Future<Uint8List> bytes(String path) async => (await _request('GET', path)).bodyBytes;

  Uri get webSocketUri => Uri.parse('${baseUrl.replaceFirst('http', 'ws')}/ws');
}
