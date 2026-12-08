import 'package:flutter/foundation.dart';

class ApiConstants {
  /// Build/run-time override so a Flutter build can target any deployment, e.g.
  ///   flutter build web --dart-define=SHERIDE_API_BASE_URL=https://ujkdncunau.dev.ap-jt.com
  ///   flutter run -d chrome --dart-define=SHERIDE_API_BASE_URL=http://127.0.0.1:8000
  static const String _envBaseUrl = String.fromEnvironment('SHERIDE_API_BASE_URL');

  // Defaults are local development targets only: Android emulator reaches the
  // host through 10.0.2.2, everything else uses loopback.
  static String get baseUrl {
    if (_envBaseUrl.isNotEmpty) {
      return _envBaseUrl;
    }
    if (kIsWeb) {
      return 'http://127.0.0.1:8000';
    }
    if (defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000';
    }
    return 'http://127.0.0.1:8000';
  }

  static String get wsUrl {
    final base = baseUrl.replaceFirst('http://', 'ws://').replaceFirst('https://', 'wss://');
    return '$base/api/v1/rides/ws';
  }

  // Auth endpoints
  static const String register = '/api/v1/auth/register';
  static const String login = '/api/v1/auth/login';
  static const String me = '/api/v1/auth/me';
  static const String profile = '/api/v1/auth/profile';

  // Driver endpoints
  static const String driverApply = '/api/v1/drivers/apply';
  static const String driverMe = '/api/v1/drivers/me';
  static const String driverToggleOnline = '/api/v1/drivers/toggle-online';
  static const String driverApplications = '/api/v1/drivers/applications';

  // Rides endpoints
  static const String estimateFare = '/api/v1/rides/estimate-fare';
  static const String createRide = '/api/v1/rides/';
  static const String availableRides = '/api/v1/rides/available';

  // Safety endpoints
  static const String tripGuardianEvaluate = '/api/v1/safety/trip-guardian/evaluate';
  static const String emergencyContacts = '/api/v1/safety/emergency-contacts';
  static const String sos = '/api/v1/safety/sos';
  static const String sosHistory = '/api/v1/safety/sos/history';

  // Verification endpoints
  static const String verificationSubmit = '/api/v1/verification/submit';
  static const String verificationStatus = '/api/v1/verification/status';
  static const String verificationAdminQueue = '/api/v1/verification/admin/queue';

  // Payments endpoints
  static const String paymentCreateOrder = '/api/v1/payments/create-order';
  static const String paymentVerify = '/api/v1/payments/verify';

  // AI & Community & Education
  static const String aiChat = '/api/v1/ai/chat';
  static const String communityTribes = '/api/v1/community/tribes';
  static const String communityPosts = '/api/v1/community/posts';
  static const String drivingLessons = '/api/v1/education/lessons';
  static const String shefixArticles = '/api/v1/education/shefix/articles';

  // Admin endpoints
  static const String adminMetrics = '/api/v1/admin/metrics';
  static const String adminActiveRides = '/api/v1/admin/active-rides';
  static const String adminAuditLogs = '/api/v1/admin/audit-logs';
}
