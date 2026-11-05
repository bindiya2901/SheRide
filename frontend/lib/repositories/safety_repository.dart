import 'package:flutter/foundation.dart';
import '../core/constants/api_constants.dart';
import '../models/emergency_model.dart';
import '../models/trip_guardian_model.dart';
import '../services/api_service.dart';

class SafetyRepository extends ChangeNotifier {
  List<EmergencyContactModel> _emergencyContacts = [];
  List<EmergencyEventModel> _sosHistory = [];
  Map<String, dynamic>? _verificationStatus;

  bool _isLoading = false;
  String? _errorMessage;

  List<EmergencyContactModel> get emergencyContacts => _emergencyContacts;
  List<EmergencyEventModel> get sosHistory => _sosHistory;
  Map<String, dynamic>? get verificationStatus => _verificationStatus;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;

  Future<void> fetchEmergencyContacts() async {
    try {
      final res = await ApiService.get(ApiConstants.emergencyContacts);
      if (res is List) {
        _emergencyContacts = res.map((c) => EmergencyContactModel.fromJson(c)).toList();
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching emergency contacts: $e');
    }
  }

  Future<bool> addEmergencyContact({
    required String name,
    required String relationship,
    required String phoneNumber,
  }) async {
    try {
      await ApiService.post(
        ApiConstants.emergencyContacts,
        body: {'name': name, 'relationship': relationship, 'phone_number': phoneNumber},
      );
      await fetchEmergencyContacts();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> deleteEmergencyContact(int id) async {
    try {
      await ApiService.delete('${ApiConstants.emergencyContacts}/$id');
      await fetchEmergencyContacts();
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<Map<String, dynamic>> triggerSOS({
    int? rideId,
    double? latitude,
    double? longitude,
    String? notes,
  }) async {
    _isLoading = true;
    notifyListeners();

    try {
      final res = await ApiService.post(
        ApiConstants.sos,
        body: {
          'ride_id': rideId,
          'latitude': latitude,
          'longitude': longitude,
          'notes': notes ?? 'Immediate SOS Emergency Triggered',
        },
      );
      _isLoading = false;
      notifyListeners();
      return res as Map<String, dynamic>;
    } catch (e) {
      _isLoading = false;
      _errorMessage = e.toString();
      notifyListeners();
      rethrow;
    }
  }

  Future<void> fetchSOSHistory() async {
    try {
      final res = await ApiService.get(ApiConstants.sosHistory);
      if (res is List) {
        _sosHistory = res.map((e) => EmergencyEventModel.fromJson(e)).toList();
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching SOS history: $e');
    }
  }

  Future<TripGuardianEventModel> evaluateTripGuardian({
    required int rideId,
    required double routeDeviationKm,
    required int stopDurationSeconds,
    required int excessDurationSeconds,
  }) async {
    final res = await ApiService.post(
      ApiConstants.tripGuardianEvaluate,
      body: {
        'ride_id': rideId,
        'route_deviation_km': routeDeviationKm,
        'stop_duration_seconds': stopDurationSeconds,
        'excess_duration_seconds': excessDurationSeconds,
      },
    );
    return TripGuardianEventModel.fromJson(res as Map<String, dynamic>);
  }

  Future<bool> respondToCheckin(int eventId, String response) async {
    try {
      await ApiService.post(
        '/api/v1/safety/trip-guardian/$eventId/respond',
        body: {'response': response},
      );
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<Map<String, dynamic>> submitVerification({
    required String documentType,
    required String documentUrl,
    required bool consentGiven,
  }) async {
    final res = await ApiService.post(
      ApiConstants.verificationSubmit,
      body: {
        'document_type': documentType,
        'document_url': documentUrl,
        'consent_given': consentGiven,
      },
    );
    await fetchVerificationStatus();
    return res as Map<String, dynamic>;
  }

  Future<void> fetchVerificationStatus() async {
    try {
      final res = await ApiService.get(ApiConstants.verificationStatus);
      _verificationStatus = res as Map<String, dynamic>;
      notifyListeners();
    } catch (e) {
      debugPrint('Error fetching verification status: $e');
    }
  }
}
