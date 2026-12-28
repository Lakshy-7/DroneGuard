import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../services/api_client.dart';
import '../services/offline_cache.dart';
import '../widgets/common.dart';

class IncidentDetailScreen extends StatefulWidget {
  const IncidentDetailScreen({super.key, required this.id});
  final int id;

  @override
  State<IncidentDetailScreen> createState() => _IncidentDetailScreenState();
}

class _IncidentDetailScreenState extends State<IncidentDetailScreen> {
  final _note = TextEditingController();

  Future<void> _addNote(Future<void> Function() reload) async {
    final text = _note.text.trim();
    if (text.isEmpty) return;
    final state = context.read<AppState>();
    try {
      await state.api.post('/incidents/${widget.id}/notes', {'text': text});
      _note.clear();
      await reload();
    } on OfflineException {
      await state.cache.queueNote(widget.id, text);
      _note.clear();
      if (mounted) showMessage(context, 'Offline: note queued and will sync later');
    } catch (e) {
      if (mounted) showMessage(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Scaffold(
      appBar: AppBar(title: Text('Incident #${widget.id}')),
      body: Loader<Cached>(
        load: () => state.cache.fetch('/incidents/${widget.id}'),
        builder: (context, result, reload) {
          final incident = Incident.fromJson(result.data as Json);
          return ListView(padding: const EdgeInsets.all(16), children: [
            if (result.fromCache) OfflineNotice(result.savedAt),
            Text(incident.title, style: Theme.of(context).textTheme.titleLarge),
            Row(children: [SeverityChip(incident.severity), const SizedBox(width: 8), Text(incident.status)]),
            Text(incident.description),
            const Divider(),
            if (state.isStaff && incident.status != 'CLOSED') ...[
              TextField(controller: _note, decoration: const InputDecoration(labelText: 'Investigator note')),
              TextButton(onPressed: () => _addNote(reload), child: const Text('Add note')),
            ],
            for (final event in incident.events)
              ListTile(
                dense: true,
                title: Text(event['description'] as String),
                subtitle: Text('${event['created_at']} · ${event['username']}'),
              ),
          ]);
        },
      ),
    );
  }
}
