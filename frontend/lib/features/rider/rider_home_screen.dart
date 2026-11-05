import 'dart:async';
import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_theme.dart';
import '../../repositories/auth_repository.dart';
import '../../repositories/ride_repository.dart';
import '../../services/location_service.dart';
import '../../shared/widgets/ai_helpdesk_fab.dart';
import '../../shared/widgets/app_button.dart';
import '../maps/osm_map_widget.dart';
import '../safety/sos_dialog.dart';
import '../safety/emergency_contacts_screen.dart';
import '../auth/profile_screen.dart';
import 'active_ride_screen.dart';
import 'rider_booking_screen.dart';

class RiderHomeScreen extends StatefulWidget {
  const RiderHomeScreen({super.key});

  @override
  State<RiderHomeScreen> createState() => _RiderHomeScreenState();
}

class _RiderHomeScreenState extends State<RiderHomeScreen> {
  LatLng _currentLocation = const LatLng(12.9716, 77.5946);
  String _currentAddress = 'Locating your GPS position...';
  bool _isLoadingLocation = true;

  final List<Map<String, dynamic>> _quickDestinations = [
    {'title': 'Safe PG Hostel', 'addr': 'Koramangala 4th Block, Bengaluru', 'icon': Icons.shield_outlined, 'coords': const LatLng(12.9352, 77.6245)},
    {'title': 'Office / Tech Park', 'addr': 'Embassy Golf Links, Domlur', 'icon': Icons.business_outlined, 'coords': const LatLng(12.9554, 77.6521)},
    {'title': 'Metro Station', 'addr': 'Indiranagar Metro Station', 'icon': Icons.train_outlined, 'coords': const LatLng(12.9784, 77.6408)},
    {'title': 'Home', 'addr': 'HSR Layout Sector 2, Bengaluru', 'icon': Icons.home_outlined, 'coords': const LatLng(12.9116, 77.6389)},
  ];

  @override
  void initState() {
    super.initState();
    _fetchCurrentLocation();
  }

  Future<void> _fetchCurrentLocation() async {
    try {
      final loc = await LocationService.getCurrentLocation();
      if (mounted) {
        setState(() {
          _currentLocation = loc.position;
          _currentAddress = loc.address;
          _isLoadingLocation = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _currentLocation = const LatLng(12.9716, 77.5946);
          _currentAddress = 'Bengaluru Central, Karnataka';
          _isLoadingLocation = false;
        });
      }
    }
  }

