import 'package:flutter/foundation.dart';
import '../core/constants/api_constants.dart';
import '../models/admin_metrics_model.dart';
import '../services/api_service.dart';

class AdminRepository extends ChangeNotifier {
  AdminMetricsModel? _metrics;
  List<Map<String, dynamic>> _pendingApplications = [];
  List<Map<String, dynamic>> _verificationQueue = [];
  List<Map<String, dynamic>> _activeRides = [];
  bool _isLoading = false;

  AdminMetricsModel? get metrics => _metrics;
  List<Map<String, dynamic>> get pendingApplications => _pendingApplications;
  List<Map<String, dynamic>> get verificationQueue => _verificationQueue;
  List<Map<String, dynamic>> get activeRides => _activeRides;
  bool get isLoading => _isLoading;

  Future<void> fetchDashboardMetrics() async {
    _isLoading = true;
    notifyListeners();

    try {
      final res = await ApiService.get(ApiConstants.adminMetrics);
      _metrics = AdminMetricsModel.fromJson(res as Map<String, dynamic>);
      _isLoading = false;
      notifyListeners();
    } catch (e) {
      _isLoading = false;
      debugPrint('Error fetching admin metrics: $e');
      notifyListeners();
    }
  }

  Future<void> fetchPendingApplications() async {
    try {
      final res = await ApiService.get(
        ApiConstants.driverApplications,
        queryParams: {'status_filter': 'pending'},
      );
      if (res is List) {
        _pendingApplications = List<Map<String, dynamic>>.from(res);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching pending applications: $e');
    }
  }

  Future<bool> reviewApplication(int appId, String status, {String? reason}) async {
    try {
      await ApiService.post(
        '/api/v1/drivers/applications/$appId/review',
        body: {'status': status, 'rejection_reason': reason},
      );
      await fetchPendingApplications();
      await fetchDashboardMetrics();
      return true;
    } catch (e) {
      debugPrint('Error reviewing application: $e');
      return false;
    }
  }

  Future<void> fetchVerificationQueue() async {
    try {
      final res = await ApiService.get(ApiConstants.verificationAdminQueue);
      if (res is List) {
        _verificationQueue = List<Map<String, dynamic>>.from(res);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching verification queue: $e');
    }
  }

  Future<bool> reviewVerification(int recordId, String status, {String? notes}) async {
    try {
      await ApiService.post(
        '/api/v1/verification/admin/$recordId/review',
        body: {'status': status, 'review_notes': notes},
      );
      await fetchVerificationQueue();
      await fetchDashboardMetrics();
      return true;
    } catch (e) {
      debugPrint('Error reviewing verification: $e');
      return false;
    }
  }

  Future<void> fetchActiveRides() async {
    try {
      final res = await ApiService.get(ApiConstants.adminActiveRides);
      if (res is List) {
        _activeRides = List<Map<String, dynamic>>.from(res);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching active rides: $e');
    }
  }
}
