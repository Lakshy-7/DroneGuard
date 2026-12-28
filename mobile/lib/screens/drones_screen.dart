import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../widgets/common.dart';

/// Telemetry polled every 2 seconds. Controls are offered for simulated drones only.
class DronesScreen extends StatefulWidget {
  const DronesScreen({super.key});

  @override
  State<DronesScreen> createState() => _DronesScreenState();
}

class _DronesScreenState extends State<DronesScreen> {
  Timer? _timer;
  int _tick = 0;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 2), (_) => setState(() => _tick++));
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _post(String path, [Object? body]) async {
    try {
      await context.read<AppState>().api.post(path, body);
    } catch (e) {
      if (mounted) showMessage(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Loader<List<Drone>>(
      refreshKey: _tick,
      load: () async => (await state.api.get('/drones') as List).map((j) => Drone.fromJson(j as Json)).toList(),
      builder: (context, drones, _) => ListView(padding: const EdgeInsets.all(12), children: [
        for (final d in drones)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${d.name}${d.simulated ? ' (SIMULATED)' : ' (REAL)'}',
                    style: Theme.of(context).textTheme.titleMedium),
                Text('${d.status} · ${d.flightState} · ${d.altitude.toStringAsFixed(1)} m'),
                Text('${d.latitude.toStringAsFixed(5)}, ${d.longitude.toStringAsFixed(5)}'),
                Text('Battery ${d.battery.toStringAsFixed(0)}%'),
                LinearProgressIndicator(value: d.battery / 100),
                if (state.isStaff && d.simulated)
                  Wrap(spacing: 8, children: [
                    if (d.status == 'offline')
                      TextButton(onPressed: () => _post('/drones/${d.id}/connect'), child: const Text('Connect'))
                    else ...[
                      for (final command in const ['takeoff', 'land', 'return_home'])
                        OutlinedButton(
                          onPressed: () => _post('/drones/${d.id}/commands', {'command': command}),
                          child: Text(command.replaceAll('_', ' ')),
                        ),
                    ],
                  ]),
                if (!d.simulated) const Text('Real aircraft control is available only in the web console.'),
              ]),
            ),
          ),
      ]),
    );
  }
}
