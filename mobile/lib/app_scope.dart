import 'package:material_ui/material_ui.dart';

import 'api/client.dart';
import 'api/models.dart';

/// Shared session state for every page: the API client, the signed-in user,
/// navigation between pages and a "data changed" signal so pages reload.
class AppScope extends InheritedWidget {
  const AppScope({
    super.key,
    required this.api,
    required this.user,
    required this.onError,
    required this.open,
    required this.dataChanged,
    required this.userChanged,
    required this.dataVersion,
    required super.child,
  });

  final ApiClient api;
  final User user;

  /// Returns the message to show, or null after signing out on an expired session.
  final String? Function(Object error) onError;

  /// Opens a page by its slug (same slugs as the web sidebar, e.g. "goals").
  final void Function(String slug) open;

  /// Call after anything that changes the ledger, goals or settings.
  final VoidCallback dataChanged;

  /// Call after the profile (name, picture) changes.
  final VoidCallback userChanged;

  final int dataVersion;

  /// Re-provides this scope to [child]; dialogs, sheets and pushed routes live
  /// above the shell in the widget tree and would not see it otherwise.
  static Widget carry(BuildContext context, Widget child) {
    final scope = of(context);
    return AppScope(
      api: scope.api,
      user: scope.user,
      onError: scope.onError,
      open: scope.open,
      dataChanged: scope.dataChanged,
      userChanged: scope.userChanged,
      dataVersion: scope.dataVersion,
      child: child,
    );
  }

  static AppScope of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope missing above this widget.');
    return scope!;
  }

  @override
  bool updateShouldNotify(AppScope oldWidget) => dataVersion != oldWidget.dataVersion || user != oldWidget.user;
}
