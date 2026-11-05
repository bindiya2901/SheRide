import 'dart:async';
import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/ride_repository.dart';
import '../../services/location_service.dart';
import '../../services/routing_service.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/status_badge.dart';
import '../maps/osm_map_widget.dart';

class DriverActiveTripScreen extends StatefulWidget {
  final int rideId;

  const DriverActiveTripScreen({super.key, required this.rideId});

  @override
  State<DriverActiveTripScreen> createState() => _DriverActiveTripScreenState();
}

class _DriverActiveTripScreenState extends State<DriverActiveTripScreen> {
  Timer? _gpsBroadcastTimer;
  List<LatLng> _routePoints = [];
  double _currentLat = 12.9716;
  double _currentLng = 77.5946;
  int _simulationStep = 0;
  final TextEditingController _inlineOtpCtrl = TextEditingController();
  bool _isVerifyingOtp = false;

  @override
  void initState() {
    super.initState();
    _initTrip();
    _startLocationBroadcaster();
  }

  @override
  void dispose() {
    _gpsBroadcastTimer?.cancel();
    _inlineOtpCtrl.dispose();
    super.dispose();
  }

  Future<void> _initTrip() async {
    final rideRepo = context.read<RideRepository>();
    final ride = await rideRepo.fetchRideDetails(widget.rideId);
    rideRepo.startActiveRideAutoSync(widget.rideId);

    final routeRes = await RoutingService.getRoadRoute(
      LatLng(ride.pickupLatitude, ride.pickupLongitude),
      LatLng(ride.destinationLatitude, ride.destinationLongitude),
    );

    if (mounted) {
      setState(() {
        _routePoints = routeRes.polylinePoints;
        _currentLat = ride.pickupLatitude;
        _currentLng = ride.pickupLongitude;
      });
    }
  }

  void _startLocationBroadcaster() {
    _gpsBroadcastTimer = Timer.periodic(const Duration(seconds: 3), (timer) async {
      final rideRepo = context.read<RideRepository>();
      final ride = rideRepo.activeRide;
      if (ride == null || !ride.isActiveTrip) {
        timer.cancel();
        return;
      }

      // If route points exist, smoothly step driver location along route for simulation
      if (_routePoints.isNotEmpty && ride.isInProgress) {
        _simulationStep = (_simulationStep + 1) % _routePoints.length;
        _currentLat = _routePoints[_simulationStep].latitude;
        _currentLng = _routePoints[_simulationStep].longitude;
      } else {
        final loc = await LocationService.getCurrentLocation();
        _currentLat = loc.position.latitude;
        _currentLng = loc.position.longitude;
      }

      await rideRepo.updateDriverLocation(
        widget.rideId,
        _currentLat,
        _currentLng,
        heading: 90.0,
      );
    });
  }

