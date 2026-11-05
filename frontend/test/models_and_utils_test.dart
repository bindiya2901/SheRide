import 'package:flutter_test/flutter_test.dart';
import 'package:sheride_app/core/utils/geo_utils.dart';
import 'package:sheride_app/models/admin_metrics_model.dart';
import 'package:sheride_app/models/ride_model.dart';
import 'package:sheride_app/models/trip_guardian_model.dart';
import 'package:sheride_app/models/user_model.dart';

void main() {
  group('SheRide Mathematical Formulas and Model Tests', () {
    test('Haversine distance calculation matches expected geometric distance', () {
      // Indiranagar, Bangalore (12.9716, 77.5946) to Koramangala (12.9352, 77.6245)
      final distanceKm = GeoUtils.haversineDistanceKm(12.9716, 77.5946, 12.9352, 77.6245);
      expect(distanceKm, greaterThan(4.0));
      expect(distanceKm, lessThan(6.0));
      expect(GeoUtils.formatDistance(distanceKm), contains('km'));
    });

    test('Trip Guardian Heuristic Score Calculation: R = wd*Dn + ws*Sn + wt*Tn', () {
      const double wd = 0.5;
      const double ws = 0.3;
      const double wt = 0.2;

      // Case: dn = 0.6, sn = 0.5, tn = 0.5
      // R = 0.5*(0.6) + 0.3*(0.5) + 0.2*(0.5) = 0.30 + 0.15 + 0.10 = 0.55
      const double dn = 0.6;
      const double sn = 0.5;
      const double tn = 0.5;
      final double score = (wd * dn) + (ws * sn) + (wt * tn);

      final event = TripGuardianEventModel(
        id: 1,
        rideId: 101,
        monitoringScore: score,
        routeDeviationKm: 1.2,
        normalizedDeviation: dn,
        stopDurationSeconds: 300,
        normalizedStop: sn,
        excessDurationSeconds: 450,
        normalizedDuration: tn,
        eventType: 'CHECKIN_REQUIRED',
        userResponse: 'PENDING',
        createdAt: DateTime.now(),
      );

      expect(event.monitoringScore, closeTo(0.55, 0.001));
      expect(event.requiresCheckin, isTrue);
      expect(event.isCritical, isFalse);
    });

    test('Identity Verification Experimental Score: V = w1*F + w2*D + w3*G', () {
      const double w1 = 0.5;
      const double w2 = 0.3;
      const double w3 = 0.2;

      const double F = 0.92;
      const double D = 0.95;
      const double G = 1.0;

      final double V = (w1 * F) + (w2 * D) + (w3 * G);
      expect(V, closeTo(0.945, 0.001));
    });

    test('RideModel state transitions and deserialization', () {
      final ride = RideModel.fromJson({
        'id': 42,
        'rider_id': 10,
        'driver_id': 20,
        'pickup_address': 'MG Road Metro',
        'destination_address': 'Indiranagar',
        'pickup_latitude': 12.9750,
        'pickup_longitude': 77.6050,
        'destination_latitude': 12.9780,
        'destination_longitude': 77.6400,
        'vehicle_type': 'auto',
        'estimated_fare': 65.0,
        'status': 'DRIVER_ASSIGNED',
        'otp_code': '4821',
        'driver': {
          'full_name': 'Priya Patel',
          'vehicle_number': 'KA-01-EQ-4421',
          'rating': 4.95,
        },
      });

      expect(ride.id, 42);
      expect(ride.isDriverAssigned, isTrue);
      expect(ride.isInProgress, isFalse);
      expect(ride.otpCode, '4821');
      expect(ride.driverName, 'Priya Patel');
    });

    test('AdminMetricsModel parses performance formulas correctly', () {
      final json = {
        'user_metrics': {
          'total_users': 150,
          'total_riders': 120,
          'total_drivers': 30,
          'active_online_drivers': 12,
        },
        'ride_metrics': {
          'total_rides': 250,
          'active_rides': 8,
          'completed_rides': 200,
          'accepted_rides': 220,
        },
        'performance_formulas': {
          'ride_completion_rate': {
            'formula': 'Completion Rate = (Completed Rides / Eligible Accepted Rides) * 100',
            'value': 90.91,
            'display': '90.91%',
          },
          'synchronization_efficiency': {
            'formula': 'S = (Ns / Nt) * 100',
            'value': 99.4,
            'display': '99.4%',
          },
          'average_response_time': {
            'formula': 'Tavg = (1/N) * sum(Ti)',
            'value_ms': 14.2,
            'display': '14.2 ms',
          },
        },
      };

      final metrics = AdminMetricsModel.fromJson(json);
      expect(metrics.totalUsers, 150);
      expect(metrics.rideCompletionRateDisplay, '90.91%');
      expect(metrics.syncEfficiencyDisplay, '99.4%');
      expect(metrics.avgResponseTimeDisplay, '14.2 ms');
    });

    test('UserModel role validation', () {
      final rider = UserModel(id: 1, fullName: 'Ananya', email: 'a@s.com', phone: '123', role: 'rider');
      final driver = UserModel(id: 2, fullName: 'Priya', email: 'p@s.com', phone: '456', role: 'driver');
      final admin = UserModel(id: 3, fullName: 'Admin', email: 'adm@s.com', phone: '789', role: 'admin');

      expect(rider.isRider, isTrue);
      expect(rider.isDriver, isFalse);
      expect(driver.isDriver, isTrue);
      expect(admin.isAdmin, isTrue);
    });
  });
}
