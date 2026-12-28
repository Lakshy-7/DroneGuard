import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/app_state.dart';
import '../widgets/common.dart';
import 'alerts_screen.dart';
import 'cameras_screen.dart';
import 'dashboard_screen.dart';
import 'drones_screen.dart';
import 'incidents_screen.dart';
import 'map_screen.dart';
import 'notifications_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  static const _pages = [DashboardScreen(), AlertsScreen(), IncidentsScreen(), DronesScreen(), MapScreen()];
  static const _titles = ['Dashboard', 'Alerts', 'Incidents', 'Drones', 'Map'];
  int _index = 0;
  String? _shown;

  void _open(Widget page) => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page));

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    if (state.banner != null && state.banner != _shown) {
      _shown = state.banner;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) showMessage(context, state.banner!);
      });
    }
    return Scaffold(
      appBar: AppBar(title: Text(_titles[_index]), actions: [
        IconButton(icon: const Icon(Icons.videocam), tooltip: 'Cameras', onPressed: () => _open(const CamerasScreen())),
        IconButton(
            icon: const Icon(Icons.notifications),
            tooltip: 'Notifications',
            onPressed: () => _open(const NotificationsScreen())),
        PopupMenuButton<String>(
          onSelected: (choice) async {
            if (choice == 'logout') return state.logout();
            try {
              final ok = await state.biometrics.enable(state.user!['username'] as String);
              if (context.mounted) showMessage(context, ok ? 'Fingerprint sign-in enabled' : 'Not available');
            } catch (e) {
              if (context.mounted) showMessage(context, e);
            }
          },
          itemBuilder: (_) => const [
            PopupMenuItem(value: 'biometric', child: Text('Enable fingerprint sign-in')),
            PopupMenuItem(value: 'logout', child: Text('Sign out')),
          ],
        ),
      ]),
      body: _pages[_index],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.dashboard), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.warning), label: 'Alerts'),
          NavigationDestination(icon: Icon(Icons.assignment), label: 'Incidents'),
          NavigationDestination(icon: Icon(Icons.flight), label: 'Drones'),
          NavigationDestination(icon: Icon(Icons.map), label: 'Map'),
        ],
      ),
    );
  }
}
