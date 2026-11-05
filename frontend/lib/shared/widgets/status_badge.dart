import 'package:flutter/material.dart';
import '../../core/theme/app_theme.dart';

class StatusBadge extends StatelessWidget {
  final String status;

  const StatusBadge({super.key, required this.status});

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color text;

    switch (status.toUpperCase()) {
      case 'REQUESTED':
        bg = Colors.amber.shade50;
        text = Colors.amber.shade900;
        break;
      case 'DRIVER_ASSIGNED':
      case 'DRIVER_ARRIVING':
        bg = Colors.blue.shade50;
        text = Colors.blue.shade800;
        break;
      case 'DRIVER_ARRIVED':
        bg = Colors.indigo.shade50;
        text = Colors.indigo.shade800;
        break;
      case 'OTP_VERIFIED':
      case 'IN_PROGRESS':
        bg = AppTheme.primaryLight;
        text = AppTheme.primaryDark;
        break;
      case 'COMPLETED':
      case 'APPROVED':
        bg = Colors.teal.shade50;
        text = Colors.teal.shade800;
        break;
      case 'CANCELLED':
      case 'REJECTED':
      case 'TRIGGERED':
        bg = Colors.red.shade50;
        text = Colors.red.shade800;
        break;
      case 'PENDING':
      case 'MANUAL_REVIEW':
        bg = Colors.orange.shade50;
        text = Colors.orange.shade900;
        break;
      default:
        bg = Colors.grey.shade100;
        text = Colors.grey.shade800;
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: text.withOpacity(0.3)),
      ),
      child: Text(
        status.replaceAll('_', ' '),
        style: TextStyle(
          color: text,
          fontSize: 12,
          fontWeight: FontWeight.bold,
          letterSpacing: 0.3,
        ),
      ),
    );
  }
}
