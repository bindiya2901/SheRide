import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/ride_model.dart';
import '../../repositories/ride_repository.dart';
import '../../shared/widgets/app_button.dart';

class RideReceiptDialog extends StatefulWidget {
  final RideModel ride;

  const RideReceiptDialog({super.key, required this.ride});

  static Future<void> show(BuildContext context, {required RideModel ride}) {
    return showDialog(
      context: context,
      barrierDismissible: false,
      builder: (ctx) => RideReceiptDialog(ride: ride),
    );
  }

  @override
  State<RideReceiptDialog> createState() => _RideReceiptDialogState();
}

class _RideReceiptDialogState extends State<RideReceiptDialog> {
  int _rating = 5;

  @override
  Widget build(BuildContext context) {
    final fare = widget.ride.finalFare ?? widget.ride.estimatedFare;

    return AlertDialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24)),
      backgroundColor: Colors.white,
      contentPadding: const EdgeInsets.all(24),
      content: SizedBox(
        width: 380,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const CircleAvatar(
              radius: 32,
              backgroundColor: Colors.teal,
              child: Icon(Icons.check, color: Colors.white, size: 36),
            ),
            const SizedBox(height: 16),
            const Text(
              'Trip Completed!',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const Text(
              'Thank you for riding safely with SheRide',
              style: TextStyle(color: AppTheme.textMuted, fontSize: 13),
            ),
            const Divider(height: 28),

            // Fare Summary
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Total Amount Paid', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                Text(
                  '₹${fare.toStringAsFixed(2)}',
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                    color: AppTheme.primaryDark,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Distance Covered', style: TextStyle(color: AppTheme.textMuted, fontSize: 13)),
                Text('${widget.ride.estimatedDistanceKm} km', style: const TextStyle(fontSize: 13)),
              ],
            ),
            const SizedBox(height: 4),
            const Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('Payment Status', style: TextStyle(color: AppTheme.textMuted, fontSize: 13)),
                Text('Verified via Test Gateway', style: TextStyle(fontSize: 13, color: Colors.teal, fontWeight: FontWeight.bold)),
              ],
            ),

            const Divider(height: 28),

            // Rating Driver
            const Text('Rate Your Driver', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: List.generate(5, (index) {
                return IconButton(
                  icon: Icon(
                    index < _rating ? Icons.star : Icons.star_border,
                    color: Colors.amber,
                    size: 32,
                  ),
                  onPressed: () => setState(() => _rating = index + 1),
                );
              }),
            ),
            const SizedBox(height: 20),

            AppButton(
              text: 'Finish & Return Home',
              onPressed: () {
                context.read<RideRepository>().clearActiveRide();
                Navigator.of(context).pop();
                Navigator.of(context).pop(); // Back to Rider Home
              },
            ),
          ],
        ),
      ),
    );
  }
}
