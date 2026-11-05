import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/auth_repository.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/app_text_field.dart';

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _fullNameCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController(text: '+91');
  final _passwordCtrl = TextEditingController();
  final _emergencyPhoneCtrl = TextEditingController();
  final _otpCtrl = TextEditingController();

  String _selectedRole = 'rider';
  final _formKey = GlobalKey<FormState>();

  bool _isOtpStep = false;
  bool _isSubmitting = false;
  int _resendCooldown = 60;
  Timer? _cooldownTimer;
  String? _registrationEmail;

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    super.dispose();
  }

  void _startCooldown() {
    _resendCooldown = 60;
    _cooldownTimer?.cancel();
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (_resendCooldown > 0) {
        setState(() => _resendCooldown--);
      } else {
        timer.cancel();
      }
    });
  }

  Future<void> _handleRegister() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _isSubmitting = true);
    final auth = context.read<AuthRepository>();

    final email = _emailCtrl.text.trim();
    final res = await auth.register(
      fullName: _fullNameCtrl.text.trim(),
      email: email,
      phone: _phoneCtrl.text.trim(),
      password: _passwordCtrl.text.trim(),
      role: _selectedRole,
      emergencyContactPhone: _emergencyPhoneCtrl.text.isNotEmpty ? _emergencyPhoneCtrl.text.trim() : null,
    );

    setState(() => _isSubmitting = false);

    if (res['error'] != null) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(backgroundColor: Colors.red, content: Text('Registration error: ${res['error']}')),
        );
      }
      return;
    }

    // If OTP verification is required
    if (res['requires_otp'] == true) {
      setState(() {
        _isOtpStep = true;
        _registrationEmail = email;
      });
      _startCooldown();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(res['message'] ?? 'Verification code sent to $email.')),
        );
      }
    } else {
      // Direct login succeeded
      if (mounted) {
        Navigator.pop(context);
      }
    }
  }

  Future<void> _handleVerifyOtp() async {
    final otp = _otpCtrl.text.trim();
    if (otp.length < 4) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a valid 6-digit verification code.')),
      );
      return;
    }

    setState(() => _isSubmitting = true);
    final auth = context.read<AuthRepository>();

    final success = await auth.verifyRegistrationOtp(
      email: _registrationEmail ?? _emailCtrl.text.trim(),
      otpCode: otp,
    );

    setState(() => _isSubmitting = false);

    if (success && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(backgroundColor: Colors.teal, content: Text('Account successfully verified & activated!')),
      );
      Navigator.pop(context);
    } else if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(backgroundColor: Colors.red, content: Text(auth.errorMessage ?? 'OTP verification failed.')),
      );
    }
  }

  Future<void> _handleResendOtp() async {
    if (_resendCooldown > 0) return;

    final auth = context.read<AuthRepository>();
    final success = await auth.resendRegistrationOtp(_registrationEmail ?? _emailCtrl.text.trim());
    if (success) {
      _startCooldown();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('A new verification code has been dispatched.')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(_isOtpStep ? 'Verify Registration OTP' : 'Create SheRide Account'),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: _isOtpStep ? _buildOtpVerificationView() : _buildRegistrationForm(),
        ),
      ),
    );
  }

  Widget _buildRegistrationForm() {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text(
            'Join our verified women-centric mobility network',
            style: TextStyle(fontSize: 14, color: AppTheme.textMuted),
          ),
          const SizedBox(height: 24),

          AppTextField(
            controller: _fullNameCtrl,
            label: 'Full Name',
            prefixIcon: Icons.person_outline,
            validator: (v) => (v == null || v.length < 2) ? 'Enter your full name' : null,
          ),
          const SizedBox(height: 16),

          AppTextField(
            controller: _emailCtrl,
            label: 'Email Address',
            prefixIcon: Icons.email_outlined,
            keyboardType: TextInputType.emailAddress,
            validator: (v) => (v == null || !v.contains('@')) ? 'Enter a valid email' : null,
          ),
          const SizedBox(height: 16),

          AppTextField(
            controller: _phoneCtrl,
            label: 'Phone Number',
            prefixIcon: Icons.phone_outlined,
            keyboardType: TextInputType.phone,
            validator: (v) => (v == null || v.length < 10) ? 'Enter valid phone number' : null,
          ),
          const SizedBox(height: 16),

          AppTextField(
            controller: _passwordCtrl,
            label: 'Password (min 8 chars)',
            prefixIcon: Icons.lock_outline,
            obscureText: true,
            validator: (v) => (v == null || v.length < 8) ? 'Password must be at least 8 characters' : null,
          ),
          const SizedBox(height: 16),

          AppTextField(
            controller: _emergencyPhoneCtrl,
            label: 'Emergency Contact Phone (Optional)',
            prefixIcon: Icons.contact_emergency_outlined,
            keyboardType: TextInputType.phone,
          ),
          const SizedBox(height: 20),

          // Role selection: Rider vs Driver
          const Text('I am registering as:', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: RadioListTile<String>(
                  title: const Text('Rider', style: TextStyle(fontSize: 14)),
                  value: 'rider',
                  groupValue: _selectedRole,
                  activeColor: AppTheme.primaryPink,
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  onChanged: (val) => setState(() => _selectedRole = val!),
                ),
              ),
              Expanded(
                child: RadioListTile<String>(
                  title: const Text('Driver', style: TextStyle(fontSize: 14)),
                  value: 'driver',
                  groupValue: _selectedRole,
                  activeColor: AppTheme.primaryPink,
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  onChanged: (val) => setState(() => _selectedRole = val!),
                ),
              ),
            ],
          ),
          const SizedBox(height: 24),

          AppButton(
            text: 'Send Verification OTP',
            icon: Icons.mark_email_read_outlined,
            isLoading: _isSubmitting,
            onPressed: _handleRegister,
          ),
        ],
      ),
    );
  }

  Widget _buildOtpVerificationView() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const Icon(Icons.shield_outlined, size: 56, color: AppTheme.primaryPink),
        const SizedBox(height: 16),
        const Text(
          'Two-Step Verification',
          textAlign: TextAlign.center,
          style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 8),
        Text(
          'To ensure community safety, accounts are activated only after verifying the 6-digit code sent to\n${_registrationEmail ?? _emailCtrl.text.trim()}',
          textAlign: TextAlign.center,
          style: const TextStyle(fontSize: 13, color: AppTheme.textMuted, height: 1.4),
        ),
        const SizedBox(height: 28),

        AppTextField(
          controller: _otpCtrl,
          label: 'Enter 6-digit OTP Code',
          prefixIcon: Icons.pin_outlined,
          keyboardType: TextInputType.number,
        ),
        const SizedBox(height: 24),

        AppButton(
          text: 'Verify & Activate Account',
          icon: Icons.check_circle_outline,
          isLoading: _isSubmitting,
          onPressed: _handleVerifyOtp,
        ),
        const SizedBox(height: 16),

        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Text("Didn't receive the code? ", style: TextStyle(fontSize: 13, color: AppTheme.textMuted)),
            TextButton(
              onPressed: _resendCooldown == 0 ? _handleResendOtp : null,
              child: Text(
                _resendCooldown > 0 ? 'Resend in ${_resendCooldown}s' : 'Resend Code',
                style: TextStyle(
                  fontWeight: FontWeight.bold,
                  color: _resendCooldown > 0 ? AppTheme.textMuted : AppTheme.primaryPink,
                ),
              ),
            ),
          ],
        ),
      ],
    );
  }
}
