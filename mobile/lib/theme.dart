// Light / dark / system theme, saved on the device (like the web app's localStorage choice).

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:material_ui/material_ui.dart';

class ThemeController extends ValueNotifier<ThemeMode> {
  ThemeController({FlutterSecureStorage? storage})
      : _storage = storage ?? const FlutterSecureStorage(),
        super(ThemeMode.system);

  static const _key = 'finsight_theme';
  static const labels = {ThemeMode.system: 'System', ThemeMode.light: 'Light', ThemeMode.dark: 'Dark'};

  final FlutterSecureStorage _storage;

  Future<void> load() async {
    try {
      final saved = await _storage.read(key: _key);
      value = ThemeMode.values.firstWhere((mode) => mode.name == saved, orElse: () => ThemeMode.system);
    } catch (_) {
      // Storage unavailable (tests, first run on some devices): keep following the system.
    }
  }

  Future<void> set(ThemeMode mode) async {
    value = mode;
    try {
      await _storage.write(key: _key, value: mode.name);
    } catch (_) {
      // The choice still applies until the app restarts.
    }
  }

  /// Light <-> dark, starting from what is on screen now.
  Future<void> toggle(BuildContext context) =>
      set(Theme.of(context).brightness == Brightness.dark ? ThemeMode.light : ThemeMode.dark);
}

/// The app-wide theme choice.
final themeController = ThemeController();
