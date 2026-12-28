import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/app_state.dart';
import '../services/offline_cache.dart';
import '../widgets/common.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return Loader<Cached>(
      refreshKey: state.alertVersion,
      load: () => state.cache.fetch('/dashboard'),
      builder: (context, result, _) {
        final counts = (result.data as Map)['counts'] as Map;
        return ListView(padding: const EdgeInsets.all(12), children: [
          if (result.fromCache) OfflineNotice(result.savedAt),
          for (final entry in counts.entries)
            Card(
              child: ListTile(
                title: Text((entry.key as String).replaceAll('_', ' ')),
                trailing: Text('${entry.value}', style: Theme.of(context).textTheme.headlineSmall),
              ),
            ),
        ]);
      },
    );
  }
}
