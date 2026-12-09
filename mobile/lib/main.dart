import 'package:material_ui/material_ui.dart';

import 'api/client.dart';
import 'api/models.dart';
import 'screens/home_shell.dart';
import 'screens/login_screen.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await themeController.load();
  runApp(FinSightApp(api: ApiClient()));
}

class FinSightApp extends StatefulWidget {
  const FinSightApp({super.key, required this.api});

  final ApiClient api;

  @override
  State<FinSightApp> createState() => _FinSightAppState();
}

enum _Stage { starting, signedOut, signedIn }

class _FinSightAppState extends State<FinSightApp> {
  _Stage _stage = _Stage.starting;
  User? _user;

  @override
  void initState() {
    super.initState();
    _restore();
  }

  /// Reuses a saved token when the server still accepts it.
  Future<void> _restore() async {
    if (await widget.api.restore()) {
      try {
        final user = await widget.api.me();
        if (mounted) {
          setState(() {
            _user = user;
            _stage = _Stage.signedIn;
          });
        }
        return;
      } on ApiException catch (error) {
        if (error.isUnauthorized) await widget.api.signOut();
        // Server unreachable: fall through to the sign-in screen, which shows the server address.
      }
    }
    if (mounted) setState(() => _stage = _Stage.signedOut);
  }

  @override
  Widget build(BuildContext context) {
    const seed = Color(0xFF0F766E);
    return ValueListenableBuilder<ThemeMode>(
      valueListenable: themeController,
      builder: (context, mode, _) => MaterialApp(
        themeMode: mode,
        title: 'FinSight',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(colorSchemeSeed: seed, useMaterial3: true),
        darkTheme: ThemeData(colorSchemeSeed: seed, brightness: Brightness.dark, useMaterial3: true),
        home: switch (_stage) {
          _Stage.starting => const Scaffold(body: Center(child: CircularProgressIndicator())),
          _Stage.signedOut => LoginScreen(
              api: widget.api,
              onSignedIn: (user) => setState(() {
                _user = user;
                _stage = _Stage.signedIn;
              }),
            ),
          _Stage.signedIn => HomeShell(
              key: ValueKey(_user!.userId),
              api: widget.api,
              user: _user!,
              onSignedOut: () async {
                await widget.api.signOut();
                if (mounted) {
                  setState(() {
                    _user = null;
                    _stage = _Stage.signedOut;
                  });
                }
              },
            ),
        },
      ),
    );
  }
}
