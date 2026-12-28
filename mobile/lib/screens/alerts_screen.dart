import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../services/offline_cache.dart';
import '../widgets/common.dart';
import 'alert_detail_screen.dart';

class AlertsScreen extends StatelessWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return Loader<Cached>(
      refreshKey: state.alertVersion,
      load: () => state.cache.fetch('/alerts?limit=100'),
      builder: (context, result, reload) {
        final alerts = ((result.data as Map)['items'] as List).map((j) => AlertItem.fromJson(j as Json)).toList();
        return ListView(children: [
          if (result.fromCache) OfflineNotice(result.savedAt),
          if (alerts.isEmpty) const ListTile(title: Text('No alerts')),
          for (final a in alerts)
            ListTile(
              leading: SeverityChip(a.severity),
              title: Text('${a.simulated ? '[SIMULATED] ' : ''}${a.type.replaceAll('_', ' ')}'),
              subtitle: Text('${a.source} · ${a.status}'),
              onTap: () async {
                await Navigator.of(context)
                    .push(MaterialPageRoute<void>(builder: (_) => AlertDetailScreen(alert: a)));
                await reload();
              },
            ),
        ]);
      },
    );
  }
}
