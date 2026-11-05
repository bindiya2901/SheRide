import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/safety_repository.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/status_badge.dart';

class IdentityVerificationScreen extends StatefulWidget {
  const IdentityVerificationScreen({super.key});

  @override
  State<IdentityVerificationScreen> createState() => _IdentityVerificationScreenState();
}

class _IdentityVerificationScreenState extends State<IdentityVerificationScreen> {
  String _selectedDocType = 'driving_license';
  bool _consentGiven = false;
  bool _isSubmitting = false;
  Map<String, dynamic>? _lastSubmissionResult;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<SafetyRepository>().fetchVerificationStatus();
    });
  }

  Future<void> _submitVerification() async {
    if (!_consentGiven) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please check the consent box to proceed.')),
      );
      return;
    }

    setState(() => _isSubmitting = true);
    final repo = context.read<SafetyRepository>();

    try {
      final res = await repo.submitVerification(
        documentType: _selectedDocType,
        documentUrl: 'https://sheride.storage/private/docs/sample_gov_id.pdf',
        consentGiven: _consentGiven,
      );

      setState(() {
        _lastSubmissionResult = res;
        _isSubmitting = false;
      });
    } catch (e) {
      setState(() => _isSubmitting = false);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Submission failed: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final safetyRepo = context.watch<SafetyRepository>();
    final statusData = safetyRepo.verificationStatus;
    final String currentStatus = statusData?['status'] ?? 'not_submitted';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Identity & Document Verification'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Status Card
            Card(
              margin: EdgeInsets.zero,
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 24,
                      backgroundColor: (statusData?['is_verified'] == true)
                          ? Colors.teal.shade50
                          : Colors.orange.shade50,
                      child: Icon(
                        (statusData?['is_verified'] == true) ? Icons.verified : Icons.pending_actions,
                        color: (statusData?['is_verified'] == true)
                            ? AppTheme.accentTeal
                            : Colors.orange.shade800,
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Verification Status',
                            style: TextStyle(fontSize: 12, color: AppTheme.textMuted),
                          ),
                          const SizedBox(height: 2),
                          StatusBadge(status: currentStatus),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),

            const SizedBox(height: 24),
            const Text(
              'Government Identity Verification',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 6),
            const Text(
              'SheRide performs multi-factor identity checks combining face similarity, document validity, and administrative review.',
              style: TextStyle(color: AppTheme.textMuted, fontSize: 13, height: 1.4),
            ),

            const SizedBox(height: 20),

            // Document Type Dropdown
            DropdownButtonFormField<String>(
              value: _selectedDocType,
              decoration: const InputDecoration(
                labelText: 'Document Type',
                prefixIcon: Icon(Icons.badge_outlined),
              ),
              items: const [
                DropdownMenuItem(value: 'driving_license', child: Text('Driving Licence')),
                DropdownMenuItem(value: 'voter_id', child: Text('Voter Identity Card')),
                DropdownMenuItem(value: 'passport', child: Text('Passport')),
              ],
              onChanged: (val) {
                if (val != null) setState(() => _selectedDocType = val);
              },
            ),

            const SizedBox(height: 16),

            // Document Upload Placeholder
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                border: Border.all(color: AppTheme.cardBorder),
                borderRadius: BorderRadius.circular(14),
                color: Colors.white,
              ),
              child: Row(
                children: [
                  const Icon(Icons.file_upload_outlined, color: AppTheme.primaryRose, size: 32),
                  const SizedBox(width: 12),
                  const Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('sample_identity_document.pdf', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                        Text('Stored in private encrypted storage', style: TextStyle(fontSize: 12, color: AppTheme.textMuted)),
                      ],
                    ),
                  ),
                  TextButton(onPressed: () {}, child: const Text('Change')),
                ],
              ),
            ),

            const SizedBox(height: 16),

            // Consent Checkbox
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              value: _consentGiven,
              onChanged: (val) => setState(() => _consentGiven = val ?? false),
              title: const Text(
                'I explicitly consent to identity verification and document review by authorized SheRide safety administrators.',
                style: TextStyle(fontSize: 12, height: 1.3),
              ),
              controlAffinity: ListTileControlAffinity.leading,
            ),

            const SizedBox(height: 20),

            AppButton(
              text: 'Submit for Verification',
              icon: Icons.shield_outlined,
              isLoading: _isSubmitting,
              onPressed: _submitVerification,
            ),

            if (_lastSubmissionResult != null) ...[
              const SizedBox(height: 24),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.teal.shade50,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.teal.shade200),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.check_circle, color: AppTheme.accentTeal),
                        SizedBox(width: 8),
                        Text(
                          'Experimental Score Calculated',
                          style: TextStyle(fontWeight: FontWeight.bold, color: AppTheme.accentTeal),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Formula: ${_lastSubmissionResult!['experimental_score']?['formula'] ?? 'V = w1*F + w2*D + w3*G'}',
                      style: const TextStyle(fontFamily: 'monospace', fontSize: 13),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'Composite Score: ${_lastSubmissionResult!['experimental_score']?['composite_score']} (${_lastSubmissionResult!['experimental_score']?['percentage']})',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _lastSubmissionResult!['review_notes'] ?? 'Placed in manual review queue.',
                      style: const TextStyle(fontSize: 12, color: AppTheme.textMuted),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
