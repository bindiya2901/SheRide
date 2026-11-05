class EmergencyContactModel {
  final int id;
  final String name;
  final String relationship;
  final String phoneNumber;
  final bool isActive;

  EmergencyContactModel({
    required this.id,
    required this.name,
    required this.relationship,
    required this.phoneNumber,
    this.isActive = true,
  });

  factory EmergencyContactModel.fromJson(Map<String, dynamic> json) {
    return EmergencyContactModel(
      id: json['id'] as int? ?? 0,
      name: json['name'] as String? ?? 'Contact',
      relationship: json['relationship'] as String? ?? 'Guardian',
      phoneNumber: json['phone_number'] as String? ?? '',
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}

class EmergencyEventModel {
  final int id;
  final int userId;
  final String userName;
  final String userPhone;
  final int? rideId;
  final double? latitude;
  final double? longitude;
  final String eventType;
  final String status;
  final String deliveryStatus;
  final String? notes;
  final DateTime createdAt;

  EmergencyEventModel({
    required this.id,
    required this.userId,
    required this.userName,
    required this.userPhone,
    this.rideId,
    this.latitude,
    this.longitude,
    required this.eventType,
    required this.status,
    required this.deliveryStatus,
    this.notes,
    required this.createdAt,
  });

  factory EmergencyEventModel.fromJson(Map<String, dynamic> json) {
    return EmergencyEventModel(
      id: json['id'] as int? ?? json['event_id'] as int? ?? 0,
      userId: json['user_id'] as int? ?? 0,
      userName: json['user_name'] as String? ?? 'User',
      userPhone: json['user_phone'] as String? ?? '',
      rideId: json['ride_id'] as int?,
      latitude: (json['latitude'] as num?)?.toDouble(),
      longitude: (json['longitude'] as num?)?.toDouble(),
      eventType: json['event_type'] as String? ?? 'SOS_BUTTON',
      status: json['status'] as String? ?? 'TRIGGERED',
      deliveryStatus: json['delivery_status'] as String? ?? 'TEST_MODE',
      notes: json['notes'] as String?,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at']) ?? DateTime.now()
          : DateTime.now(),
    );
  }
}
