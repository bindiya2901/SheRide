import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import '../../core/theme/app_theme.dart';

class OSMMapWidget extends StatefulWidget {
  final LatLng pickupLocation;
  final LatLng? destinationLocation;
  final LatLng? driverLocation;
  final List<LatLng> routePolyline;
  final double initialZoom;
  final bool showRecenterButton;

  const OSMMapWidget({
    super.key,
    required this.pickupLocation,
    this.destinationLocation,
    this.driverLocation,
    this.routePolyline = const [],
    this.initialZoom = 13.0,
    this.showRecenterButton = true,
  });

  @override
  State<OSMMapWidget> createState() => _OSMMapWidgetState();
}

class _OSMMapWidgetState extends State<OSMMapWidget> {
  final MapController _mapController = MapController();
  bool _mapReady = false;

  void _recenterMap() {
    final target = widget.driverLocation ?? widget.pickupLocation;
    if (_mapReady) {
      _mapController.move(target, _mapController.camera.zoom);
    }
  }

  @override
  void didUpdateWidget(covariant OSMMapWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Auto-follow driver's live location when it changes
    if (_mapReady &&
        widget.driverLocation != null &&
        widget.driverLocation != oldWidget.driverLocation) {
      _mapController.move(
        widget.driverLocation!,
        _mapController.camera.zoom,
      );
    }
    // Also re-fit when route polyline changes significantly
    if (widget.routePolyline.isNotEmpty &&
        widget.routePolyline.length != oldWidget.routePolyline.length &&
        _mapReady) {
      _fitBounds();
    }
  }

  void _fitBounds() {
    if (widget.routePolyline.isEmpty) return;
    try {
      final bounds = LatLngBounds.fromPoints(widget.routePolyline);
      _mapController.fitCamera(
        CameraFit.bounds(
          bounds: bounds,
          padding: const EdgeInsets.all(50),
        ),
      );
    } catch (_) {
      // bounds calculation can fail with insufficient points
    }
  }

  @override
  Widget build(BuildContext context) {
    final center = widget.driverLocation ?? widget.pickupLocation;

    return Stack(
      children: [
        FlutterMap(
          mapController: _mapController,
          options: MapOptions(
            initialCenter: center,
            initialZoom: widget.initialZoom,
            minZoom: 4,
            maxZoom: 18,
          ),
          children: [
            // OpenStreetMap Standard Tiles
            TileLayer(
              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              userAgentPackageName: 'com.sheride.app',
            ),

            // Road Routing Polyline
            if (widget.routePolyline.isNotEmpty)
              PolylineLayer(
                polylines: [
                  Polyline(
                    points: widget.routePolyline,
                    strokeWidth: 5.0,
                    color: AppTheme.primaryRose,
                  ),
                ],
              ),

            // Markers Layer
            MarkerLayer(
              markers: [
                // Pickup Marker
                Marker(
                  point: widget.pickupLocation,
                  width: 44,
                  height: 44,
                  child: Container(
                    decoration: BoxDecoration(
                      color: AppTheme.accentTeal,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: AppTheme.accentTeal.withOpacity(0.4),
                          blurRadius: 8,
                          spreadRadius: 2,
                        ),
                      ],
                    ),
                    child: const Icon(Icons.my_location, color: Colors.white, size: 24),
                  ),
                ),

                // Destination Marker
                if (widget.destinationLocation != null)
                  Marker(
                    point: widget.destinationLocation!,
                    width: 44,
                    height: 44,
                    child: Container(
                      decoration: BoxDecoration(
                        color: AppTheme.safetyAlertRed,
                        shape: BoxShape.circle,
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.safetyAlertRed.withOpacity(0.4),
                            blurRadius: 8,
                            spreadRadius: 2,
                          ),
                        ],
                      ),
                      child: const Icon(Icons.location_on, color: Colors.white, size: 26),
                    ),
                  ),

                // Driver Live Location Marker
                if (widget.driverLocation != null)
                  Marker(
                    point: widget.driverLocation!,
                    width: 50,
                    height: 50,
                    child: Container(
                      decoration: BoxDecoration(
                        color: AppTheme.secondaryViolet,
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.white, width: 2.5),
                        boxShadow: [
                          BoxShadow(
                            color: AppTheme.secondaryViolet.withOpacity(0.5),
                            blurRadius: 10,
                            spreadRadius: 3,
                          ),
                        ],
                      ),
                      child: const Icon(Icons.directions_car, color: Colors.white, size: 28),
                    ),
                  ),
              ],
            ),
          ],
        ),

        // Recenter / Focus Button
        if (widget.showRecenterButton)
          Positioned(
            right: 16,
            bottom: 24,
            child: FloatingActionButton.small(
              heroTag: 'recenter_map_btn',
              onPressed: _recenterMap,
              backgroundColor: Colors.white,
              foregroundColor: AppTheme.primaryRose,
              child: const Icon(Icons.gps_fixed),
            ),
          ),
      ],
    );
  }
}

// Convenient adapter for alternate parameter names
class OsmMapWidget extends StatelessWidget {
  final LatLng? center;
  final LatLng? pickupLoc;
  final LatLng? destinationLoc;
  final LatLng? driverLocation;
  final List<LatLng>? routePoints;
  final double? zoom;
  final bool showRecenterButton;

  const OsmMapWidget({
    super.key,
    this.center,
    this.pickupLoc,
    this.destinationLoc,
    this.driverLocation,
    this.routePoints,
    this.zoom,
    this.showRecenterButton = true,
  });

  @override
  Widget build(BuildContext context) {
    final effectivePickup = pickupLoc ?? center ?? const LatLng(12.9716, 77.5946);
    return OSMMapWidget(
      pickupLocation: effectivePickup,
      destinationLocation: destinationLoc,
      driverLocation: driverLocation,
      routePolyline: routePoints ?? const [],
      initialZoom: zoom ?? 13.5,
      showRecenterButton: showRecenterButton,
    );
  }
}
