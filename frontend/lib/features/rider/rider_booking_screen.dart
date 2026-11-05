import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_theme.dart';
import '../../core/utils/geo_utils.dart';
import '../../repositories/ride_repository.dart';
import '../../services/location_service.dart';
import '../../services/routing_service.dart';
import '../../shared/widgets/app_button.dart';
import '../maps/osm_map_widget.dart';
import 'active_ride_screen.dart';

class RiderBookingScreen extends StatefulWidget {
  final String? initialDestinationAddress;
  final LatLng? initialDestinationLoc;

  const RiderBookingScreen({
    super.key,
    this.initialDestinationAddress,
    this.initialDestinationLoc,
  });

  @override
  State<RiderBookingScreen> createState() => _RiderBookingScreenState();
}

class _RiderBookingScreenState extends State<RiderBookingScreen> {
  final TextEditingController _pickupCtrl = TextEditingController();
  final TextEditingController _destinationCtrl = TextEditingController();

  LatLng? _pickupLoc;
  LatLng? _destLoc;

  String _selectedVehicle = 'auto'; // 'bike', 'auto', 'car'
  String _selectedRoutePref = 'safe_short'; // 'safe', 'short', 'safe_short'

  List<RouteAlternative> _routeAlternatives = [];
  RouteAlternative? _selectedAlternative;
  bool _isLoadingRoutes = false;
  bool _isBooking = false;
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
    if (widget.initialDestinationAddress != null && widget.initialDestinationAddress!.isNotEmpty) {
      _destinationCtrl.text = widget.initialDestinationAddress!;
      _destLoc = widget.initialDestinationLoc ?? const LatLng(12.9352, 77.6245);
    }
    _setInitialPickupLocation();
  }

  Future<void> _setInitialPickupLocation() async {
    try {
      final loc = await LocationService.getCurrentLocation();
      if (mounted) {
        setState(() {
          _pickupLoc = loc.position;
          _pickupCtrl.text = 'Current Location (${loc.address.split(',').first})';
        });
        if (_destLoc != null) {
          _fetchRouteAlternatives();
        }
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _pickupLoc = const LatLng(12.9716, 77.5946);
          _pickupCtrl.text = 'Indiranagar 100ft Road, Bengaluru';
        });
      }
    }
  }

  Future<void> _useCurrentGpsLocation() async {
    final loc = await LocationService.getCurrentLocation();
    setState(() {
      _pickupLoc = loc.position;
      _pickupCtrl.text = 'Current GPS Location';
    });
    if (_destLoc != null) {
      _fetchRouteAlternatives();
    }
  }

  void _onDestinationSelected(String title, LatLng coords) {
    setState(() {
      _destinationCtrl.text = title;
      _destLoc = coords;
    });
    if (_pickupLoc != null) {
      _fetchRouteAlternatives();
    }
  }

  Future<void> _fetchRouteAlternatives() async {
    if (_pickupLoc == null || _destLoc == null) return;

    setState(() {
      _isLoadingRoutes = true;
      _errorMessage = null;
    });

    try {
      final alts = await RoutingService.getRouteAlternatives(_pickupLoc!, _destLoc!);
      if (mounted) {
        setState(() {
          _routeAlternatives = alts;
          _selectedAlternative = alts.firstWhere(
            (a) => a.preference == _selectedRoutePref,
            orElse: () => alts.first,
          );
          _isLoadingRoutes = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isLoadingRoutes = false;
          _errorMessage = 'Unable to compute routes: $e';
        });
      }
    }
  }

  double _calculateFare(double distKm, double durationMins) {
    double base = 20.0;
    double perKm = 10.0;
    double perMin = 1.0;
    double minFare = 30.0;

    if (_selectedVehicle == 'bike') {
      base = 15.0;
      perKm = 8.0;
      minFare = 25.0;
    } else if (_selectedVehicle == 'car') {
      base = 35.0;
      perKm = 15.0;
      minFare = 60.0;
    }

    final raw = base + (distKm * perKm) + (durationMins * perMin);
    return raw > minFare ? (raw.roundToDouble()) : minFare;
  }

  Future<void> _confirmAndBookRide() async {
    if (_pickupLoc == null || _destLoc == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please select both pickup and destination locations.')),
      );
      return;
    }

    setState(() => _isBooking = true);
    final rideRepo = context.read<RideRepository>();

    try {
      final polylineStr = _selectedAlternative?.polylinePoints
          .map((p) => '${p.latitude},${p.longitude}')
          .join(';');

      final newRide = await rideRepo.createRide(
        pickupAddress: _pickupCtrl.text.trim().isEmpty ? 'Pickup Location' : _pickupCtrl.text.trim(),
        destinationAddress: _destinationCtrl.text.trim().isEmpty ? 'Destination' : _destinationCtrl.text.trim(),
        pickupLat: _pickupLoc!.latitude,
        pickupLng: _pickupLoc!.longitude,
        destLat: _destLoc!.latitude,
        destLng: _destLoc!.longitude,
        vehicleType: _selectedVehicle,
        selectedRoutePreference: _selectedRoutePref,
        selectedRoutePolyline: polylineStr,
      );

      if (mounted) {
        setState(() => _isBooking = false);
        if (newRide != null) {
          Navigator.pushReplacement(
            context,
            MaterialPageRoute(
              builder: (_) => ActiveRideScreen(rideId: newRide.id),
            ),
          );
        } else {
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text(rideRepo.errorMessage ?? 'Booking failed. Try again.')),
          );
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() => _isBooking = false);
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error booking ride: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final activeAlt = _selectedAlternative ??
        (_routeAlternatives.isNotEmpty ? _routeAlternatives.first : null);
    final double dist = activeAlt?.distanceKm ?? 6.5;
    final double duration = activeAlt?.durationMinutes ?? 18.0;
    final double fare = _calculateFare(dist, duration);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Book a SheRide'),
        elevation: 0,
      ),
      body: Column(
        children: [
          // 1. Pickup & Destination Input Panel (Rapido style)
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            decoration: BoxDecoration(
              color: Colors.white,
              boxShadow: [
                BoxShadow(
                  color: Colors.black.withOpacity(0.06),
                  blurRadius: 8,
                  offset: const Offset(0, 3),
                ),
              ],
            ),
            child: Column(
              children: [
                // Pickup row
                Row(
                  children: [
                    const Icon(Icons.my_location, color: Colors.green, size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: _pickupCtrl,
                        decoration: const InputDecoration(
                          hintText: 'Enter Pickup Location',
                          border: InputBorder.none,
                          isDense: true,
                          contentPadding: EdgeInsets.symmetric(vertical: 8),
                        ),
                        onSubmitted: (val) {
                          _pickupLoc = const LatLng(12.9716, 77.5946);
                          if (_destLoc != null) _fetchRouteAlternatives();
                        },
                      ),
                    ),
                    IconButton(
                      icon: const Icon(Icons.gps_fixed, size: 20, color: AppTheme.primaryPink),
                      tooltip: 'Use current GPS location',
                      onPressed: _useCurrentGpsLocation,
                    ),
                  ],
                ),
                const Divider(height: 1),
                // Destination row
                Row(
                  children: [
                    const Icon(Icons.location_on, color: Colors.red, size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: TextField(
                        controller: _destinationCtrl,
                        decoration: const InputDecoration(
                          hintText: 'Where to? Enter Destination',
                          border: InputBorder.none,
                          isDense: true,
                          contentPadding: EdgeInsets.symmetric(vertical: 8),
                        ),
                        onSubmitted: (val) {
                          _destLoc = const LatLng(12.9352, 77.6245);
                          if (_pickupLoc != null) _fetchRouteAlternatives();
                        },
                      ),
                    ),
                    if (_destLoc == null)
                      TextButton(
                        onPressed: () {
                          _onDestinationSelected('Koramangala Sony Signal', const LatLng(12.9352, 77.6245));
                        },
                        child: const Text('Sample Dest', style: TextStyle(fontSize: 12)),
                      ),
                  ],
                ),
              ],
            ),
          ),

          // 2. OpenStreetMap Preview
          Expanded(
            flex: 4,
            child: Stack(
              children: [
                OsmMapWidget(
                  center: _pickupLoc ?? const LatLng(12.9716, 77.5946),
                  pickupLoc: _pickupLoc,
                  destinationLoc: _destLoc,
                  routePoints: activeAlt?.polylinePoints ?? [],
                  zoom: 13.5,
                ),
                if (_isLoadingRoutes)
                  Container(
                    color: Colors.black.withOpacity(0.15),
                    child: const Center(
                      child: CircularProgressIndicator(),
                    ),
                  ),
              ],
            ),
          ),

          // 3. Selection & Confirmation Drawer
          Expanded(
            flex: 6,
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Vehicle Selector (SheBike, SheAuto, SheCab)
                  const Text(
                    'Select Women-Driven Vehicle',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      _buildVehicleOption('bike', 'SheBike', Icons.two_wheeler, '₹${_calculateFare(dist, duration) - 15}'),
                      const SizedBox(width: 8),
                      _buildVehicleOption('auto', 'SheAuto', Icons.electric_rickshaw, '₹${_calculateFare(dist, duration)}'),
                      const SizedBox(width: 8),
                      _buildVehicleOption('car', 'SheCab', Icons.local_taxi, '₹${_calculateFare(dist, duration) + 35}'),
                    ],
                  ),
                  const SizedBox(height: 16),

                  // Route Preference Alternatives
                  const Text(
                    'Choose Route Preference',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
                  ),
                  const SizedBox(height: 8),
                  ..._buildRouteAlternativeTiles(),

                  const SizedBox(height: 16),

                  // Fare & Confirmation Card
                  Container(
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppTheme.surfaceLightPink,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(color: AppTheme.cardBorder),
                    ),
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '₹${fare.toStringAsFixed(0)}',
                              style: const TextStyle(
                                fontSize: 22,
                                fontWeight: FontWeight.bold,
                                color: AppTheme.primaryPink,
                              ),
                            ),
                            Text(
                              '${dist.toStringAsFixed(1)} km  •  ${duration.toStringAsFixed(0)} mins',
                              style: const TextStyle(fontSize: 12, color: AppTheme.textMuted),
                            ),
                          ],
                        ),
                        Row(
                          children: [
                            const Icon(Icons.shield_outlined, color: Colors.teal, size: 18),
                            const SizedBox(width: 4),
                            Text(
                              '${activeAlt?.safetyScore ?? 95}% Safety Index',
                              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: Colors.teal),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  AppButton(
                    text: 'Confirm & Book ${_selectedVehicle == 'bike' ? 'SheBike' : (_selectedVehicle == 'auto' ? 'SheAuto' : 'SheCab')}',
                    icon: Icons.check_circle_outline,
                    isLoading: _isBooking,
                    onPressed: _confirmAndBookRide,
                  ),
                  const SizedBox(height: 12),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildVehicleOption(String key, String title, IconData icon, String priceTag) {
    final isSelected = _selectedVehicle == key;
    return Expanded(
      child: InkWell(
        onTap: () {
          setState(() => _selectedVehicle = key);
        },
        borderRadius: BorderRadius.circular(12),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 8),
          decoration: BoxDecoration(
            color: isSelected ? AppTheme.primaryPink.withOpacity(0.08) : Colors.white,
            border: Border.all(
              color: isSelected ? AppTheme.primaryPink : AppTheme.cardBorder,
              width: isSelected ? 2 : 1,
            ),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Column(
            children: [
              Icon(icon, color: isSelected ? AppTheme.primaryPink : Colors.black87, size: 28),
              const SizedBox(height: 4),
              Text(
                title,
                style: TextStyle(
                  fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                  fontSize: 13,
                  color: isSelected ? AppTheme.primaryPink : Colors.black87,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                priceTag,
                style: const TextStyle(fontSize: 11, color: AppTheme.textMuted),
              ),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _buildRouteAlternativeTiles() {
    if (_routeAlternatives.isEmpty) {
      return [
        const Padding(
          padding: EdgeInsets.symmetric(vertical: 8),
          child: Text('Calculating safe and short route options...', style: TextStyle(fontSize: 12, color: AppTheme.textMuted)),
        )
      ];
    }

    return _routeAlternatives.map((alt) {
      final isSelected = _selectedRoutePref == alt.preference;
      return Container(
        margin: const EdgeInsets.only(bottom: 8),
        decoration: BoxDecoration(
          color: isSelected ? Colors.teal.shade50.withOpacity(0.5) : Colors.white,
          border: Border.all(
            color: isSelected ? AppTheme.accentTeal : AppTheme.cardBorder,
            width: isSelected ? 2 : 1,
          ),
          borderRadius: BorderRadius.circular(12),
        ),
        child: RadioListTile<String>(
          value: alt.preference,
          groupValue: _selectedRoutePref,
          dense: true,
          activeColor: AppTheme.accentTeal,
          onChanged: (val) {
            if (val != null) {
              setState(() {
                _selectedRoutePref = val;
                _selectedAlternative = alt;
              });
            }
          },
          title: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                alt.title,
                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
              ),
              if (alt.isRecommended)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                  decoration: BoxDecoration(
                    color: AppTheme.accentTeal,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text('RECOMMENDED', style: TextStyle(color: Colors.white, fontSize: 9, fontWeight: FontWeight.bold)),
                ),
            ],
          ),
          subtitle: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(alt.description, style: const TextStyle(fontSize: 11, color: AppTheme.textMuted)),
              const SizedBox(height: 2),
              Text(
                '${alt.distanceKm.toStringAsFixed(1)} km  •  ${alt.durationMinutes.toStringAsFixed(0)} mins  •  ${alt.safetyScore}% Safety Score',
                style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Colors.teal.shade800),
              ),
            ],
          ),
        ),
      );
    }).toList();
  }
}
