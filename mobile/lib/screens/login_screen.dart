import 'package:material_ui/material_ui.dart';

import '../api/client.dart';
import '../api/models.dart';

/// Sign in or create an account (frontend/src/pages/AuthPage.tsx).
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.api, required this.onSignedIn});

  final ApiClient api;
  final ValueChanged<User> onSignedIn;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _form = GlobalKey<FormState>();
  late final _server = TextEditingController(text: widget.api.server);
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  bool _register = false;
  bool _busy = false;
  bool _showServer = false;
  String? _error;

  @override
  void dispose() {
    for (final controller in [_server, _name, _email, _password, _confirm]) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final user = _register
          ? await widget.api.register(_server.text, _email.text, _name.text, _password.text)
          : await widget.api.signIn(_server.text, _email.text, _password.text);
      if (mounted) widget.onSignedIn(user);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error.message;
        if (error.status == 0) _showServer = true;
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _toggleMode() => setState(() {
        _register = !_register;
        _error = null;
      });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _form,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Icon(Icons.insights, size: 48, color: theme.colorScheme.primary),
                      const SizedBox(height: 12),
                      Text('FinSight', textAlign: TextAlign.center, style: theme.textTheme.headlineMedium),
                      const SizedBox(height: 4),
                      Text(
                        _register ? 'Create your account' : 'Sign in to your account',
                        textAlign: TextAlign.center,
                        style: theme.textTheme.bodyMedium,
                      ),
                      if (_register)
                        Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text('Your data stays on this FinSight installation.',
                              textAlign: TextAlign.center, style: theme.textTheme.bodySmall),
                        ),
                      const SizedBox(height: 28),
                      if (_register) ...[
                        TextFormField(
                          controller: _name,
                          maxLength: 80,
                          autofillHints: const [AutofillHints.name],
                          textInputAction: TextInputAction.next,
                          decoration: const InputDecoration(labelText: 'Display name', border: OutlineInputBorder(), counterText: ''),
                          validator: (value) => (value == null || value.trim().isEmpty) ? 'Enter a display name.' : null,
                        ),
                        const SizedBox(height: 16),
                      ],
                      TextFormField(
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        autofillHints: const [AutofillHints.email],
                        textInputAction: TextInputAction.next,
                        decoration: const InputDecoration(labelText: 'Email', border: OutlineInputBorder()),
                        validator: (value) => (value == null || !value.contains('@')) ? 'Enter your email address.' : null,
                      ),
                      const SizedBox(height: 16),
                      TextFormField(
                        controller: _password,
                        obscureText: true,
                        autofillHints: [_register ? AutofillHints.newPassword : AutofillHints.password],
                        textInputAction: _register ? TextInputAction.next : TextInputAction.done,
                        onFieldSubmitted: (_) => _register ? null : _submit(),
                        decoration: InputDecoration(
                          labelText: 'Password',
                          helperText: _register ? '10 to 128 characters.' : null,
                          border: const OutlineInputBorder(),
                        ),
                        validator: (value) => (value == null || value.isEmpty) ? 'Enter your password.' : null,
                      ),
                      if (_register) ...[
                        const SizedBox(height: 16),
                        TextFormField(
                          controller: _confirm,
                          obscureText: true,
                          autofillHints: const [AutofillHints.newPassword],
                          textInputAction: TextInputAction.done,
                          onFieldSubmitted: (_) => _submit(),
                          decoration: const InputDecoration(labelText: 'Confirm password', border: OutlineInputBorder()),
                          validator: (value) => value != _password.text ? 'The two passwords do not match.' : null,
                        ),
                      ],
                      const SizedBox(height: 8),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton.icon(
                          onPressed: () => setState(() => _showServer = !_showServer),
                          icon: Icon(_showServer ? Icons.expand_less : Icons.dns_outlined, size: 18),
                          label: Text(_showServer ? 'Hide server' : 'Server: ${widget.api.server}'),
                        ),
                      ),
                      if (_showServer) ...[
                        TextFormField(
                          controller: _server,
                          keyboardType: TextInputType.url,
                          decoration: const InputDecoration(
                            labelText: 'Server address',
                            helperText: "Emulator: 10.0.2.2:8000 · Phone: your PC's IP, e.g. 192.168.0.10:8001",
                            helperMaxLines: 2,
                            border: OutlineInputBorder(),
                          ),
                          validator: (value) => (value == null || value.trim().isEmpty) ? 'Enter the API address.' : null,
                        ),
                        const SizedBox(height: 8),
                      ],
                      if (_error != null) ...[
                        const SizedBox(height: 8),
                        Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
                      ],
                      const SizedBox(height: 16),
                      FilledButton(
                        onPressed: _busy ? null : _submit,
                        style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                        child: _busy
                            ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                            : Text(_register ? 'Create account' : 'Sign in'),
                      ),
                      const SizedBox(height: 12),
                      TextButton(
                        onPressed: _busy ? null : _toggleMode,
                        child: Text(_register ? 'Already have an account? Sign in' : 'New to FinSight? Create an account'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