  void _navigateToBooking({String? initialDestAddress, LatLng? initialDestCoords}) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (_) => RiderBookingScreen(
          initialDestinationAddress: initialDestAddress,
          initialDestinationLoc: initialDestCoords,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final authRepo = context.watch<AuthRepository>();
    final rideRepo = context.watch<RideRepository>();
    final currentUser = authRepo.currentUser;

    // If rider currently has an active trip, prompt to resume
    final activeRide = rideRepo.activeRide;
    final bool hasActiveTrip = activeRide != null && activeRide.isActiveTrip;

    return Scaffold(
      floatingActionButton: const AiHelpdeskFab(),
      body: Stack(
        children: [
          // 1. Full-screen OpenStreetMap view
          OsmMapWidget(
            center: _currentLocation,
            pickupLoc: _currentLocation,
            zoom: 14.0,
          ),

          // 2. Top Header Bar: Greeting, Profile & SOS
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              child: Row(
                children: [
                  // App Brand Chip
                  Container(
                    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    decoration: BoxDecoration(
                      color: Colors.white,
                      borderRadius: BorderRadius.circular(24),
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withOpacity(0.08),
                          blurRadius: 8,
                          offset: const Offset(0, 2),
                        ),
                      ],
                    ),
                    child: Row(
                      children: [
                        CircleAvatar(
                          radius: 14,
                          backgroundColor: AppTheme.primaryPink.withOpacity(0.12),
                          child: const Icon(Icons.shield, color: AppTheme.primaryPink, size: 16),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          'SheRide',
                          style: TextStyle(
                            color: Colors.grey.shade900,
                            fontWeight: FontWeight.bold,
                            fontSize: 15,
                          ),
                        ),
                      ],
                    ),
                  ),

                  const Spacer(),

                  // SOS Button
                  InkWell(
                    onTap: () => SosDialog.show(context),
                    borderRadius: BorderRadius.circular(24),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                      decoration: BoxDecoration(
                        color: Colors.red.shade600,
                        borderRadius: BorderRadius.circular(24),
                        boxShadow: [
                          BoxShadow(
                            color: Colors.red.withOpacity(0.35),
                            blurRadius: 10,
                            offset: const Offset(0, 3),
                          ),
                        ],
                      ),
                      child: const Row(
                        children: [
                          Icon(Icons.emergency_share, color: Colors.white, size: 18),
                          SizedBox(width: 6),
                          Text(
                            'SOS',
                            style: TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.bold,
                              fontSize: 13,
                              letterSpacing: 0.5,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),

                  // Profile Icon
                  CircleAvatar(
                    backgroundColor: Colors.white,
                    radius: 20,
                    child: IconButton(
                      icon: const Icon(Icons.person_outline, color: AppTheme.primaryPink, size: 20),
                      onPressed: () {
                        Navigator.push(
                          context,
                          MaterialPageRoute(builder: (_) => const ProfileScreen()),
                        );
                      },
                    ),
                  ),
                ],
              ),
            ),
          ),

          // 3. Active Ride floating banner if in progress
          if (hasActiveTrip)
            Positioned(
              top: 100,
              left: 16,
              right: 16,
              child: InkWell(
                onTap: () {
                  Navigator.push(
                    context,
                    MaterialPageRoute(builder: (_) => ActiveRideScreen(rideId: activeRide.id)),
                  );
                },
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  decoration: BoxDecoration(
                    color: AppTheme.primaryPink,
                    borderRadius: BorderRadius.circular(16),
                    boxShadow: [
                      BoxShadow(
                        color: AppTheme.primaryPink.withOpacity(0.35),
                        blurRadius: 12,
                        offset: const Offset(0, 4),
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.directions_car, color: Colors.white),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Active Ride: ${activeRide.status.replaceAll('_', ' ')}',
                              style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold, fontSize: 13),
                            ),
                            Text(
                              activeRide.destinationAddress,
                              style: TextStyle(color: Colors.white.withOpacity(0.85), fontSize: 11),
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                            ),
                          ],
                        ),
                      ),
                      const Icon(Icons.arrow_forward_ios, color: Colors.white, size: 14),
                    ],
                  ),
                ),
              ),
            ),

          // 4. Bottom Main Action Card (Rapido-style "Book a Ride")
          Positioned(
            bottom: 0,
            left: 0,
            right: 0,
            child: Container(
              padding: const EdgeInsets.fromLTRB(20, 16, 20, 24),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withOpacity(0.10),
                    blurRadius: 16,
                    offset: const Offset(0, -4),
                  ),
                ],
              ),
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    // Pull indicator bar
                    Center(
                      child: Container(
                        width: 40,
                        height: 4,
                        decoration: BoxDecoration(
                          color: Colors.grey.shade300,
                          borderRadius: BorderRadius.circular(2),
                        ),
                      ),
                    ),
                    const SizedBox(height: 14),

                    // User greeting & current pickup location pill
                    Row(
                      children: [
                        CircleAvatar(
                          radius: 18,
                          backgroundColor: AppTheme.surfaceLightPink,
                          child: const Icon(Icons.female, color: AppTheme.primaryPink),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Hi, ${currentUser?.fullName.split(' ').first ?? 'Rider'}',
                                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                              ),
                              Row(
                                children: [
                                  const Icon(Icons.location_on, size: 12, color: Colors.green),
                                  const SizedBox(width: 4),
                                  Expanded(
                                    child: Text(
                                      _currentAddress,
                                      style: const TextStyle(fontSize: 11, color: AppTheme.textMuted),
                                      maxLines: 1,
                                      overflow: TextOverflow.ellipsis,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 16),

                    // PROMINENT "BOOK A RIDE" BUTTON (Rapido Style)
                    AppButton(
                      text: 'Book a Ride',
                      icon: Icons.two_wheeler,
                      onPressed: () => _navigateToBooking(),
                    ),
                    const SizedBox(height: 16),

                    // Quick destinations shortcuts
                    const Text(
                      'Popular Safe Destinations',
                      style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: AppTheme.textMuted),
                    ),
                    const SizedBox(height: 10),
                    SizedBox(
                      height: 38,
                      child: ListView.separated(
                        scrollDirection: Axis.horizontal,
                        itemCount: _quickDestinations.length,
                        separatorBuilder: (_, __) => const SizedBox(width: 8),
                        itemBuilder: (context, index) {
                          final item = _quickDestinations[index];
                          return InkWell(
                            onTap: () => _navigateToBooking(
                              initialDestAddress: item['addr'],
                              initialDestCoords: item['coords'],
                            ),
                            borderRadius: BorderRadius.circular(20),
                            child: Container(
                              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                              decoration: BoxDecoration(
                                color: AppTheme.surfaceLightPink.withOpacity(0.5),
                                border: Border.all(color: AppTheme.cardBorder),
                                borderRadius: BorderRadius.circular(20),
                              ),
                              child: Row(
                                children: [
                                  Icon(item['icon'] as IconData, size: 14, color: AppTheme.primaryPink),
                                  const SizedBox(width: 6),
                                  Text(
                                    item['title'],
                                    style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600),
                                  ),
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
