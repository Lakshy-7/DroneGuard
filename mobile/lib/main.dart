import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'providers/app_state.dart';
import 'screens/home_screen.dart';
import 'screens/login_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(ChangeNotifierProvider(create: (_) => AppState()..start(), child: const DroneGuardApp()));
}

class DroneGuardApp extends StatelessWidget {
  const DroneGuardApp({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return MaterialApp(
      // A new navigator on sign-in/out closes any open detail screens.
      key: ValueKey(state.user == null),
      title: 'DroneGuard',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xFFE8B84A), brightness: Brightness.dark, surface: const Color(0xFF0A1326)),
        useMaterial3: true,
      ),
      home: !state.ready
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : state.user == null
              ? const LoginScreen()
              : const HomeScreen(),
    );
  }
}
