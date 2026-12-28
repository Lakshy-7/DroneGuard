import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../widgets/common.dart';

class AlertDetailScreen extends StatelessWidget {
  const AlertDetailScreen({super.key, required this.alert});
  final AlertItem alert;

  Future<void> _act(BuildContext context, String action) async {
    try {
      await context.read<AppState>().api.post('/alerts/${alert.id}/$action', {'note': 'From mobile app'});
      if (context.mounted) Navigator.of(context).pop();
    } catch (e) {
      if (context.mounted) showMessage(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final open = alert.status == 'NEW' || alert.status == 'ACKNOWLEDGED';
    return Scaffold(
      appBar: AppBar(title: Text('Alert #${alert.id}')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Align(alignment: Alignment.centerLeft, child: SeverityChip(alert.severity)),
        if (alert.simulated) const Text('SIMULATED DATA', style: TextStyle(color: Colors.lightBlueAccent)),
        Text(alert.description, style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        Text('Source: ${alert.source}'),
        Text('Confidence: ${alert.confidence?.toStringAsFixed(2) ?? '-'}'),
        Text('Status: ${alert.status}'),
        Text('Raised: ${alert.createdAt}'),
        const SizedBox(height: 16),
        if (context.watch<AppState>().isStaff && open) ...[
          if (alert.status == 'NEW')
            FilledButton(onPressed: () => _act(context, 'acknowledge'), child: const Text('Acknowledge')),
          OutlinedButton(onPressed: () => _act(context, 'resolve'), child: const Text('Resolve')),
          TextButton(onPressed: () => _act(context, 'false_positive'), child: const Text('False positive')),
        ],
      ]),
    );
  }
}
