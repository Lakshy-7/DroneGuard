import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/app_state.dart';
import '../widgets/common.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  late final _server = TextEditingController(text: context.read<AppState>().api.baseUrl);
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _code = TextEditingController();
  bool _needsCode = false;
  bool _busy = false;

  Future<void> _run(Future<void> Function(AppState state) action) async {
    setState(() => _busy = true);
    final state = context.read<AppState>();
    try {
      await state.api.setBaseUrl(_server.text.trim());
      await action(state);
    } catch (e) {
      if (mounted) showMessage(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(24), children: [
          const Icon(Icons.shield, size: 72, color: Color(0xFFE8B84A)),
          const Center(child: Text('DroneGuard', style: TextStyle(fontSize: 28, fontWeight: FontWeight.bold))),
          const SizedBox(height: 24),
          TextField(controller: _server, decoration: const InputDecoration(labelText: 'Server URL')),
          if (!_needsCode) ...[
            TextField(controller: _username, decoration: const InputDecoration(labelText: 'Username')),
            TextField(controller: _password, obscureText: true, decoration: const InputDecoration(labelText: 'Password')),
          ] else
            TextField(controller: _code, decoration: const InputDecoration(labelText: 'Authenticator or recovery code')),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _busy
                ? null
                : () => _run((state) async {
                      if (_needsCode) {
                        await state.verifyCode(_code.text.trim());
                      } else if (await state.login(_username.text.trim(), _password.text) && mounted) {
                        setState(() => _needsCode = true);
                      }
                    }),
            child: Text(_needsCode ? 'Verify' : 'Sign in'),
          ),
          TextButton.icon(
            onPressed: _busy ? null : () => _run((state) => state.biometricLogin()),
            icon: const Icon(Icons.fingerprint),
            label: const Text('Sign in with fingerprint'),
          ),
        ]),
      ),
    );
  }
}
