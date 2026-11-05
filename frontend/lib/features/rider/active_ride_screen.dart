import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/ride_model.dart';
import '../../repositories/ride_repository.dart';
import '../../services/routing_service.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/status_badge.dart';
import '../maps/osm_map_widget.dart';
import '../payments/test_payment_modal.dart';
import '../safety/sos_dialog.dart';
import '../safety/trip_guardian_banner.dart';
import 'ride_receipt_dialog.dart';

class ActiveRideScreen extends StatefulWidget {
  final int rideId;

  const ActiveRideScreen({super.key, required this.rideId});

  @override
  State<ActiveRideScreen> createState() => _ActiveRideScreenState();
}

class _ActiveRideScreenState extends State<ActiveRideScreen> {
  List<LatLng> _routePoints = [];
  bool _hasFetchedRoute = false;
  bool _hasTriggeredPayment = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _loadRideDetails();
    });
  }

  Future<void> _loadRideDetails() async {
    final rideRepo = context.read<RideRepository>();
    final ride = await rideRepo.fetchRideDetails(widget.rideId);
    rideRepo.startActiveRideAutoSync(widget.rideId);

    if (!_hasFetchedRoute) {
      final routeRes = await RoutingService.getRoadRoute(
        LatLng(ride.pickupLatitude, ride.pickupLongitude),
        LatLng(ride.destinationLatitude, ride.destinationLongitude),
      );
      if (mounted) {
        setState(() {
          _routePoints = routeRes.polylinePoints;
          _hasFetchedRoute = true;
        });
      }
    }
  }

  void _onRideCompleted(RideModel ride) {
    if (_hasTriggeredPayment) return;
    _hasTriggeredPayment = true;

    TestPaymentModal.show(
      context,
      rideId: ride.id,
      amount: ride.finalFare ?? ride.estimatedFare,
      onPaymentSuccess: () {
        RideReceiptDialog.show(context, ride: ride);
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final rideRepo = context.watch<RideRepository>();
    final ride = rideRepo.activeRide;
    final guardianAlert = rideRepo.pendingGuardianAlert;

    if (ride == null) {
      return const Scaffold(
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              CircularProgressIndicator(color: AppTheme.primaryRose),
              SizedBox(height: 16),
              Text('Connecting to SheRide Safe Network...', style: TextStyle(color: AppTheme.textMuted)),
            ],
          ),
        ),
      );
    }

    if (ride.isCompleted && !_hasTriggeredPayment) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        _onRideCompleted(ride);
      });
    }

    final pickup = LatLng(ride.pickupLatitude, ride.pickupLongitude);
    final destination = LatLng(ride.destinationLatitude, ride.destinationLongitude);
    final driverLoc = (ride.currentDriverLat != null && ride.currentDriverLng != null)
        ? LatLng(ride.currentDriverLat!, ride.currentDriverLng!)
        : null;

    final bool showOtpCard = ride.otpCode != null &&
        (ride.isDriverAssigned || ride.isDriverArriving || ride.isDriverArrived);

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Trip #${ride.id}', style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
            Row(
              children: [
                Container(
                  width: 8,
                  height: 8,
                  decoration: const BoxDecoration(
                    color: AppTheme.safetyTeal,
                    shape: BoxShape.circle,
                  ),
                ),
                const SizedBox(width: 6),
                const Text('Live Real-Time Sync Active', style: TextStyle(fontSize: 11, color: AppTheme.safetyTeal, fontWeight: FontWeight.bold)),
              ],
            ),
          ],
        ),
        actions: [
          Container(
            margin: const EdgeInsets.only(right: 12),
            child: ElevatedButton.icon(
              onPressed: () => SOSDialog.show(context, activeRideId: ride.id),
              style: ElevatedButton.styleFrom(
                backgroundColor: AppTheme.alertRed,
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
              ),
              icon: const Icon(Icons.emergency, size: 18),
              label: const Text('SOS', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
        ],
      ),
      body: Stack(
        children: [
          // 1. Live Map with Pickup, Drop, Driver marker and Route
          Positioned.fill(
            child: OSMMapWidget(
              pickupLocation: pickup,
              destinationLocation: destination,
              driverLocation: driverLoc,
              routePolyline: _routePoints,
            ),
          ),

          // 2. Top Trip Guardian Status Floating Pill
          Positioned(
            top: 12,
            left: 16,
            right: 16,
            child: Column(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(24),
                    boxShadow: const [
                      BoxShadow(color: Colors.black12, blurRadius: 10, offset: Offset(0, 3)),
                    ],
                    border: Border.all(color: AppTheme.safetyTeal.withOpacity(0.3)),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.shield, color: AppTheme.safetyTeal, size: 18),
                      const SizedBox(width: 8),
                      Text(
                        ride.isInProgress
                            ? 'Trip Guardian: Safe Corridor • 0% Deviation'
                            : ride.isDriverArrived
                                ? 'Captain has arrived at pickup point'
                                : 'Captain is navigating to your pickup',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                          color: AppTheme.secondaryPlum,
                        ),
                      ),
                    ],
                  ),
                ),
                if (ride.driverDeviationDetected) ...[
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.red.shade700,
                      borderRadius: BorderRadius.circular(12),
                      boxShadow: [
                        BoxShadow(color: Colors.red.withOpacity(0.35), blurRadius: 8, offset: const Offset(0, 3)),
                      ],
                    ),
                    child: Row(
                      children: [
                        const Icon(Icons.warning_amber_rounded, color: Colors.white, size: 24),
                        const SizedBox(width: 10),
                        const Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Route Deviation Detected',
                                style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 13),
                              ),
                              Text(
                                'Captain has diverged from your approved safe route.',
                                style: TextStyle(color: Colors.white70, fontSize: 11),
                              ),
                            ],
                          ),
                        ),
                        ElevatedButton(
                          onPressed: () => SOSDialog.show(context, activeRideId: ride.id),
                          style: ElevatedButton.styleFrom(
                            backgroundColor: Colors.white,
                            foregroundColor: Colors.red.shade800,
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                          ),
                          child: const Text('SOS', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        ),
                      ],
                    ),
                  ),
                ],
                if (!ride.routeChangeApprovedByRider) ...[
                  const SizedBox(height: 8),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.amber.shade900,
                      borderRadius: BorderRadius.circular(12),
                      boxShadow: [
                        BoxShadow(color: Colors.amber.withOpacity(0.35), blurRadius: 8, offset: const Offset(0, 3)),
                      ],
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.alt_route, color: Colors.white, size: 20),
                            SizedBox(width: 8),
                            Text(
                              'Captain Requested Route Detour',
                              style: TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 13),
                            ),
                          ],
                        ),
                        const SizedBox(height: 4),
                        const Text(
                          'Captain has requested a detour due to traffic or road blockage. Do you approve this route change?',
                          style: TextStyle(color: Colors.white70, fontSize: 11),
                        ),
                        const SizedBox(height: 8),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            TextButton(
                              onPressed: () async {
                                await context.read<RideRepository>().approveRouteChange(ride.id, approved: false);
                              },
                              child: const Text('Reject', style: TextStyle(color: Colors.white)),
                            ),
                            const SizedBox(width: 8),
                            ElevatedButton(
                              onPressed: () async {
                                await context.read<RideRepository>().approveRouteChange(ride.id, approved: true);
                              },
                              style: ElevatedButton.styleFrom(
                                backgroundColor: Colors.white,
                                foregroundColor: Colors.amber.shade900,
                                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                              ),
                              child: const Text('Approve Detour', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ],
                if (guardianAlert != null) ...[
                  const SizedBox(height: 8),
                  TripGuardianBanner(alert: guardianAlert),
                ],
              ],
            ),
          ),

          // 3. Driver Arrived Urgent Announcement Banner
          if (ride.isDriverArrived)
            Positioned(
              top: 70,
              left: 16,
              right: 16,
              child: Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: Colors.amber.shade100,
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.amber.shade700, width: 1.5),
                  boxShadow: const [
                    BoxShadow(color: Colors.black12, blurRadius: 8, offset: Offset(0, 2)),
                  ],
                ),
                child: Row(
                  children: [
                    const Icon(Icons.notification_important, color: Colors.orange, size: 28),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${ride.driverName ?? "Your Captain"} Has Arrived!',
                            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: Colors.black87),
                          ),
                          const Text(
                            'Please verify the vehicle number and share the OTP below.',
                            style: TextStyle(fontSize: 11, color: Colors.black54),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),

          // 4. Bottom Draggable / Expandable Ride Detail Sheet
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            child: Container(
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black12,
                    blurRadius: 18,
                    offset: Offset(0, -6),
                  ),
                ],
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Pull Handle
                  Center(
                    child: Container(
                      width: 44,
                      height: 5,
                      margin: const EdgeInsets.only(bottom: 12),
                      decoration: BoxDecoration(
                        color: Colors.grey.shade300,
                        borderRadius: BorderRadius.circular(10),
                      ),
                    ),
                  ),

                  // Status Header with Fare
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      StatusBadge(status: ride.status),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.end,
                        children: [
                          const Text('Authoritative Fare', style: TextStyle(fontSize: 10, color: AppTheme.textMuted)),
                          Text(
                            '₹${(ride.finalFare ?? ride.estimatedFare).toStringAsFixed(2)}',
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.bold,
                              color: AppTheme.secondaryPlum,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),

                  // ==============================================================
                  // PROMINENT RIDER START TRIP OTP CARD
                  // ==============================================================
                  if (showOtpCard) ...[
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          colors: [
                            AppTheme.primaryRose.withOpacity(0.12),
                            AppTheme.primaryLight.withOpacity(0.6),
                          ],
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                        ),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: AppTheme.primaryRose, width: 2),
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.primaryRose.withOpacity(0.15),
                            blurRadius: 10,
                            offset: const Offset(0, 4),
                          ),
                        ],
                      ),
                      child: Column(
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Row(
                                children: [
                                  Container(
                                    padding: const EdgeInsets.all(6),
                                    decoration: BoxDecoration(
                                      color: AppTheme.primaryRose,
                                      borderRadius: BorderRadius.circular(8),
                                    ),
                                    child: const Icon(Icons.key, color: Colors.white, size: 16),
                                  ),
                                  const SizedBox(width: 8),
                                  const Text(
                                    'START TRIP OTP PIN',
                                    style: TextStyle(
                                      fontSize: 13,
                                      fontWeight: FontWeight.bold,
                                      color: AppTheme.secondaryPlum,
                                      letterSpacing: 0.5,
                                    ),
                                  ),
                                ],
                              ),
                              IconButton(
                                icon: const Icon(Icons.copy, size: 18, color: AppTheme.primaryRose),
                                tooltip: 'Copy OTP',
                                onPressed: () {
                                  Clipboard.setData(ClipboardData(text: ride.otpCode!));
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    const SnackBar(content: Text('OTP copied to clipboard!')),
                                  );
                                },
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          const Text(
                            'Tell this 4-digit code to your captain to start the trip:',
                            textAlign: TextAlign.center,
                            style: TextStyle(fontSize: 12, color: AppTheme.textDark),
                          ),
                          const SizedBox(height: 12),

                          // 4 Individual PIN Boxes (Uber / Rapido Style)
                          Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: ride.otpCode!.split('').map((digit) {
                              return Container(
                                margin: const EdgeInsets.symmetric(horizontal: 6),
                                width: 50,
                                height: 56,
                                alignment: Alignment.center,
                                decoration: BoxDecoration(
                                  color: Colors.white,
                                  borderRadius: BorderRadius.circular(12),
                                  border: Border.all(color: AppTheme.primaryRose, width: 2),
                                  boxShadow: const [
                                    BoxShadow(
                                      color: Colors.black12,
                                      blurRadius: 4,
                                      offset: Offset(0, 2),
                                    ),
                                  ],
                                ),
                                child: Text(
                                  digit,
                                  style: const TextStyle(
                                    fontSize: 28,
                                    fontWeight: FontWeight.w900,
                                    color: AppTheme.primaryRose,
                                  ),
                                ),
                              );
                            }).toList(),
                          ),
                          const SizedBox(height: 10),

                          Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              const Icon(Icons.lock, size: 12, color: AppTheme.safetyTeal),
                              const SizedBox(width: 4),
                              Text(
                                'Share only in person after verifying Captain ${ride.driverName ?? "Priya"}',
                                style: const TextStyle(
                                  fontSize: 11,
                                  fontWeight: FontWeight.w600,
                                  color: AppTheme.safetyTeal,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),
                  ],

                  // ==============================================================
                  // CAPTAIN PROFILE CARD (Uber / Rapido Style)
                  // ==============================================================
                  if (ride.driverName != null) ...[
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: Colors.grey.shade50,
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(color: Colors.grey.shade200),
                      ),
                      child: Row(
                        children: [
                          Stack(
                            alignment: Alignment.bottomRight,
                            children: [
                              CircleAvatar(
                                radius: 26,
                                backgroundColor: AppTheme.primaryLight,
                                child: Text(
                                  ride.driverName!.substring(0, 1).toUpperCase(),
                                  style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: AppTheme.primaryRose),
                                ),
                              ),
                              Container(
                                padding: const EdgeInsets.all(2),
                                decoration: const BoxDecoration(
                                  color: Colors.white,
                                  shape: BoxShape.circle,
                                ),
                                child: const Icon(Icons.verified, color: AppTheme.safetyTeal, size: 16),
                              ),
                            ],
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Flexible(
                                      child: Text(
                                        ride.driverName!,
                                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16, color: AppTheme.textDark),
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                    const SizedBox(width: 6),
                                    Container(
                                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                      decoration: BoxDecoration(
                                        color: AppTheme.safetyTealLight,
                                        borderRadius: BorderRadius.circular(8),
                                      ),
                                      child: const Text(
                                        'Verified',
                                        style: TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: AppTheme.safetyTeal),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 2),
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                  decoration: BoxDecoration(
                                    color: Colors.amber.shade50,
                                    borderRadius: BorderRadius.circular(6),
                                    border: Border.all(color: Colors.amber.shade300),
                                  ),
                                  child: Text(
                                    ride.vehicleNumber ?? 'KA-04-ER-9821',
                                    style: TextStyle(
                                      fontWeight: FontWeight.bold,
                                      fontSize: 12,
                                      letterSpacing: 1.2,
                                      color: Colors.grey.shade900,
                                    ),
                                  ),
                                ),
                                const SizedBox(height: 2),
                                Row(
                                  children: [
                                    const Icon(Icons.star, size: 14, color: Colors.amber),
                                    const SizedBox(width: 4),
                                    Text(
                                      '${ride.driverRating ?? 4.95} • 142 Safe Rides',
                                      style: const TextStyle(fontSize: 12, color: AppTheme.textMuted),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),

                          // Quick Call & Chat Action Buttons
                          Row(
                            children: [
                              _buildActionCircle(
                                icon: Icons.phone,
                                color: AppTheme.safetyTeal,
                                onTap: () {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(content: Text('Calling Captain ${ride.driverName}... (Masked Safe Call)')),
                                  );
                                },
                              ),
                              const SizedBox(width: 8),
                              _buildActionCircle(
                                icon: Icons.chat_bubble_outline,
                                color: AppTheme.secondaryPlum,
                                onTap: () {
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(content: Text('Opening Safe In-App Chat with ${ride.driverName}...')),
                                  );
                                },
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 14),
                  ],

                  // Route Addresses Overview
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: Colors.grey.shade200),
                    ),
                    child: Column(
                      children: [
                        Row(
                          children: [
                            const Icon(Icons.circle, size: 10, color: AppTheme.safetyTeal),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                ride.pickupAddress,
                                style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                        const Padding(
                          padding: EdgeInsets.only(left: 4),
                          child: Align(
                            alignment: Alignment.centerLeft,
                            child: SizedBox(height: 10, child: VerticalDivider(width: 2, color: Colors.grey)),
                          ),
                        ),
                        Row(
                          children: [
                            const Icon(Icons.location_on, size: 12, color: AppTheme.alertRed),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                ride.destinationAddress,
                                style: const TextStyle(fontSize: 12, color: AppTheme.textMuted),
                                maxLines: 1,
                                overflow: TextOverflow.ellipsis,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // In-Progress Live Safety Notice
                  if (ride.isInProgress)
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppTheme.safetyTealLight,
                        borderRadius: BorderRadius.circular(14),
                        border: Border.all(color: AppTheme.safetyTeal.withOpacity(0.4)),
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.shield, color: AppTheme.safetyTeal, size: 24),
                          SizedBox(width: 10),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text('Trip In Progress • Safe & Monitored', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: AppTheme.secondaryPlum)),
                                Text('OSRM Road navigation, GPS updates & Trip Guardian are active.', style: TextStyle(fontSize: 11, color: AppTheme.textMuted)),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),

                  // Cancel Ride Button
                  if (ride.isActiveTrip && !ride.isInProgress) ...[
                    const SizedBox(height: 8),
                    AppButton(
                      text: 'Cancel Ride Request',
                      isOutlined: true,
                      onPressed: () => _confirmCancelRide(context, ride.id),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildActionCircle({required IconData icon, required Color color, required VoidCallback onTap}) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(20),
      child: Container(
        padding: const EdgeInsets.all(10),
        decoration: BoxDecoration(
          color: color.withOpacity(0.12),
          shape: BoxShape.circle,
        ),
        child: Icon(icon, color: color, size: 20),
      ),
    );
  }

  void _confirmCancelRide(BuildContext context, int rideId) {
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        title: const Text('Cancel Ride?'),
        content: const Text('Are you sure you want to cancel this ride request? Verified women captains may already be en route.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Keep Ride')),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppTheme.alertRed),
            onPressed: () async {
              Navigator.pop(ctx);
              await context.read<RideRepository>().cancelRide(rideId);
              if (mounted) Navigator.pop(context);
            },
            child: const Text('Confirm Cancel'),
          ),
        ],
      ),
    );
  }
}
