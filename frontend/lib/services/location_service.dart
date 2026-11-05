import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

class LocationResult {
  final LatLng position;
  final String address;
  final double accuracy;
  final double speed;
  final double heading;
  final bool isSimulatedFallback;
  final String? permissionStatus;

  LocationResult({
    required this.position,
    this.address = 'Current GPS Location, Bengaluru',
    this.accuracy = 5.0,
    this.speed = 0.0,
    this.heading = 0.0,
    this.isSimulatedFallback = false,
    this.permissionStatus,
  });
}

class LocationService {
  // Default central Bangalore coordinates used as fallback for emulator/dev testing
  static const LatLng defaultBengaluruCenter = LatLng(12.9716, 77.5946);

  static Future<LocationResult> getCurrentLocation() async {
    bool serviceEnabled;
    LocationPermission permission;

    try {
      serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        return LocationResult(
          position: defaultBengaluruCenter,
          isSimulatedFallback: true,
          permissionStatus: 'Location service disabled on device. Using simulated Bengaluru coordinates.',
        );
      }

      permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
        if (permission == LocationPermission.denied) {
          return LocationResult(
            position: defaultBengaluruCenter,
            isSimulatedFallback: true,
            permissionStatus: 'Permission denied by user. Using fallback coordinates.',
          );
        }
      }

      if (permission == LocationPermission.deniedForever) {
        return LocationResult(
          position: defaultBengaluruCenter,
          isSimulatedFallback: true,
          permissionStatus: 'Permission denied permanently in system settings.',
        );
      }

      // Actual hardware GPS location
      final pos = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 8),
        ),
      );

      return LocationResult(
        position: LatLng(pos.latitude, pos.longitude),
        address: 'Current Location (GPS Active)',
        accuracy: pos.accuracy,
        speed: pos.speed,
        heading: pos.heading,
        isSimulatedFallback: false,
        permissionStatus: 'Hardware GPS Active',
      );
    } catch (e) {
      debugPrint('Location acquisition fallback: $e');
      return LocationResult(
        position: defaultBengaluruCenter,
        isSimulatedFallback: true,
        permissionStatus: 'Fallback GPS mode active (Emulator/Test)',
      );
    }
  }

  static Stream<LocationResult> getPositionStream() {
    return Geolocator.getPositionStream(
      locationSettings: const LocationSettings(
        accuracy: LocationAccuracy.high,
        distanceFilter: 3,
      ),
    ).map((pos) => LocationResult(
      position: LatLng(pos.latitude, pos.longitude),
      address: 'Current Location (Live GPS)',
      accuracy: pos.accuracy,
      speed: pos.speed,
      heading: pos.heading,
      isSimulatedFallback: false,
      permissionStatus: 'Hardware GPS Live Stream Active',
    ));
  }
}
