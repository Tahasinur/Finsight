// Profile (frontend/src/pages/Profile.tsx).

import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../api/json.dart';
import '../api/models.dart';
import '../app_scope.dart';
import '../format.dart';
import '../widgets/ui.dart';

const _maxAvatarBytes = 5 * 1024 * 1024;

class ProfilePage extends StatelessWidget {
  const ProfilePage({super.key});

  @override
  Widget build(BuildContext context) {
    return LoadedPage(
      load: (api) => api.get('/profile'),
      builder: (context, data, reload) => [
        const PageIntro('Your name, picture, starting balance and password.'),
        _ProfileBody(data: data, reload: reload),
      ],
    );
  }
}

class _ProfileBody extends StatefulWidget {
  const _ProfileBody({required this.data, required this.reload});

  final Json data;
  final Future<void> Function() reload;

  @override
  State<_ProfileBody> createState() => _ProfileBodyState();
}

class _ProfileBodyState extends State<_ProfileBody> {
  late final _name = TextEditingController(text: _user.displayName);
  late double _balance = numOr(widget.data['initial_balance']);
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _confirm = TextEditingController();
  Uint8List? _avatar;
  String? _busy;
  String? _message;
  String? _error;

  User get _user => User.fromJson(asMap(widget.data['user']));

  @override
  void initState() {
    super.initState();
    _loadAvatar();
  }

  @override
  void dispose() {
    for (final c in [_name, _current, _next, _confirm]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _loadAvatar() async {
    if (!_user.hasAvatar) return;
    try {
      final bytes = await AppScope.of(context).api.download('/profile/avatar');
      if (mounted) setState(() => _avatar = bytes);
    } catch (_) {
      // No picture to show; the initials stay.
    }
  }

  Future<void> _run(String key, Future<Object?> Function() action, String done, {bool overview = false}) async {
    setState(() {
      _busy = key;
      _error = null;
      _message = null;
    });
    try {
      await action();
      if (!mounted) return;
      setState(() => _message = done);
      final scope = AppScope.of(context);
      scope.userChanged();
      if (overview) scope.dataChanged();
      await widget.reload();
    } catch (error) {
      if (mounted) setState(() => _error = errorMessage(context, error));
    } finally {
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _pickAvatar() async {
    final files = await FilePicker.pickFiles(type: FileType.image);
    if (files.isEmpty || !mounted) return;
    final file = files.first;
    final bytes = await file.xFile.readAsBytes();
    if (bytes.length > _maxAvatarBytes) {
      setState(() => _error = 'Choose an image under 5 MB.');
      return;
    }
    await _run('avatar', () async {
      await AppScope.of(context).api.upload('/profile/avatar', bytes: bytes, filename: file.name);
      setState(() => _avatar = bytes);
      return null;
    }, 'Profile picture updated.');
  }

  void _changePassword() {
    if (_next.text != _confirm.text) {
      setState(() {
        _message = null;
        _error = 'The new passwords do not match.';
      });
      return;
    }
    _run('password', () async {
      await AppScope.of(context).api.post('/profile/password', {'current_password': _current.text, 'new_password': _next.text});
      _current.clear();
      _next.clear();
      _confirm.clear();
      return null;
    }, 'Password updated.');
  }

  @override
  Widget build(BuildContext context) {
    final api = AppScope.of(context).api;
    final user = _user;
    final scheme = Theme.of(context).colorScheme;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      if (_message != null) Notice(_message!, kind: NoticeKind.success),
      if (_error != null) Notice(_error!, kind: NoticeKind.error),
      InfoCard(children: [
        Row(children: [
          CircleAvatar(
            radius: 36,
            backgroundColor: scheme.primaryContainer,
            foregroundImage: _avatar == null ? null : MemoryImage(_avatar!),
            child: Text(initials(user.displayName), style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, color: scheme.onPrimaryContainer)),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(user.displayName, style: Theme.of(context).textTheme.titleLarge),
              Muted('${user.email} · ${titleCase(user.role)}'),
              const SizedBox(height: 4),
              Muted(
                'Member since ${user.createdAt == null ? '—' : user.createdAt!.substring(0, 10)} · '
                '${count(intOr(widget.data['transaction_count']))} transactions in your private ledger',
                small: true,
              ),
            ]),
          ),
        ]),
        const Gap(),
        OutlinedButton.icon(
          onPressed: _busy == 'avatar' ? null : _pickAvatar,
          icon: const Icon(Icons.upload),
          label: Text(_busy == 'avatar' ? 'Uploading…' : 'Change picture'),
        ),
      ]),
      InfoCard(title: 'Display name', children: [
        TextInput(controller: _name, label: 'Display name', maxLength: 80),
        BusyButton(label: 'Save profile', busy: _busy == 'name', onPressed: () => _run('name', () => api.patch('/profile', {'display_name': _name.text.trim()}), 'Profile saved.')),
      ]),
      InfoCard(title: 'Starting balance', subtitle: 'Your opening bank balance. The Overview adds every recorded flow to it.', children: [
        NumberField(label: 'Starting balance (USD)', value: _balance, onChanged: (v) => _balance = v),
        BusyButton(
          label: 'Save starting balance',
          busy: _busy == 'balance',
          onPressed: () => _run('balance', () => api.put('/profile/starting-balance', {'initial_balance': _balance}), 'Starting balance saved.', overview: true),
        ),
      ]),
      const SectionTitle('Change password'),
      InfoCard(children: [
        TextInput(controller: _current, label: 'Current password', obscure: true),
        TextInput(controller: _next, label: 'New password', hint: '10 to 128 characters.', obscure: true),
        TextInput(controller: _confirm, label: 'Confirm new password', obscure: true),
        ListenableBuilder(
          listenable: Listenable.merge([_current, _next]),
          builder: (context, _) => BusyButton(
            label: 'Update password',
            tonal: true,
            busy: _busy == 'password',
            onPressed: _current.text.isEmpty || _next.text.isEmpty ? null : _changePassword,
          ),
        ),
      ]),
      const SectionTitle('Export my data'),
      OutlinedButton.icon(
        onPressed: () => downloadAndSave(context, path: '/settings/export', fileName: 'finsight_my_data.zip', mimeType: 'application/zip'),
        icon: const Icon(Icons.download),
        label: const Text('Download profile, goals, preferences and ledger'),
      ),
    ]);
  }
}
