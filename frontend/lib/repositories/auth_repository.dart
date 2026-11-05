import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../core/constants/api_constants.dart';
import '../models/user_model.dart';
import '../services/api_service.dart';

class AuthRepository extends ChangeNotifier {
  UserModel? _currentUser;
  bool _isLoading = false;
  String? _errorMessage;

  UserModel? get currentUser => _currentUser;
  bool get isAuthenticated => _currentUser != null;
  bool get isLoading => _isLoading;
  String? get errorMessage => _errorMessage;

  static const String _userPrefsKey = 'sheride_user_data';

  AuthRepository() {
    loadSavedSession();
  }

  Future<void> loadSavedSession() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final userString = prefs.getString(_userPrefsKey);
      final token = await ApiService.getToken();

      if (userString != null && token != null) {
        final Map<String, dynamic> userMap = jsonDecode(userString);
        _currentUser = UserModel.fromJson(userMap, token: token);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error restoring session: $e');
    }
  }

  Future<Map<String, dynamic>> register({
    required String fullName,
    required String email,
    required String phone,
    required String password,
    String role = 'rider',
    String? emergencyContactPhone,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final response = await ApiService.post(
        ApiConstants.register,
        body: {
          'full_name': fullName,
          'email': email,
          'phone': phone,
          'password': password,
          'role': role,
          'emergency_contact_phone': emergencyContactPhone,
        },
      );

      _isLoading = false;

      // If user was pre-verified (e.g. admin) and token was returned
      if (response['access_token'] != null) {
        final token = response['access_token'] as String;
        final userJson = response['user'] as Map<String, dynamic>;
        await ApiService.setToken(token);
        _currentUser = UserModel.fromJson(userJson, token: token);
        final prefs = await SharedPreferences.getInstance();
        await prefs.setString(_userPrefsKey, jsonEncode(userJson));
      }

      notifyListeners();
      return Map<String, dynamic>.from(response);
    } catch (e) {
      _isLoading = false;
      _errorMessage = e.toString();
      notifyListeners();
      return {'error': e.toString()};
    }
  }

  Future<bool> verifyRegistrationOtp({
    required String email,
    required String otpCode,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final response = await ApiService.post(
        '/api/v1/auth/verify-registration-otp',
        body: {
          'email': email,
          'otp_code': otpCode,
        },
      );

      final token = response['access_token'] as String;
      final userJson = response['user'] as Map<String, dynamic>;

      await ApiService.setToken(token);
      _currentUser = UserModel.fromJson(userJson, token: token);

      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_userPrefsKey, jsonEncode(userJson));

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

  Future<bool> resendRegistrationOtp(String email) async {
    try {
      await ApiService.post(
        '/api/v1/auth/resend-registration-otp',
        body: {'email': email},
      );
      return true;
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> login({
    required String email,
    required String password,
  }) async {
    _isLoading = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final response = await ApiService.post(
        ApiConstants.login,
        body: {
          'email': email,
          'password': password,
        },
      );

      final token = response['access_token'] as String;
      final userJson = response['user'] as Map<String, dynamic>;

      await ApiService.setToken(token);
      _currentUser = UserModel.fromJson(userJson, token: token);

      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_userPrefsKey, jsonEncode(userJson));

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

  Future<void> logout() async {
    await ApiService.clearToken();
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_userPrefsKey);
    _currentUser = null;
    notifyListeners();
  }

  Future<void> updateProfile({String? fullName, String? phone, String? emergencyPhone}) async {
    try {
      final Map<String, dynamic> updateBody = {};
      if (fullName != null) updateBody['full_name'] = fullName;
      if (phone != null) updateBody['phone'] = phone;
      if (emergencyPhone != null) updateBody['emergency_contact_phone'] = emergencyPhone;

      final res = await ApiService.put(
        ApiConstants.profile,
        body: updateBody,
      );
      final updatedJson = res['user'] as Map<String, dynamic>;
      _currentUser = _currentUser?.copyWith(
        fullName: updatedJson['full_name'],
        phone: updatedJson['phone'],
        emergencyContactPhone: updatedJson['emergency_contact_phone'],
      );
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_userPrefsKey, jsonEncode(updatedJson));
      notifyListeners();
    } catch (e) {
      _errorMessage = e.toString();
      notifyListeners();
    }
  }
}
