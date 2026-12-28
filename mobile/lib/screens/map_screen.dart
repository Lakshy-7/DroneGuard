import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:google_maps_flutter/google_maps_flutter.dart';
import 'package:provider/provider.dart';

import '../models/models.dart';
import '../providers/app_state.dart';
import '../widgets/common.dart';

/// Build with --dart-define=GOOGLE_MAPS=true once a Maps API key is configured.
const mapsEnabled = bool.fromEnvironment('GOOGLE_MAPS');
const geofenceMetres = 150.0;

class MapData {
  MapData(this.drones, this.cameras, this.position);
  final List<Drone> drones;
  final List<Json> cameras;
  final Position? position;
}

class MapScreen extends StatelessWidget {
  const MapScreen({super.key});

  Future<Position?> _position() async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) return null;
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) return null;
      return await Geolocator.getCurrentPosition();
    } catch (_) {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final state = context.read<AppState>();
    return Loader<MapData>(
      load: () async {
        final drones = (await state.cache.fetch('/drones')).data as List;
        final cameras = (await state.cache.fetch('/cameras')).data as List;
        return MapData(drones.map((j) => Drone.fromJson(j as Json)).toList(),
            cameras.cast<Json>().where((c) => c['location_lat'] != null && c['location_lng'] != null).toList(),
            await _position());
      },
      builder: (context, data, reload) {
        final here = data.position;
        // Foreground geofence check against restricted-zone cameras.
        final inside = here == null
            ? <Json>[]
            : data.cameras
                .where((c) =>
                    c['restricted_zone'] == true &&
                    Geolocator.distanceBetween(here.latitude, here.longitude, (c['location_lat'] as num).toDouble(),
                            (c['location_lng'] as num).toDouble()) <
                        geofenceMetres)
                .toList();
        final warning = inside.isEmpty
            ? null
            : Container(
                color: Colors.red.shade900,
                padding: const EdgeInsets.all(8),
                child: Text('You are within ${geofenceMetres.toInt()} m of restricted zone: '
                    '${inside.map((c) => c['name']).join(', ')}'));
        if (!mapsEnabled) {
          return ListView(children: [
            if (warning != null) warning,
            const ListTile(title: Text('Map view needs a Google Maps API key'), subtitle: Text('See docs/MOBILE.md')),
            for (final d in data.drones)
              ListTile(leading: const Icon(Icons.flight), title: Text(d.name), subtitle: Text('${d.latitude}, ${d.longitude}')),
            for (final c in data.cameras)
              ListTile(
                  leading: const Icon(Icons.videocam),
                  title: Text(c['name'] as String),
                  subtitle: Text('${c['location_lat']}, ${c['location_lng']}')),
          ]);
        }
        final centre = data.drones.isNotEmpty
            ? LatLng(data.drones.first.latitude, data.drones.first.longitude)
            : const LatLng(32.571, 75.121);
        return Column(children: [
          if (warning != null) warning,
          TextButton(onPressed: reload, child: const Text('Refresh positions')),
          Expanded(
            child: GoogleMap(
              initialCameraPosition: CameraPosition(target: centre, zoom: 16),
              myLocationEnabled: here != null,
              markers: {
                for (final d in data.drones)
                  Marker(
                      markerId: MarkerId('d${d.id}'),
                      position: LatLng(d.latitude, d.longitude),
                      rotation: d.heading,
                      icon: BitmapDescriptor.defaultMarkerWithHue(BitmapDescriptor.hueYellow),
                      infoWindow: InfoWindow(title: d.name, snippet: d.simulated ? 'SIMULATED' : d.status)),
                for (final c in data.cameras)
                  Marker(
                      markerId: MarkerId('c${c['id']}'),
                      position: LatLng((c['location_lat'] as num).toDouble(), (c['location_lng'] as num).toDouble()),
                      infoWindow: InfoWindow(title: c['name'] as String)),
              },
            ),
          ),
        ]);
      },
    );
  }
}
