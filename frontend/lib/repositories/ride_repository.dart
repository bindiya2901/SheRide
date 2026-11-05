import 'dart:async';
import 'package:flutter/foundation.dart';
import '../core/constants/api_constants.dart';
import '../models/ride_model.dart';
import '../models/trip_guardian_model.dart';
import '../services/api_service.dart';
import '../services/realtime_service.dart';

class RideRepository extends ChangeNotifier {
  final RealtimeService realtimeService = RealtimeService();

  RideModel? _activeRide;
  List<Map<String, dynamic>> _availableRides = [];
  TripGuardianEventModel? _pendingGuardianAlert;

  Timer? _activeRideSyncTimer;
  Timer? _availableRidesPollingTimer;

  bool _isLoading = false;
  String? _errorMessage;

  RideModel? get activeRide => _activeRide;
  List<Map<String, dynamic>> get availableRides => _availableRides;
  TripGuardianEventModel? get pendingGuardianAlert => _pendingGuardianAlert;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;

  RideRepository() {
    _initRealtimeListeners();
  }

  void _initRealtimeListeners() {
    // 1. WebSocket Live Driver Coordinates
    realtimeService.onLocationUpdate = (lat, lng, heading) {
      if (_activeRide != null) {
        _activeRide = _activeRide!.copyWith(
          currentDriverLat: lat,
          currentDriverLng: lng,
          heading: heading,
        );
        notifyListeners();
      }
    };

    // 2. WebSocket Real-time Status Transitions
    realtimeService.onStatusUpdate = (newStatus, data) {
      if (_activeRide != null) {
        _activeRide = _activeRide!.copyWith(
          status: newStatus,
          driverName: data['driver_name'] ?? _activeRide!.driverName,
          vehicleNumber: data['vehicle_number'] ?? _activeRide!.vehicleNumber,
          driverRating: (data['rating'] as num?)?.toDouble() ?? _activeRide!.driverRating,
          finalFare: (data['final_fare'] as num?)?.toDouble() ?? _activeRide!.finalFare,
        );
        // Refresh full details to sync OTP if driver assigned
        if (newStatus == 'DRIVER_ASSIGNED' && _activeRide!.otpCode == null) {
          fetchRideDetails(_activeRide!.id);
        }
        notifyListeners();
      }
    };

    // 3. WebSocket Trip Guardian Safety Alerts
    realtimeService.onTripGuardianAlert = (alert) {
      _pendingGuardianAlert = alert;
      notifyListeners();
    };
  }

  void startActiveRideAutoSync(int rideId) {
    _activeRideSyncTimer?.cancel();
    // Connect WebSocket
    realtimeService.connectToRide(rideId);

    // Complementary auto-sync timer (every 2.5s) to guarantee zero desync
    _activeRideSyncTimer = Timer.periodic(const Duration(milliseconds: 2500), (_) async {
      if (_activeRide != null && _activeRide!.isActiveTrip) {
        try {
          final updated = await fetchRideDetails(rideId);
          _activeRide = updated;
          notifyListeners();
        } catch (_) {}
      } else {
        _activeRideSyncTimer?.cancel();
      }
    });
  }

  void startAvailableRidesPolling() {
    _availableRidesPollingTimer?.cancel();
    fetchAvailableRides();
    _availableRidesPollingTimer = Timer.periodic(const Duration(seconds: 3), (_) {
      fetchAvailableRides();
    });
  }

  void stopAvailableRidesPolling() {
    _availableRidesPollingTimer?.cancel();
    _availableRidesPollingTimer = null;
  }

  void dismissGuardianAlert() {
    _pendingGuardianAlert = null;
    notifyListeners();
  }

  Future<Map<String, dynamic>> estimateFare({
    required String vehicleType,
    required double pickupLat,
    required double pickupLng,
    required double destLat,
    required double destLng,
  }) async {
    final res = await ApiService.post(
      ApiConstants.estimateFare,
      body: {
        'vehicle_type': vehicleType,
        'pickup_latitude': pickupLat,
        'pickup_longitude': pickupLng,
        'destination_latitude': destLat,
        'destination_longitude': destLng,
      },
    );
    return res as Map<String, dynamic>;
  }

