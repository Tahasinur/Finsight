import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../api/client.dart';
import '../api/models.dart';
import '../app_scope.dart';
import '../format.dart';
import '../nav.dart';
import '../theme.dart';

/// Signed-in shell: a drawer with every page (like the web sidebar) and the
/// current page in the body. A 401 anywhere signs the user out.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, required this.api, required this.user, required this.onSignedOut});

  final ApiClient api;
  final User user;
  final Future<void> Function() onSignedOut;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  String _slug = 'overview';
  int _dataVersion = 0;
  late User _user = widget.user;
  Uint8List? _avatar;
  bool _signingOut = false;

  @override
  void initState() {
    super.initState();
    _refreshUser();
  }

  Future<void> _refreshUser() async {
    try {
      final user = await widget.api.me();
      Uint8List? avatar;
      if (user.hasAvatar) {
        try {
          avatar = await widget.api.download('/profile/avatar');
        } on ApiException {
          avatar = null;
        }
      }
      if (!mounted) return;
      setState(() {
        _user = user;
        _avatar = avatar;
        if (pageBySlug(_slug).adminOnly && !user.isAdmin) _slug = 'overview';
      });
    } catch (error) {
      if (mounted) _onError(error);
    }
  }

  String? _onError(Object error) {
    if (error is ApiException && error.isUnauthorized) {
      if (!_signingOut) {
        _signingOut = true;
        // May be called during build, so leave the shell after this frame.
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) widget.onSignedOut();
        });
      }
      return null;
    }
    return error.toString();
  }

  void _open(String slug) {
    final page = pageBySlug(slug);
    if (page.adminOnly && !_user.isAdmin) return;
    setState(() => _slug = page.slug);
  }

  @override
  Widget build(BuildContext context) {
    final page = pageBySlug(_slug);
    return AppScope(
      api: widget.api,
      user: _user,
      onError: _onError,
      open: _open,
      dataChanged: () => setState(() => _dataVersion++),
      userChanged: _refreshUser,
      dataVersion: _dataVersion,
      child: Scaffold(
        appBar: AppBar(title: Text(page.label), actions: const [ThemeToggleButton()]),
        drawer: _NavDrawer(user: _user, avatar: _avatar, current: _slug, onSelect: _open, onSignOut: widget.onSignedOut),
        // Keyed by page and data version: switching pages or changing data reloads the page.
        body: KeyedSubtree(key: ValueKey('${page.slug}#$_dataVersion'), child: Builder(builder: page.builder)),
      ),
    );
  }
}

class _NavDrawer extends StatelessWidget {
  const _NavDrawer({required this.user, required this.avatar, required this.current, required this.onSelect, required this.onSignOut});

  final User user;
  final Uint8List? avatar;
  final String current;
  final void Function(String slug) onSelect;
  final Future<void> Function() onSignOut;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return NavigationDrawer(
      selectedIndex: null,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 20, 16, 12),
          child: Row(children: [
            CircleAvatar(
              radius: 24,
              backgroundColor: theme.colorScheme.primaryContainer,
              backgroundImage: avatar == null ? null : MemoryImage(avatar!),
              child: avatar == null ? Text(initials(user.displayName), style: TextStyle(color: theme.colorScheme.onPrimaryContainer)) : null,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(user.displayName, style: theme.textTheme.titleMedium, overflow: TextOverflow.ellipsis),
                Text(user.email, style: theme.textTheme.bodySmall, overflow: TextOverflow.ellipsis),
              ]),
            ),
          ]),
        ),
        const Divider(),
        for (final (section, pages) in navSections(isAdmin: user.isAdmin)) ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(28, 14, 16, 6),
            child: Text(section.toUpperCase(), style: theme.textTheme.labelSmall?.copyWith(letterSpacing: 1.1, color: theme.colorScheme.onSurfaceVariant)),
          ),
          for (final page in pages)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: ListTile(
                dense: true,
                selected: page.slug == current,
                selectedTileColor: theme.colorScheme.secondaryContainer,
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
                leading: Icon(page.icon),
                title: Text(page.label),
                onTap: () {
                  Navigator.pop(context);
                  onSelect(page.slug);
                },
              ),
            ),
        ],
        const Divider(),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          child: ListTile(
            leading: const Icon(Icons.logout),
            title: const Text('Sign out'),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(28)),
            onTap: () {
              Navigator.pop(context);
              onSignOut();
            },
          ),
        ),
        const SizedBox(height: 16),
      ],
    );
  }
}

/// One-tap light/dark switch in the app bar; Settings also offers "System".
class ThemeToggleButton extends StatelessWidget {
  const ThemeToggleButton({super.key});

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    return IconButton(
      tooltip: dark ? 'Switch to light theme' : 'Switch to dark theme',
      icon: Icon(dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
      onPressed: () => themeController.toggle(context),
    );
  }
}
