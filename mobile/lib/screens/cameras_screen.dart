import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../widgets/common.dart';

/// Live view as authenticated snapshots refreshed once a second.
class CamerasScreen extends StatelessWidget {
  const CamerasScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Scaffold(
      appBar: AppBar(title: const Text('Cameras')),
      body: Loader<List<Json>>(
        load: () async => (await state.api.get('/cameras') as List).cast<Json>(),
        builder: (context, cameras, _) => ListView(children: [
          for (final c in cameras)
            ListTile(
              leading: const Icon(Icons.videocam),
              title: Text(c['name'] as String),
              subtitle: Text('${c['status']} · ${c['location']}'),
              onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => LiveView(camera: c))),
            ),
        ]),
      ),
    );
  }
}

class LiveView extends StatefulWidget {
  const LiveView({super.key, required this.camera});
  final Json camera;

  @override
  State<LiveView> createState() => _LiveViewState();
}

class _LiveViewState extends State<LiveView> {
  Timer? _timer;
  Uint8List? _frame;
  String _message = 'Loading…';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) => _poll());
  }

  Future<void> _poll() async {
    if (_busy) return;
    _busy = true;
    try {
      final data = await context.read<AppState>().api.bytes('/cameras/${widget.camera['id']}/snapshot');
      if (mounted) setState(() => _frame = data);
    } catch (e) {
      if (mounted) setState(() { _frame = null; _message = '$e'; });
    }
    _busy = false;
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(widget.camera['name'] as String)),
        body: Center(child: _frame == null ? Text(_message) : Image.memory(_frame!, gaplessPlayback: true)),
      );
}
