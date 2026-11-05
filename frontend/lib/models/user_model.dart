class UserModel {
  final int id;
  final String fullName;
  final String email;
  final String phone;
  final String role; // 'rider', 'driver', 'admin'
  final bool isVerified;
  final String? emergencyContactPhone;
  final String? token;

  UserModel({
    required this.id,
    required this.fullName,
    required this.email,
    required this.phone,
    required this.role,
    this.isVerified = false,
    this.emergencyContactPhone,
    this.token,
  });

  bool get isRider => role == 'rider';
  bool get isDriver => role == 'driver';
  bool get isAdmin => role == 'admin';

  factory UserModel.fromJson(Map<String, dynamic> json, {String? token}) {
    return UserModel(
      id: json['id'] as int,
      fullName: json['full_name'] as String? ?? 'User',
      email: json['email'] as String? ?? '',
      phone: json['phone'] as String? ?? '',
      role: json['role'] as String? ?? 'rider',
      isVerified: json['is_verified'] as bool? ?? false,
      emergencyContactPhone: json['emergency_contact_phone'] as String?,
      token: token,
    );
  }

  Map<String, dynamic> toJson() {
    return {
      'id': id,
      'full_name': fullName,
      'email': email,
      'phone': phone,
      'role': role,
      'is_verified': isVerified,
      'emergency_contact_phone': emergencyContactPhone,
    };
  }

  UserModel copyWith({
    String? fullName,
    String? phone,
    String? role,
    bool? isVerified,
    String? emergencyContactPhone,
    String? token,
  }) {
    return UserModel(
      id: id,
      fullName: fullName ?? this.fullName,
      email: email,
      phone: phone ?? this.phone,
      role: role ?? this.role,
      isVerified: isVerified ?? this.isVerified,
      emergencyContactPhone: emergencyContactPhone ?? this.emergencyContactPhone,
      token: token ?? this.token,
    );
  }
}
