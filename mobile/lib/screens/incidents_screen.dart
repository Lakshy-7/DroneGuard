import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../services/offline_cache.dart';
import '../widgets/common.dart';
import 'incident_detail_screen.dart';

class IncidentsScreen extends StatelessWidget {
  const IncidentsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Loader<Cached>(
      load: () async {
        final result = await state.cache.fetch('/incidents?limit=50');
        if (!result.fromCache) {
          await state.cache.sync();
          // Keep details of recent incidents available offline.
          for (final item in ((result.data as Map)['items'] as List).take(10)) {
            await state.cache.fetch('/incidents/${(item as Map)['id']}');
          }
        }
        return result;
      },
      builder: (context, result, reload) {
        final incidents = ((result.data as Map)['items'] as List).map((j) => Incident.fromJson(j as Json)).toList();
        return ListView(children: [
          if (result.fromCache) OfflineNotice(result.savedAt),
          if (incidents.isEmpty) const ListTile(title: Text('No incidents')),
          for (final i in incidents)
            ListTile(
              leading: SeverityChip(i.severity),
              title: Text(i.title),
              subtitle: Text(i.status),
              onTap: () async {
                await Navigator.of(context)
                    .push(MaterialPageRoute<void>(builder: (_) => IncidentDetailScreen(id: i.id)));
                await reload();
              },
            ),
        ]);
      },
    );
  }
}