  Future<void> _verifyOtpCode(String code) async {
    if (code.length != 4) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a 4-digit OTP')),
      );
      return;
    }

    setState(() => _isVerifyingOtp = true);
    final success = await context.read<RideRepository>().verifyOtp(widget.rideId, code);
    if (mounted) {
      setState(() => _isVerifyingOtp = false);
      if (success) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: AppTheme.safetyTeal,
            content: Text('✓ OTP Verified! Trip is now IN PROGRESS. Safe journey!'),
          ),
        );
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            backgroundColor: AppTheme.alertRed,
            content: Text('Invalid OTP code. Please ask the rider for the 4 digits on their screen.'),
          ),
        );
      }
    }
  }

  void _showRequestRouteChangeDialog(int rideId) {
    final reasonCtrl = TextEditingController(text: 'Road closure / Traffic diversion');
    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Request Route Change'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Rider approval is required before changing the approved route, unless an emergency occurs.',
              style: TextStyle(fontSize: 12, color: AppTheme.textMuted),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: reasonCtrl,
              decoration: const InputDecoration(
                labelText: 'Reason for Detour',
                border: OutlineInputBorder(),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () async {
              Navigator.pop(ctx);
              final ok = await context.read<RideRepository>().requestRouteChange(
                rideId,
                reason: reasonCtrl.text.trim(),
              );
              if (mounted) {
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(ok ? 'Detour request sent to rider for approval.' : 'Failed to send detour request.'),
                  ),
                );
              }
            },
            child: const Text('Send Request'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final rideRepo = context.watch<RideRepository>();
    final ride = rideRepo.activeRide;

    if (ride == null) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    final pickup = LatLng(ride.pickupLatitude, ride.pickupLongitude);
    final destination = LatLng(ride.destinationLatitude, ride.destinationLongitude);
    final driverLoc = LatLng(_currentLat, _currentLng);

    return Scaffold(
      appBar: AppBar(
        title: Text('Trip #${ride.id} Console'),
        actions: [
          StatusBadge(status: ride.status),
          const SizedBox(width: 16),
        ],
      ),
      body: Stack(
        children: [
          // Live Map
          Positioned.fill(
            child: OSMMapWidget(
              pickupLocation: pickup,
              destinationLocation: destination,
              driverLocation: driverLoc,
              routePolyline: _routePoints,
            ),
          ),

          // Bottom Action Console
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            child: Container(
              padding: const EdgeInsets.all(20),
              decoration: const BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
                boxShadow: [
                  BoxShadow(color: Colors.black12, blurRadius: 18, offset: Offset(0, -6)),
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

                  // Destination & Fare Header
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              ride.isDriverAssigned ? 'Pickup Rider at:' : 'Drop-off Destination:',
                              style: const TextStyle(fontSize: 11, color: AppTheme.textMuted),
                            ),
                            Text(
                              ride.isDriverAssigned ? ride.pickupAddress : ride.destinationAddress,
                              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: AppTheme.textDark),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                            const SizedBox(height: 2),
                            Row(
                              children: [
                                const Icon(Icons.verified_outlined, size: 12, color: Colors.teal),
                                const SizedBox(width: 4),
                                Text(
                                  'Approved Route: ${(ride.selectedRoutePreference ?? "safe_short").toUpperCase().replaceAll("_", " + ")}',
                                  style: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold, color: Colors.teal),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 10),
                      Text(
                        '₹${ride.estimatedFare.toStringAsFixed(2)}',
                        style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: AppTheme.secondaryPlum),
                      ),
                    ],
                  ),
                  const Divider(height: 20),

                  // ==========================================================
                  // 1. DRIVER_ASSIGNED: Mark Arrived at Pickup
                  // ==========================================================
                  if (ride.isDriverAssigned) ...[
                    const Text(
                      'Navigate to the rider\'s pickup point. Once there, tap below:',
                      style: TextStyle(fontSize: 12, color: AppTheme.textMuted),
                    ),
                    const SizedBox(height: 12),
                    AppButton(
                      text: 'I Have Arrived at Pickup',
                      icon: Icons.pin_drop,
                      onPressed: () async {
                        await rideRepo.markDriverArrived(ride.id);
                      },
                    ),
                  ],

                  // ==========================================================
                  // 2. DRIVER_ARRIVED: Enter Rider's 4-Digit OTP PIN
                  // ==========================================================
                  if (ride.isDriverArrived) ...[
                    Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: AppTheme.primaryLight.withOpacity(0.4),
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: AppTheme.primaryRose, width: 1.5),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Row(
                            children: [
                              Icon(Icons.pin, color: AppTheme.primaryRose, size: 22),
                              SizedBox(width: 8),
                              Text(
                                'ASK RIDER FOR 4-DIGIT OTP PIN',
                                style: TextStyle(fontWeight: FontWeight.bold, fontSize: 13, color: AppTheme.secondaryPlum),
                              ),
                            ],
                          ),
                          const SizedBox(height: 4),
                          const Text(
                            'The rider\'s SheRide screen displays a 4-digit PIN. Enter it below to start trip:',
                            style: TextStyle(fontSize: 11, color: AppTheme.textMuted),
                          ),
                          const SizedBox(height: 12),
                          Row(
                            children: [
                              Expanded(
                                child: TextField(
                                  controller: _inlineOtpCtrl,
                                  keyboardType: TextInputType.number,
                                  maxLength: 4,
                                  textAlign: TextAlign.center,
                                  style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold, letterSpacing: 6),
                                  decoration: InputDecoration(
                                    counterText: '',
                                    hintText: '••••',
                                    fillColor: Colors.white,
                                    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
                                    contentPadding: const EdgeInsets.symmetric(vertical: 10),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 10),
                              ElevatedButton(
                                onPressed: _isVerifyingOtp ? null : () => _verifyOtpCode(_inlineOtpCtrl.text),
                                style: ElevatedButton.styleFrom(
                                  backgroundColor: AppTheme.safetyTeal,
                                  foregroundColor: Colors.white,
                                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
                                  shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                                ),
                                child: _isVerifyingOtp
                                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                                    : const Row(
                                        mainAxisSize: MainAxisSize.min,
                                        children: [
                                          Icon(Icons.check, size: 18),
                                          SizedBox(width: 6),
                                          Text('Start Trip', style: TextStyle(fontWeight: FontWeight.bold)),
                                        ],
                                      ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  ],

                  // ==========================================================
                  // 3. IN_PROGRESS: Complete Trip
                  // ==========================================================
                  if (ride.isInProgress) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: AppTheme.safetyTealLight,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: AppTheme.safetyTeal.withOpacity(0.3)),
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.navigation, color: AppTheme.safetyTeal, size: 20),
                          SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              'Broadcasting live GPS coordinates every 3s. Trip Guardian active.',
                              style: TextStyle(fontSize: 11, color: AppTheme.secondaryPlum, fontWeight: FontWeight.bold),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton.icon(
                        icon: const Icon(Icons.alt_route, size: 16),
                        label: const Text('Request Route Change / Detour'),
                        onPressed: () => _showRequestRouteChangeDialog(ride.id),
                      ),
                    ),
                    const SizedBox(height: 10),
                    AppButton(
                      text: 'Complete Trip & Request Fare',
                      icon: Icons.check_circle,
                      backgroundColor: AppTheme.secondaryPlum,
                      onPressed: () async {
                        final success = await rideRepo.completeRide(ride.id);
                        if (success && mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(
                              backgroundColor: AppTheme.safetyTeal,
                              content: Text('Trip marked COMPLETED. Payment recorded.'),
                            ),
                          );
                          Navigator.pop(context);
                        }
                      },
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
}
