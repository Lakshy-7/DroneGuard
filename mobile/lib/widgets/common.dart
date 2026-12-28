import 'package:flutter/material.dart';

const severityColors = {
  'LOW': Color(0xFF4F9CF9),
  'MEDIUM': Color(0xFFE8C547),
  'HIGH': Color(0xFFF28C38),
  'CRITICAL': Color(0xFFEF4D5A),
};

class SeverityChip extends StatelessWidget {
  const SeverityChip(this.severity, {super.key});
  final String severity;

  @override
  Widget build(BuildContext context) => Chip(
        label: Text(severity, style: const TextStyle(color: Colors.black, fontSize: 11)),
        backgroundColor: severityColors[severity],
        visualDensity: VisualDensity.compact,
      );
}

void showMessage(BuildContext context, Object message) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('$message')));

/// Loads data with a pull-to-refresh, error and offline states.
class Loader<T> extends StatefulWidget {
  const Loader({super.key, required this.load, required this.builder, this.refreshKey});
  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;
  final Object? refreshKey;

  @override
  State<Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<Loader<T>> {
  T? _data;
  Object? _error;

  @override
  void initState() {
    super.initState();
    _reload();
  }

  @override
  void didUpdateWidget(Loader<T> old) {
    super.didUpdateWidget(old);
    if (old.refreshKey != widget.refreshKey) _reload();
  }

  Future<void> _reload() async {
    try {
      final data = await widget.load();
      if (mounted) setState(() { _data = data; _error = null; });
    } catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final data = _data;
    if (data != null) return RefreshIndicator(onRefresh: _reload, child: widget.builder(context, data, _reload));
    if (_error != null) {
      return Center(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text('$_error'),
        TextButton(onPressed: _reload, child: const Text('Retry')),
      ]));
    }
    return const Center(child: CircularProgressIndicator());
  }
}

class OfflineNotice extends StatelessWidget {
  const OfflineNotice(this.savedAt, {super.key});
  final String? savedAt;

  @override
  Widget build(BuildContext context) => ListTile(
        leading: const Icon(Icons.cloud_off),
        title: const Text('Offline: showing cached data'),
        subtitle: Text('Saved $savedAt'),
      );
}
