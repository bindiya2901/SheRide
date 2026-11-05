import 'dart:convert';
import 'package:flutter/material.dart';
import '../../core/constants/api_constants.dart';
import '../../core/theme/app_theme.dart';
import '../../services/api_service.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/app_text_field.dart';

class DriverApplicationScreen extends StatefulWidget {
  const DriverApplicationScreen({super.key});

  @override
  State<DriverApplicationScreen> createState() => _DriverApplicationScreenState();
}

class _DriverApplicationScreenState extends State<DriverApplicationScreen> {
  final _formKey = GlobalKey<FormState>();
  String _vehicleType = 'auto';
  final _regNumCtrl = TextEditingController(text: 'KA-01-EQ-5544');
  final _licenseCtrl = TextEditingController(text: 'DL-142011005544');
  final _aadhaarCtrl = TextEditingController(text: '9876-5432-1098');

  bool _isSubmitting = false;
  bool _selfieCaptured = false;
  bool _licenseDocUploaded = true;
  bool _aadhaarDocUploaded = true;

  Map<String, dynamic>? _verificationResult;

  void _simulateCaptureSelfie() {
    setState(() {
      _selfieCaptured = true;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Live selfie captured successfully! Ready for AWS Rekognition pre-check.')),
    );
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (!_selfieCaptured) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(backgroundColor: Colors.orange, content: Text('Please capture a live selfie to proceed with identity comparison.')),
      );
      return;
    }

    setState(() => _isSubmitting = true);

