import 'package:droneguard_mobile/models/models.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('alert parses API JSON and keeps the simulated flag', () {
    final alert = AlertItem.fromJson({
      'id': 1, 'alert_type': 'weapon', 'severity': 'HIGH', 'status': 'NEW', 'source': 'Gate',
      'description': 'x', 'confidence': 0.8, 'is_simulated': true, 'created_at': '2026-01-01T00:00:00Z',
    });
    expect(alert.simulated, isTrue);
    expect(alert.confidence, 0.8);
  });
}
