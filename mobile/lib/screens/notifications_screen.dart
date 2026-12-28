import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../services/offline_cache.dart';
import '../widgets/common.dart';

class NotificationsScreen extends StatelessWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AppState>();
    return Scaffold(
      appBar: AppBar(title: const Text('Notifications'), actions: [
        IconButton(
            icon: const Icon(Icons.done_all),
            tooltip: 'Mark all read',
            onPressed: () async {
              try {
                await state.api.post('/notifications/read-all');
                if (context.mounted) Navigator.of(context).pop();
              } catch (e) {
                if (context.mounted) showMessage(context, e);
              }
            }),
      ]),
      body: Loader<Cached>(
        refreshKey: state.alertVersion,
        load: () => state.cache.fetch('/notifications'),
        builder: (context, result, _) => ListView(children: [
          if (result.fromCache) OfflineNotice(result.savedAt),
          ListTile(leading: const Icon(Icons.info), title: Text(state.push.status)),
          for (final n in ((result.data as Map)['items'] as List).cast<Json>())
            ListTile(
              leading: Icon(n['read'] == true ? Icons.drafts : Icons.mark_email_unread),
              title: Text(n['title'] as String),
              subtitle: Text(n['body'] as String),
            ),
        ]),
      ),
    );
  }
}