    try {
      final res = await ApiService.post(
        ApiConstants.driverApply,
        body: {
          'vehicle_type': _vehicleType,
          'vehicle_number': _regNumCtrl.text.trim(),
          'license_number': _licenseCtrl.text.trim(),
          'document_url': 'https://sheride.storage/private/docs/license_photo.jpg',
          'aadhaar_number': _aadhaarCtrl.text.trim(),
          'aadhaar_url': 'https://sheride.storage/private/docs/aadhaar_doc.pdf',
          'selfie_url': 'https://sheride.storage/private/selfies/live_selfie.jpg',
          // Sample dummy base64 to trigger AWS Rekognition CompareFaces
          'selfie_base64': base64Encode(utf8.encode('live_selfie_data_sample')),
          'document_image_base64': base64Encode(utf8.encode('license_document_photo_sample')),
        },
      );

      if (mounted) {
        setState(() {
          _isSubmitting = false;
          _verificationResult = Map<String, dynamic>.from(res);
        });
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(backgroundColor: Colors.teal, content: Text('Application submitted! AWS face match analyzed and placed in admin review queue.')),
        );
      }
    } catch (e) {
      if (mounted) {
        setState(() => _isSubmitting = false);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(backgroundColor: Colors.red, content: Text('Submission error: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Driver Onboarding Application'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Join SheRide as an Approved Driver',
                style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 6),
              const Text(
                'All SheRide drivers must submit driving license, Aadhaar document, and a live selfie for AWS Rekognition facial comparison and administrative review.',
                style: TextStyle(fontSize: 13, color: AppTheme.textMuted, height: 1.3),
              ),
              const SizedBox(height: 24),

              DropdownButtonFormField<String>(
                value: _vehicleType,
                decoration: const InputDecoration(
                  labelText: 'Vehicle Type',
                  prefixIcon: Icon(Icons.category_outlined),
                ),
                items: const [
                  DropdownMenuItem(value: 'bike', child: Text('Two-Wheeler (SheBike)')),
                  DropdownMenuItem(value: 'auto', child: Text('Auto Rickshaw (SheAuto)')),
                  DropdownMenuItem(value: 'car', child: Text('Cab / Taxi (SheCab)')),
                ],
                onChanged: (val) {
                  if (val != null) setState(() => _vehicleType = val);
                },
              ),
              const SizedBox(height: 16),

              AppTextField(
                controller: _regNumCtrl,
                label: 'Vehicle Registration Number',
                prefixIcon: Icons.directions_car_filled_outlined,
                validator: (val) => (val == null || val.length < 5) ? 'Enter valid vehicle number' : null,
              ),
              const SizedBox(height: 16),

              AppTextField(
                controller: _licenseCtrl,
                label: 'Driving Licence Number',
                prefixIcon: Icons.badge_outlined,
                validator: (val) => (val == null || val.length < 5) ? 'Enter valid license number' : null,
              ),
              const SizedBox(height: 16),

              AppTextField(
                controller: _aadhaarCtrl,
                label: 'Aadhaar Number',
                prefixIcon: Icons.fingerprint_outlined,
                validator: (val) => (val == null || val.length < 10) ? 'Enter valid Aadhaar number' : null,
              ),
              const SizedBox(height: 20),

              // Document attachment cards
              const Text('Required Documents & Verification', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
              const SizedBox(height: 10),

              // 1. Driving License Upload
              _buildDocCard('Driving Licence Scanned Photo', 'license_scanned.jpg', _licenseDocUploaded, Icons.credit_card_outlined),
              const SizedBox(height: 10),

              // 2. Aadhaar Document Upload
              _buildDocCard('Aadhaar Document Copy', 'aadhaar_doc.pdf', _aadhaarDocUploaded, Icons.document_scanner_outlined),
              const SizedBox(height: 10),

              // 3. Live Selfie Capture
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  border: Border.all(
                    color: _selfieCaptured ? Colors.teal : AppTheme.cardBorder,
                    width: _selfieCaptured ? 1.5 : 1,
                  ),
                  borderRadius: BorderRadius.circular(14),
                  color: _selfieCaptured ? Colors.teal.shade50.withOpacity(0.3) : Colors.white,
                ),
                child: Row(
                  children: [
                    Icon(
                      _selfieCaptured ? Icons.face : Icons.camera_front,
                      color: _selfieCaptured ? AppTheme.accentTeal : AppTheme.primaryPink,
                      size: 32,
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            _selfieCaptured ? 'Live Selfie Captured' : 'Capture Live Selfie',
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
                          ),
                          Text(
                            _selfieCaptured
                                ? 'Ready for AWS Rekognition CompareFaces'
                                : 'Required for photo comparison with license',
                            style: const TextStyle(fontSize: 11, color: AppTheme.textMuted),
                          ),
                        ],
                      ),
                    ),
                    ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: _selfieCaptured ? Colors.teal : AppTheme.primaryPink,
                        foregroundColor: Colors.white,
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                      ),
                      icon: Icon(_selfieCaptured ? Icons.check : Icons.camera_alt, size: 16),
                      label: Text(_selfieCaptured ? 'Retake' : 'Capture', style: const TextStyle(fontSize: 12)),
                      onPressed: _simulateCaptureSelfie,
                    ),
                  ],
                ),
              ),

              if (_verificationResult != null) ...[
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: Colors.teal.shade50,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: Colors.teal.shade200),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          const Icon(Icons.verified, color: Colors.teal),
                          const SizedBox(width: 8),
                          Text(
                            'AWS Rekognition Similarity: ${_verificationResult!['face_similarity_score']}%',
                            style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.teal),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Status: ${_verificationResult!['face_match_status']}. Placed in Administrator Review Queue.',
                        style: TextStyle(fontSize: 12, color: Colors.teal.shade900),
                      ),
                    ],
                  ),
                ),
              ],

              const SizedBox(height: 28),

              AppButton(
                text: 'Submit Application for Review',
                icon: Icons.send,
                isLoading: _isSubmitting,
                onPressed: _submit,
              ),
              const SizedBox(height: 20),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildDocCard(String label, String fileName, bool isAttached, IconData icon) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        border: Border.all(color: AppTheme.cardBorder),
        borderRadius: BorderRadius.circular(14),
        color: Colors.white,
      ),
      child: Row(
        children: [
          Icon(icon, color: AppTheme.primaryPink, size: 28),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                Text(fileName, style: const TextStyle(fontSize: 11, color: AppTheme.textMuted)),
              ],
            ),
          ),
          const Icon(Icons.check_circle, color: Colors.teal, size: 20),
        ],
      ),
    );
  }
}
