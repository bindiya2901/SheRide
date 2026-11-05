import 'dart:math';

class GeoUtils {
  /// Haversine straight-line distance in kilometers:
  /// a = sin²(Δlat/2) + cos(lat1)*cos(lat2)*sin²(Δlon/2)
  /// c = 2 * atan2(√a, √(1-a))
  /// distance = 6371 * c
  static double haversineDistanceKm(
    double lat1,
    double lon1,
    double lat2,
    double lon2,
  ) {
    const double r = 6371.0; // Earth radius in km
    final double phi1 = _degreesToRadians(lat1);
    final double phi2 = _degreesToRadians(lat2);
    final double deltaPhi = _degreesToRadians(lat2 - lat1);
    final double deltaLambda = _degreesToRadians(lon2 - lon1);

    final double a = sin(deltaPhi / 2.0) * sin(deltaPhi / 2.0) +
        cos(phi1) * cos(phi2) * sin(deltaLambda / 2.0) * sin(deltaLambda / 2.0);

    final double c = 2.0 * atan2(sqrt(a), sqrt(1.0 - a));
    return r * c;
  }

  static double _degreesToRadians(double degrees) {
    return degrees * pi / 180.0;
  }

  static String formatDistance(double km) {
    if (km < 1.0) {
      return '${(km * 1000).round()} m';
    }
    return '${km.toStringAsFixed(1)} km';
  }

  static String formatDuration(double minutes) {
    if (minutes < 60) {
      return '${minutes.round()} mins';
    }
    final int hours = (minutes / 60).floor();
    final int remainingMins = (minutes % 60).round();
    return '$hours hr $remainingMins min';
  }
}
