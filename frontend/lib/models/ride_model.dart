class RideModel {
  final int id;
  final int riderId;
  final int? driverId;
  final String pickupAddress;
  final String destinationAddress;
  final double pickupLatitude;
  final double pickupLongitude;
  final double destinationLatitude;
  final double destinationLongitude;
  final String vehicleType;
  final double estimatedDistanceKm;
  final double estimatedDurationMins;
  final double estimatedFare;
  final double? finalFare;
  final String status;
  final String? otpCode;
  final String? cancellationReason;
  final String? selectedRoutePreference;
  final String? selectedRoutePolyline;
  final bool driverDeviationDetected;
  final bool routeChangeApprovedByRider;

  // Driver details if assigned
  final String? driverName;
  final String? driverPhone;
  final String? vehicleNumber;
  final double? driverRating;
  final double? currentDriverLat;
  final double? currentDriverLng;
  final double? heading;

  final DateTime? createdAt;
  final DateTime? startedAt;
  final DateTime? completedAt;

  RideModel({
    required this.id,
    required this.riderId,
    this.driverId,
    required this.pickupAddress,
    required this.destinationAddress,
    required this.pickupLatitude,
    required this.pickupLongitude,
    required this.destinationLatitude,
    required this.destinationLongitude,
    required this.vehicleType,
    this.estimatedDistanceKm = 0.0,
    this.estimatedDurationMins = 0.0,
    required this.estimatedFare,
    this.finalFare,
    required this.status,
    this.otpCode,
    this.cancellationReason,
    this.selectedRoutePreference = 'safe_short',
    this.selectedRoutePolyline,
    this.driverDeviationDetected = false,
    this.routeChangeApprovedByRider = true,
    this.driverName,
    this.driverPhone,
    this.vehicleNumber,
    this.driverRating,
    this.currentDriverLat,
    this.currentDriverLng,
    this.heading,
    this.createdAt,
    this.startedAt,
    this.completedAt,
  });

  bool get isRequested => status == 'REQUESTED';
  bool get isDriverAssigned => status == 'DRIVER_ASSIGNED';
  bool get isDriverArriving => status == 'DRIVER_ARRIVING';
  bool get isDriverArrived => status == 'DRIVER_ARRIVED';
  bool get isOtpVerified => status == 'OTP_VERIFIED';
  bool get isInProgress => status == 'IN_PROGRESS';
  bool get isCompleted => status == 'COMPLETED';
  bool get isCancelled => status == 'CANCELLED';

  bool get isActiveTrip =>
      status != 'COMPLETED' && status != 'CANCELLED' && status != 'EXPIRED';

  factory RideModel.fromJson(Map<String, dynamic> json) {
    final driverObj = json['driver'] as Map<String, dynamic>?;
    final locObj = json['latest_location'] as Map<String, dynamic>?;

    return RideModel(
      id: json['id'] as int? ?? json['ride_id'] as int? ?? 0,
      riderId: json['rider_id'] as int? ?? 0,
      driverId: json['driver_id'] as int?,
      pickupAddress: json['pickup_address'] as String? ?? 'Pickup',
      destinationAddress: json['destination_address'] as String? ?? 'Destination',
      pickupLatitude: (json['pickup_latitude'] as num?)?.toDouble() ?? 12.9716,
      pickupLongitude: (json['pickup_longitude'] as num?)?.toDouble() ?? 77.5946,
      destinationLatitude: (json['destination_latitude'] as num?)?.toDouble() ?? 12.9352,
      destinationLongitude: (json['destination_longitude'] as num?)?.toDouble() ?? 77.6245,
      vehicleType: json['vehicle_type'] as String? ?? 'auto',
      estimatedDistanceKm: (json['estimated_distance_km'] as num?)?.toDouble() ?? 0.0,
      estimatedDurationMins: (json['estimated_duration_mins'] as num?)?.toDouble() ?? 0.0,
      estimatedFare: (json['estimated_fare'] as num?)?.toDouble() ?? 0.0,
      finalFare: (json['final_fare'] as num?)?.toDouble(),
      status: json['status'] as String? ?? 'REQUESTED',
      otpCode: json['otp_code'] as String?,
      cancellationReason: json['cancellation_reason'] as String?,
      selectedRoutePreference: json['selected_route_preference'] as String? ?? 'safe_short',
      selectedRoutePolyline: json['selected_route_polyline'] as String?,
      driverDeviationDetected: json['driver_deviation_detected'] as bool? ?? false,
      routeChangeApprovedByRider: json['route_change_approved_by_rider'] as bool? ?? true,
      driverName: driverObj != null ? driverObj['full_name'] as String? : null,
      driverPhone: driverObj != null ? driverObj['phone'] as String? : null,
      vehicleNumber: driverObj != null ? driverObj['vehicle_number'] as String? : null,
      driverRating: driverObj != null ? (driverObj['rating'] as num?)?.toDouble() : null,
      currentDriverLat: locObj != null
          ? (locObj['latitude'] as num?)?.toDouble()
          : (driverObj != null ? (driverObj['current_latitude'] as num?)?.toDouble() : null),
      currentDriverLng: locObj != null
          ? (locObj['longitude'] as num?)?.toDouble()
          : (driverObj != null ? (driverObj['current_longitude'] as num?)?.toDouble() : null),
      heading: locObj != null ? (locObj['heading'] as num?)?.toDouble() : null,
      createdAt: json['created_at'] != null ? DateTime.tryParse(json['created_at']) : null,
      startedAt: json['started_at'] != null ? DateTime.tryParse(json['started_at']) : null,
      completedAt: json['completed_at'] != null ? DateTime.tryParse(json['completed_at']) : null,
    );
  }

  RideModel copyWith({
    String? status,
    String? otpCode,
    double? currentDriverLat,
    double? currentDriverLng,
    double? heading,
    double? finalFare,
    String? driverName,
    String? vehicleNumber,
    double? driverRating,
    bool? driverDeviationDetected,
    bool? routeChangeApprovedByRider,
  }) {
    return RideModel(
      id: id,
      riderId: riderId,
      driverId: driverId,
      pickupAddress: pickupAddress,
      destinationAddress: destinationAddress,
      pickupLatitude: pickupLatitude,
      pickupLongitude: pickupLongitude,
      destinationLatitude: destinationLatitude,
      destinationLongitude: destinationLongitude,
      vehicleType: vehicleType,
      estimatedDistanceKm: estimatedDistanceKm,
      estimatedDurationMins: estimatedDurationMins,
      estimatedFare: estimatedFare,
      finalFare: finalFare ?? this.finalFare,
      status: status ?? this.status,
      otpCode: otpCode ?? this.otpCode,
      cancellationReason: cancellationReason,
      selectedRoutePreference: selectedRoutePreference,
      selectedRoutePolyline: selectedRoutePolyline,
      driverDeviationDetected: driverDeviationDetected ?? this.driverDeviationDetected,
      routeChangeApprovedByRider: routeChangeApprovedByRider ?? this.routeChangeApprovedByRider,
      driverName: driverName ?? this.driverName,
      driverPhone: driverPhone,
      vehicleNumber: vehicleNumber ?? this.vehicleNumber,
      driverRating: driverRating ?? this.driverRating,
      currentDriverLat: currentDriverLat ?? this.currentDriverLat,
      currentDriverLng: currentDriverLng ?? this.currentDriverLng,
      heading: heading ?? this.heading,
      createdAt: createdAt,
      startedAt: startedAt,
      completedAt: completedAt,
    );
  }
}
