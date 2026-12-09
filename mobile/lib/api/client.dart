// HTTP client for the FinSight FastAPI backend.
//
// Signs in with POST /api/auth/token and sends the token as
// `Authorization: Bearer <token>` on every request. The token and the server
// address are kept in the platform's secure storage.

import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'json.dart';
import 'models.dart';

export 'json.dart' show Json;


class ApiException implements Exception {
  ApiException(this.status, this.message);

  /// HTTP status, or 0 when the server could not be reached.
  final int status;
  final String message;

  bool get isUnauthorized => status == 401;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({FlutterSecureStorage? storage, http.Client? httpClient})
      : _storage = storage ?? const FlutterSecureStorage(),
        _http = httpClient ?? http.Client();

  /// Android emulator's address for the host machine's localhost.
  static const defaultServer = 'http://10.0.2.2:8000';
  static const _tokenKey = 'finsight_token';
  static const _serverKey = 'finsight_server';
  static const _timeout = Duration(seconds: 30);

  final FlutterSecureStorage _storage;
  final http.Client _http;

  String server = defaultServer;
  String? _token;

  bool get hasToken => _token != null;

  /// Headers for requests made outside this client (e.g. loading the avatar image).
  Map<String, String> get authHeaders => _token == null ? const {} : {'Authorization': 'Bearer $_token'};

  /// Loads the saved server address and token. Returns true when a token exists.
  Future<bool> restore() async {
    server = await _storage.read(key: _serverKey) ?? defaultServer;
    _token = await _storage.read(key: _tokenKey);
    return _token != null;
  }

  Future<User> signIn(String serverUrl, String email, String password) async {
    server = normalizeServer(serverUrl);
    await _storage.write(key: _serverKey, value: server);
    final body = await _send('POST', '/auth/token', body: {'email': email.trim(), 'password': password}, auth: false);
    final token = body['token'] as String;
    _token = token;
    await _storage.write(key: _tokenKey, value: token);
    return User.fromJson(body['user'] as Json);
  }

  /// Creates the account, then signs in for a bearer token (register itself only sets a web cookie).
  Future<User> register(String serverUrl, String email, String displayName, String password) async {
    server = normalizeServer(serverUrl);
    await _storage.write(key: _serverKey, value: server);
    await _send('POST', '/auth/register',
        body: {'email': email.trim(), 'display_name': displayName.trim(), 'password': password}, auth: false);
    return signIn(server, email, password);
  }

  Future<void> signOut() async {
    _token = null;
    await _storage.delete(key: _tokenKey);
  }

  Future<User> me() async => User.fromJson(await get('/auth/me'));

  Future<Ledger> transactions() async => Ledger.fromJson(await get('/transactions'));

  // ---------------------------------------------------------------- generic calls

  Future<Json> get(String path) => _send('GET', path);
  Future<Json> post(String path, [Json? body]) => _send('POST', path, body: body ?? const {});
  Future<Json> put(String path, Json body) => _send('PUT', path, body: body);
  Future<Json> patch(String path, Json body) => _send('PATCH', path, body: body);
  Future<Json> delete(String path) => _send('DELETE', path);

  /// Multipart upload: one file under [field] plus optional text fields.
  Future<Json> upload(String path, {required Uint8List bytes, required String filename, String field = 'file', Map<String, String>? fields}) async {
    final request = http.MultipartRequest('POST', _uri(path))
      ..headers.addAll({'Accept': 'application/json', ...authHeaders})
      ..files.add(http.MultipartFile.fromBytes(field, bytes, filename: filename));
    if (fields != null) request.fields.addAll(fields);
    return _decode(await _execute(request), auth: true);
  }

  /// Raw bytes of a file endpoint (CSV/ZIP export, avatar).
  Future<Uint8List> download(String path) async {
    final request = http.Request('GET', _uri(path))..headers.addAll(authHeaders);
    final response = await _execute(request);
    if (response.statusCode >= 400) {
      await _decode(response, auth: true); // throws ApiException with the server's message
    }
    return response.bodyBytes;
  }

  // ---------------------------------------------------------------- helpers

  /// Adds http:// when no scheme is given and drops trailing slashes.
  static String normalizeServer(String value) {
    var trimmed = value.trim();
    if (trimmed.isEmpty) return defaultServer;
    if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'http://$trimmed';
    }
    while (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    return trimmed;
  }

  Uri _uri(String path) => Uri.parse('$server/api$path');

  Future<Json> _send(String method, String path, {Json? body, bool auth = true}) async {
    final request = http.Request(method, _uri(path))..headers['Accept'] = 'application/json';
    if (auth) request.headers.addAll(authHeaders);
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    return _decode(await _execute(request), auth: auth);
  }

  Future<http.Response> _execute(http.BaseRequest request) async {
    try {
      return await http.Response.fromStream(await _http.send(request).timeout(_timeout));
    } on TimeoutException {
      throw ApiException(0, "The FinSight server at $server didn't answer in time.");
    } catch (_) {
      throw ApiException(0, "Can't reach the FinSight server at $server. Check the address and that the API is running.");
    }
  }

  Future<Json> _decode(http.Response response, {required bool auth}) async {
    if (response.statusCode == 204) return const {};
    Object? parsed;
    try {
      parsed = response.bodyBytes.isEmpty ? null : jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      parsed = null;
    }
    if (response.statusCode >= 400) {
      if (response.statusCode == 401 && auth) await signOut();
      throw ApiException(response.statusCode, messageFrom(parsed, 'Request failed (${response.statusCode}).'));
    }
    return parsed is Json ? parsed : const {};
  }

  /// Mirrors the web client: FastAPI puts errors in `detail`, as text or a list of field errors.
  static String messageFrom(Object? body, String fallback) {
    if (body is! Map || !body.containsKey('detail')) return fallback;
    final detail = body['detail'];
    if (detail is String) return detail;
    if (detail is List && detail.isNotEmpty) {
      return detail.map((item) {
        if (item is! Map) return '$item';
        final loc = (item['loc'] as List?)?.where((part) => part != 'body').join(' ') ?? '';
        return loc.isEmpty ? '${item['msg']}' : '$loc: ${item['msg']}';
      }).join('; ');
    }
    return fallback;
  }
}
