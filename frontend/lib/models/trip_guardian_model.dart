class TripGuardianEventModel {
  final int id;
  final int rideId;
  final double monitoringScore;
  final double routeDeviationKm;
  final double normalizedDeviation;
  final int stopDurationSeconds;
  final double normalizedStop;
  final int excessDurationSeconds;
  final double normalizedDuration;
  final String eventType;
  final String userResponse; // 'PENDING', 'IM_SAFE', 'NEED_HELP'
  final DateTime createdAt;

  TripGuardianEventModel({
    required this.id,
    required this.rideId,
    required this.monitoringScore,
    this.routeDeviationKm = 0.0,
    this.normalizedDeviation = 0.0,
    this.stopDurationSeconds = 0,
    this.normalizedStop = 0.0,
    this.excessDurationSeconds = 0,
    this.normalizedDuration = 0.0,
    required this.eventType,
    required this.userResponse,
    required this.createdAt,
  });

  bool get requiresCheckin =>
      userResponse == 'PENDING' && (monitoringScore >= 0.40);

  bool get isCritical => monitoringScore >= 0.70;

  factory TripGuardianEventModel.fromJson(Map<String, dynamic> json) {
    return TripGuardianEventModel(
      id: json['id'] as int? ?? json['event_id'] as int? ?? 0,
      rideId: json['ride_id'] as int? ?? 0,
      monitoringScore: (json['monitoring_score'] as num?)?.toDouble() ?? 0.0,
      routeDeviationKm: (json['route_deviation_km'] as num?)?.toDouble() ?? 0.0,
      normalizedDeviation: (json['normalized_deviation'] as num?)?.toDouble() ?? 0.0,
      stopDurationSeconds: json['stop_duration_seconds'] as int? ?? 0,
      normalizedStop: (json['normalized_stop'] as num?)?.toDouble() ?? 0.0,
      excessDurationSeconds: json['excess_duration_seconds'] as int? ?? 0,
      normalizedDuration: (json['normalized_duration'] as num?)?.toDouble() ?? 0.0,
      eventType: json['event_type'] as String? ?? 'NORMAL_MONITORING',
      userResponse: json['user_response'] as String? ?? 'NOT_NEEDED',
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at']) ?? DateTime.now()
          : DateTime.now(),
    );
  }
}
