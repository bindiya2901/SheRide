import 'dart:async';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/constants/api_constants.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/auth_repository.dart';
import '../../repositories/ride_repository.dart';
import '../../services/api_service.dart';
import '../../services/location_service.dart';
import '../../shared/widgets/app_button.dart';
import 'driver_active_trip_screen.dart';
import 'driver_application_screen.dart';

class DriverHomeScreen extends StatefulWidget {
  const DriverHomeScreen({super.key});

  @override
  State<DriverHomeScreen> createState() => _DriverHomeScreenState();
}

class _DriverHomeScreenState extends State<DriverHomeScreen> {
  bool _isOnline = false;
  Map<String, dynamic>? _driverProfile;
  Timer? _refreshTimer;
  bool _isLoading = false;

  @override
  void initState() {
    super.initState();
    _loadDriverStatus();
    _refreshTimer = Timer.periodic(const Duration(seconds: 4), (_) {
      if (_isOnline) {
        context.read<RideRepository>().fetchAvailableRides();
      }
    });
  }

  @override
  void dispose() {
    _refreshTimer?.cancel();
    super.dispose();
  }

  Future<void> _loadDriverStatus() async {
    setState(() => _isLoading = true);
    try {
      final res = await ApiService.get(ApiConstants.driverMe);
      if (mounted) {
        setState(() {
          _driverProfile = res as Map<String, dynamic>;
          _isOnline = res['driver']?['is_online'] ?? false;
          _isLoading = false;
        });
        if (_isOnline) {
          context.read<RideRepository>().fetchAvailableRides();
        }
      }
    } catch (e) {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _toggleOnline(bool value) async {
    setState(() => _isLoading = true);
    final loc = await LocationService.getCurrentLocation();

    try {
      final res = await ApiService.post(
        ApiConstants.driverToggleOnline,
        body: {
          'is_online': value,
          'latitude': loc.position.latitude,
          'longitude': loc.position.longitude,
        },
      );
      if (mounted) {
        setState(() {
          _isOnline = res['is_online'] ?? value;
          _isLoading = false;
        });
        if (_isOnline) {
          context.read<RideRepository>().fetchAvailableRides();
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() => _isLoading = false);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Cannot go online: $e')),
        );
      }
    }
  }

  Future<void> _acceptRide(int rideId) async {
    final rideRepo = context.read<RideRepository>();
    final success = await rideRepo.acceptRide(rideId);
    if (success && mounted) {
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (ctx) => DriverActiveTripScreen(rideId: rideId),
        ),
      );
    } else if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(rideRepo.errorMessage ?? 'Failed to accept ride.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = context.watch<AuthRepository>().currentUser;
    final rideRepo = context.watch<RideRepository>();
    final available = rideRepo.availableRides;

    final appData = _driverProfile?['application'] as Map<String, dynamic>?;
    final driverData = _driverProfile?['driver'] as Map<String, dynamic>?;
    final bool isApproved = driverData?['approved'] == true;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Driver Console', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
            Text(user?.fullName ?? 'Driver', style: const TextStyle(fontSize: 12, color: AppTheme.textMuted)),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () {
              _loadDriverStatus();
              if (_isOnline) rideRepo.fetchAvailableRides();
            },
          ),
        ],
      ),
      body: _isLoading && _driverProfile == null
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Application Status Banner (if pending/rejected/none)
                  if (!isApproved) ...[
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: Colors.orange.shade50,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: Colors.orange.shade200),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              const Icon(Icons.info_outline, color: Colors.orange),
                              const SizedBox(width: 8),
                              Text(
                                appData == null ? 'Onboarding Required' : 'Application ${appData['status']?.toString().toUpperCase()}',
                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                              ),
                            ],
                          ),
                          const SizedBox(height: 8),
                          Text(
                            appData == null
                                ? 'Submit your vehicle details and driving license to start accepting rides.'
                                : (appData['status'] == 'pending'
                                    ? 'Your driver application is currently under administrative review.'
                                    : 'Reason: ${appData['rejection_reason'] ?? "Please resubmit documents"}'),
                            style: const TextStyle(fontSize: 13, height: 1.3),
                          ),
                          const SizedBox(height: 12),
                          AppButton(
                            text: appData == null ? 'Apply to Drive' : 'Update Application',
                            onPressed: () {
                              Navigator.push(
                                context,
                                MaterialPageRoute(
                                  builder: (ctx) => const DriverApplicationScreen(),
                                ),
                              ).then((_) => _loadDriverStatus());
                            },
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 20),
                  ],

                  // Online/Offline Switch Card
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Row(
                        children: [
                          CircleAvatar(
                            radius: 24,
                            backgroundColor: _isOnline ? Colors.green.shade50 : Colors.grey.shade100,
                            child: Icon(
                              Icons.power_settings_new,
                              color: _isOnline ? Colors.green : Colors.grey,
                              size: 28,
                            ),
                          ),
                          const SizedBox(width: 14),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  _isOnline ? 'YOU ARE ONLINE' : 'YOU ARE OFFLINE',
                                  style: TextStyle(
                                    fontWeight: FontWeight.bold,
                                    fontSize: 16,
                                    color: _isOnline ? Colors.green.shade800 : AppTheme.textDark,
                                  ),
                                ),
                                Text(
                                  _isOnline ? 'Receiving incoming ride requests' : 'Go online to receive rides',
                                  style: const TextStyle(fontSize: 12, color: AppTheme.textMuted),
                                ),
                              ],
                            ),
                          ),
                          Switch(
                            value: _isOnline,
                            activeColor: Colors.green,
                            onChanged: isApproved ? _toggleOnline : null,
                          ),
                        ],
                      ),
                    ),
                  ),

                  const SizedBox(height: 24),

                  // Incoming Ride Requests Header
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Incoming Ride Requests',
                        style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                        decoration: BoxDecoration(
                          color: AppTheme.primaryLight,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Text(
                          '${available.length} Available',
                          style: const TextStyle(
                            color: AppTheme.primaryDark,
                            fontWeight: FontWeight.bold,
                            fontSize: 12,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),

                  if (!_isOnline)
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 40),
                        child: Column(
                          children: [
                            Icon(Icons.wifi_off, size: 54, color: Colors.grey.shade300),
                            const SizedBox(height: 12),
                            const Text(
                              'You are currently offline',
                              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                            ),
                            const Text(
                              'Switch toggle to Online to receive nearby ride requests.',
                              style: TextStyle(color: AppTheme.textMuted, fontSize: 13),
                            ),
                          ],
                        ),
                      ),
                    )
                  else if (available.isEmpty)
                    Center(
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 40),
                        child: Column(
                          children: [
                            const CircularProgressIndicator(strokeWidth: 2),
                            const SizedBox(height: 16),
                            const Text('Listening for nearby ride requests...', style: TextStyle(fontWeight: FontWeight.bold)),
                            const Text('Rider requests will appear here in real time without refreshing.', style: TextStyle(fontSize: 12, color: AppTheme.textMuted)),
                          ],
                        ),
                      ),
                    )
                  else
                    ListView.builder(
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      itemCount: available.length,
                      itemBuilder: (ctx, index) {
                        final req = available[index];
                        final int rideId = req['ride_id'];
                        final fare = req['estimated_fare'];
                        final dist = req['distance_to_pickup_km'];

                        return Card(
                          margin: const EdgeInsets.only(bottom: 12),
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Row(
                                      children: [
                                        const Icon(Icons.person, color: AppTheme.primaryRose, size: 20),
                                        const SizedBox(width: 6),
                                        Text(
                                          req['rider_name'] ?? 'Rider',
                                          style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                                        ),
                                      ],
                                    ),
                                    Text(
                                      '₹${fare.toStringAsFixed(2)}',
                                      style: const TextStyle(
                                        fontSize: 20,
                                        fontWeight: FontWeight.bold,
                                        color: AppTheme.primaryDark,
                                      ),
                                    ),
                                  ],
                                ),
                                const Divider(height: 20),
                                Row(
                                  children: [
                                    const Icon(Icons.near_me, size: 16, color: AppTheme.accentTeal),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        req['pickup_address'] ?? 'Pickup',
                                        style: const TextStyle(fontSize: 13),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 6),
                                Row(
                                  children: [
                                    const Icon(Icons.location_on, size: 16, color: AppTheme.safetyAlertRed),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        req['destination_address'] ?? 'Destination',
                                        style: const TextStyle(fontSize: 13, color: AppTheme.textMuted),
                                        maxLines: 1,
                                        overflow: TextOverflow.ellipsis,
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 12),
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      'Pickup is $dist km away',
                                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: AppTheme.accentTeal),
                                    ),
                                    ElevatedButton(
                                      onPressed: () => _acceptRide(rideId),
                                      style: ElevatedButton.styleFrom(
                                        backgroundColor: AppTheme.primaryRose,
                                        padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 10),
                                      ),
                                      child: const Text('Accept Ride'),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        );
                      },
                    ),
                ],
              ),
            ),
    );
  }
}