  Future<RideModel?> createRide({
    required String pickupAddress,
    required String destinationAddress,
    required double pickupLat,
    required double pickupLng,
    required double destLat,
    required double destLng,
    required String vehicleType,
    String selectedRoutePreference = 'safe_short',
    String? selectedRoutePolyline,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final res = await ApiService.post(
        ApiConstants.createRide,
        body: {
          'pickup_address': pickupAddress,
          'destination_address': destinationAddress,
          'pickup_latitude': pickupLat,
          'pickup_longitude': pickupLng,
          'destination_latitude': destLat,
          'destination_longitude': destLng,
          'vehicle_type': vehicleType,
          'selected_route_preference': selectedRoutePreference,
          'selected_route_polyline': selectedRoutePolyline,
        },
      );

      final int rideId = res['ride_id'];
      final fullRide = await fetchRideDetails(rideId);
      _activeRide = fullRide;

      startActiveRideAutoSync(rideId);

      _isLoading = false;
      notifyListeners();
      return _activeRide;
    } catch (e) {
      _isLoading = false;
      _errorMessage = e.toString();
      notifyListeners();
      return null;
    }
  }

  Future<void> fetchAvailableRides() async {
    try {
      final res = await ApiService.get(ApiConstants.availableRides);
      if (res is List) {
        _availableRides = List<Map<String, dynamic>>.from(res);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching available rides: $e');
    }
  }

  Future<bool> acceptRide(int rideId) async {
    _isLoading = true;
    notifyListeners();

    try {
      await ApiService.post('/api/v1/rides/$rideId/accept');
      final fullRide = await fetchRideDetails(rideId);
      _activeRide = fullRide;
      startActiveRideAutoSync(rideId);

      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _isLoading = false;
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> markDriverArrived(int rideId) async {
    try {
      await ApiService.post('/api/v1/rides/$rideId/arrived');
      _activeRide = _activeRide?.copyWith(status: 'DRIVER_ARRIVED');
      notifyListeners();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> verifyOtp(int rideId, String otpCode) async {
    try {
      await ApiService.post('/api/v1/rides/$rideId/verify-otp', body: {'otp_code': otpCode});
      _activeRide = _activeRide?.copyWith(status: 'IN_PROGRESS');
      notifyListeners();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> updateDriverLocation(int rideId, double lat, double lng, {double heading = 0.0}) async {
    try {
      await ApiService.post(
        '/api/v1/rides/$rideId/location',
        body: {'latitude': lat, 'longitude': lng, 'heading': heading},
      );
      _activeRide = _activeRide?.copyWith(
        currentDriverLat: lat,
        currentDriverLng: lng,
        heading: heading,
      );
      notifyListeners();
    } catch (e) {
      debugPrint('Error posting driver location: $e');
    }
  }

  Future<bool> completeRide(int rideId) async {
    try {
      final res = await ApiService.post('/api/v1/rides/$rideId/complete');
      _activeRide = _activeRide?.copyWith(
        status: 'COMPLETED',
        finalFare: (res['final_fare'] as num?)?.toDouble(),
      );
      _activeRideSyncTimer?.cancel();
      notifyListeners();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> cancelRide(int rideId, {String reason = 'Cancelled'}) async {
    try {
      await ApiService.post('/api/v1/rides/$rideId/cancel', body: {'reason': reason});
      _activeRide = _activeRide?.copyWith(status: 'CANCELLED');
      _activeRideSyncTimer?.cancel();
      realtimeService.disconnect();
      notifyListeners();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> requestRouteChange(int rideId, {required String reason, double extraKm = 0.0}) async {
    try {
      await ApiService.post('/api/v1/rides/$rideId/request-route-change', body: {
        'reason': reason,
        'estimated_extra_km': extraKm,
      });
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> approveRouteChange(int rideId, {required bool approved, String? notes}) async {
    try {
      await ApiService.post('/api/v1/rides/$rideId/approve-route-change', body: {
        'approved': approved,
        'notes': notes,
      });
      await fetchRideDetails(rideId);
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<RideModel> fetchRideDetails(int rideId) async {
    final res = await ApiService.get('/api/v1/rides/$rideId');
    final ride = RideModel.fromJson(res as Map<String, dynamic>);
    _activeRide = ride;
    return ride;
  }

  void clearActiveRide() {
    _activeRideSyncTimer?.cancel();
    realtimeService.disconnect();
    _activeRide = null;
    _pendingGuardianAlert = null;
    notifyListeners();
  }
}
