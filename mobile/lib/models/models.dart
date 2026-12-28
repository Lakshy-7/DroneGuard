typedef Json = Map<String, dynamic>;

double _num(dynamic v) => (v as num?)?.toDouble() ?? 0;

class AlertItem {
  AlertItem.fromJson(Json j)
      : id = j['id'] as int,
        type = j['alert_type'] as String,
        severity = j['severity'] as String,
        status = j['status'] as String,
        source = j['source'] as String? ?? '',
        description = j['description'] as String? ?? '',
        confidence = (j['confidence'] as num?)?.toDouble(),
        simulated = j['is_simulated'] == true,
        createdAt = j['created_at'] as String;

  final int id;
  final String type, severity, status, source, description, createdAt;
  final double? confidence;
  final bool simulated;
}

class Incident {
  Incident.fromJson(Json j)
      : raw = j,
        id = j['id'] as int,
        title = j['title'] as String,
        severity = j['severity'] as String,
        status = j['status'] as String,
        description = j['description'] as String? ?? '',
        events = ((j['events'] as List?) ?? []).cast<Json>();

  final Json raw;
  final int id;
  final String title, severity, status, description;
  final List<Json> events;
}

class Drone {
  Drone.fromJson(Json j)
      : id = j['id'] as int,
        name = j['name'] as String,
        status = j['status'] as String,
        flightState = j['flight_state'] as String? ?? '',
        latitude = _num(j['latitude']),
        longitude = _num(j['longitude']),
        altitude = _num(j['altitude']),
        battery = _num(j['battery_level']),
        heading = _num(j['heading']),
        simulated = j['simulated'] == true;

  final int id;
  final String name, status, flightState;
  final double latitude, longitude, altitude, battery, heading;
  final bool simulated;
}
