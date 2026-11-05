class AdminMetricsModel {
  final int totalUsers;
  final int totalRiders;
  final int totalDrivers;
  final int activeOnlineDrivers;
  final int pendingDriverApplications;
  final int pendingIdVerifications;

  final int totalRides;
  final int activeRides;
  final int completedRides;
  final int cancelledRides;
  final int acceptedRides;

  final int totalEmergencyEvents;
  final int activeSosAlerts;
  final int tripGuardianEvents;
  final int reportedPosts;

  final String rideCompletionRateDisplay;
  final String syncEfficiencyDisplay;
  final String avgResponseTimeDisplay;

  final double totalRevenueInr;

  AdminMetricsModel({
    required this.totalUsers,
    required this.totalRiders,
    required this.totalDrivers,
    required this.activeOnlineDrivers,
    required this.pendingDriverApplications,
    required this.pendingIdVerifications,
    required this.totalRides,
    required this.activeRides,
    required this.completedRides,
    required this.cancelledRides,
    required this.acceptedRides,
    required this.totalEmergencyEvents,
    required this.activeSosAlerts,
    required this.tripGuardianEvents,
    required this.reportedPosts,
    required this.rideCompletionRateDisplay,
    required this.syncEfficiencyDisplay,
    required this.avgResponseTimeDisplay,
    required this.totalRevenueInr,
  });

  factory AdminMetricsModel.fromJson(Map<String, dynamic> json) {
    final userM = json['user_metrics'] as Map<String, dynamic>? ?? {};
    final rideM = json['ride_metrics'] as Map<String, dynamic>? ?? {};
    final safetyM = json['safety_metrics'] as Map<String, dynamic>? ?? {};
    final formulas = json['performance_formulas'] as Map<String, dynamic>? ?? {};
    final finM = json['financial_metrics'] as Map<String, dynamic>? ?? {};

    return AdminMetricsModel(
      totalUsers: userM['total_users'] as int? ?? 0,
      totalRiders: userM['total_riders'] as int? ?? 0,
      totalDrivers: userM['total_drivers'] as int? ?? 0,
      activeOnlineDrivers: userM['active_online_drivers'] as int? ?? 0,
      pendingDriverApplications: userM['pending_driver_applications'] as int? ?? 0,
      pendingIdVerifications: userM['pending_id_verifications'] as int? ?? 0,
      totalRides: rideM['total_rides'] as int? ?? 0,
      activeRides: rideM['active_rides'] as int? ?? 0,
      completedRides: rideM['completed_rides'] as int? ?? 0,
      cancelledRides: rideM['cancelled_rides'] as int? ?? 0,
      acceptedRides: rideM['accepted_rides'] as int? ?? 0,
      totalEmergencyEvents: safetyM['total_emergency_events'] as int? ?? 0,
      activeSosAlerts: safetyM['active_sos_alerts'] as int? ?? 0,
      tripGuardianEvents: safetyM['trip_guardian_events'] as int? ?? 0,
      reportedPosts: safetyM['reported_community_posts'] as int? ?? 0,
      rideCompletionRateDisplay:
          (formulas['ride_completion_rate'] as Map<String, dynamic>?)?['display'] as String? ?? 'N/A',
      syncEfficiencyDisplay:
          (formulas['synchronization_efficiency'] as Map<String, dynamic>?)?['display'] as String? ?? '100%',
      avgResponseTimeDisplay:
          (formulas['average_response_time'] as Map<String, dynamic>?)?['display'] as String? ?? 'N/A',
      totalRevenueInr: (finM['total_revenue_inr'] as num?)?.toDouble() ?? 0.0,
    );
  }
}
