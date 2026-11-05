import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/trip_guardian_model.dart';
import '../../repositories/ride_repository.dart';
import '../../repositories/safety_repository.dart';

class TripGuardianBanner extends StatelessWidget {
  final TripGuardianEventModel alert;

  const TripGuardianBanner({super.key, required this.alert});

  @override
  Widget build(BuildContext context) {
    final bool isCritical = alert.isCritical;
    final Color bannerColor = isCritical ? AppTheme.safetyAlertRed : AppTheme.warningAmber;

    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: bannerColor.withOpacity(0.12),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: bannerColor, width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                isCritical ? Icons.warning : Icons.shield,
                color: bannerColor,
                size: 24,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Text(
                  isCritical ? 'Trip Guardian Critical Alert' : 'Trip Guardian Safety Check-in',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: isCritical ? AppTheme.safetyAlertRed : Colors.brown.shade900,
                  ),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                decoration: BoxDecoration(
                  color: bannerColor,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Text(
                  'Score: ${alert.monitoringScore}',
                  style: const TextStyle(
                    color: Colors.white,
                    fontWeight: FontWeight.bold,
                    fontSize: 12,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            isCritical
                ? 'High route deviation or unexpected stoppage detected ($alert.routeDeviationKm km deviation, $alert.stopDurationSeconds s stopped). Please confirm your status immediately.'
                : 'A deviation or stop was detected along the route. Are you safe and continuing to your destination?',
            style: const TextStyle(fontSize: 13, height: 1.4),
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () async {
                    final safetyRepo = context.read<SafetyRepository>();
                    final rideRepo = context.read<RideRepository>();
                    await safetyRepo.respondToCheckin(alert.id, 'IM_SAFE');
                    rideRepo.dismissGuardianAlert();
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('Safety confirmed. "I\'m safe" recorded.')),
                      );
                    }
                  },
                  icon: const Icon(Icons.check_circle_outline, color: Colors.green),
                  label: const Text("I'm Safe", style: TextStyle(color: Colors.green, fontWeight: FontWeight.bold)),
                  style: OutlinedButton.styleFrom(
                    side: const BorderSide(color: Colors.green, width: 1.5),
                  ),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: ElevatedButton.icon(
                  onPressed: () async {
                    final safetyRepo = context.read<SafetyRepository>();
                    final rideRepo = context.read<RideRepository>();
                    await safetyRepo.respondToCheckin(alert.id, 'NEED_HELP');
                    rideRepo.dismissGuardianAlert();
                    if (context.mounted) {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(
                          backgroundColor: AppTheme.safetyAlertRed,
                          content: Text('Emergency escalation initiated. Admin alerted.'),
                        ),
                      );
                    }
                  },
                  icon: const Icon(Icons.emergency, color: Colors.white),
                  label: const Text('Need Help', style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold)),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: AppTheme.safetyAlertRed,
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
