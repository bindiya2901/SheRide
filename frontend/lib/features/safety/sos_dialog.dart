import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/safety_repository.dart';
import '../../services/location_service.dart';

class SOSDialog extends StatefulWidget {
  final int? activeRideId;

  const SOSDialog({super.key, this.activeRideId});

  static Future<void> show(BuildContext context, {int? activeRideId}) {
    return showDialog(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => SOSDialog(activeRideId: activeRideId),
    );
  }

  @override
  State<SOSDialog> createState() => _SOSDialogState();
}

class _SOSDialogState extends State<SOSDialog> {
  int _countdown = 3;
  Timer? _timer;
  bool _isTriggered = false;
  Map<String, dynamic>? _sosResult;
  String? _error;

  @override
  void initState() {
    super.initState();
    _startCountdown();
  }

  void _startCountdown() {
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (_countdown > 1) {
        setState(() => _countdown--);
      } else {
        _timer?.cancel();
        _dispatchSOS();
      }
    });
  }

  Future<void> _dispatchSOS() async {
    setState(() => _isTriggered = true);
    try {
      final loc = await LocationService.getCurrentLocation();
      final safetyRepo = context.read<SafetyRepository>();
      final result = await safetyRepo.triggerSOS(
        rideId: widget.activeRideId,
        latitude: loc.position.latitude,
        longitude: loc.position.longitude,
        notes: 'Emergency SOS triggered from mobile application',
      );
      if (mounted) {
        setState(() {
          _sosResult = result;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
        });
      }
    }
  }

  void _cancelSOS() {
    _timer?.cancel();
    Navigator.of(context).pop();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      backgroundColor: Colors.white,
      title: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(8),
            decoration: BoxDecoration(
              color: AppTheme.safetyAlertRed.withOpacity(0.12),
              shape: BoxShape.circle,
            ),
            child: const Icon(Icons.emergency, color: AppTheme.safetyAlertRed, size: 28),
          ),
          const SizedBox(width: 12),
          const Text(
            'EMERGENCY SOS',
            style: TextStyle(
              color: AppTheme.safetyAlertRed,
              fontWeight: FontWeight.bold,
              fontSize: 18,
            ),
          ),
        ],
      ),
      content: SizedBox(
        width: 380,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            if (!_isTriggered) ...[
              const SizedBox(height: 12),
              const Text(
                'Accidental Activation Protection Active',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
              ),
              const SizedBox(height: 8),
              const Text(
                'Dispatching emergency alert with live coordinates in:',
                textAlign: TextAlign.center,
                style: TextStyle(color: AppTheme.textMuted, fontSize: 13),
              ),
              const SizedBox(height: 16),
              CircleAvatar(
                radius: 36,
                backgroundColor: AppTheme.safetyAlertRed,
                child: Text(
                  '$_countdown',
                  style: const TextStyle(
                    fontSize: 36,
                    fontWeight: FontWeight.bold,
                    color: Colors.white,
                  ),
                ),
              ),
              const SizedBox(height: 16),
              const Text(
                'Tap "Cancel" below if this was pressed accidentally.',
                textAlign: TextAlign.center,
                style: TextStyle(fontSize: 12, color: AppTheme.textMuted),
              ),
            ] else if (_error != null) ...[
              const Icon(Icons.error_outline, color: AppTheme.safetyAlertRed, size: 48),
              const SizedBox(height: 12),
              Text('Failed to dispatch alert: $_error', style: const TextStyle(color: Colors.red)),
            ] else if (_sosResult == null) ...[
              const CircularProgressIndicator(color: AppTheme.safetyAlertRed),
              const SizedBox(height: 16),
              const Text('Capturing GPS location & contacting safety console...'),
            ] else ...[
              const Icon(Icons.check_circle, color: Colors.green, size: 48),
              const SizedBox(height: 12),
              const Text(
                'SOS Event Recorded Internally',
                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
              ),
              const SizedBox(height: 8),
              Text(
                'Event ID: #${_sosResult!['event_id']}',
                style: const TextStyle(fontWeight: FontWeight.bold, color: AppTheme.primaryDark),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: Colors.amber.shade50,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.amber.shade400),
                ),
                child: Text(
                  _sosResult!['warning'] ?? 'Carrier gateway not configured.',
                  style: TextStyle(fontSize: 12, color: Colors.brown.shade900, height: 1.3),
                ),
              ),
            ],
          ],
        ),
      ),
      actions: [
        if (!_isTriggered)
          OutlinedButton(
            onPressed: _cancelSOS,
            style: OutlinedButton.styleFrom(
              foregroundColor: Colors.grey.shade800,
              side: BorderSide(color: Colors.grey.shade400),
            ),
            child: const Text('Cancel (False Alarm)'),
          )
        else
          ElevatedButton(
            onPressed: () => Navigator.of(context).pop(),
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.safetyAlertRed),
            child: const Text('Close'),
          ),
      ],
    );
  }
}

typedef SosDialog = SOSDialog;
