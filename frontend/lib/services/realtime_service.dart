import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../core/constants/api_constants.dart';
import '../models/trip_guardian_model.dart';

typedef LocationCallback = void Function(double lat, double lng, double heading);
typedef StatusCallback = void Function(String status, Map<String, dynamic> data);
typedef GuardianAlertCallback = void Function(TripGuardianEventModel alert);
typedef SOSAlertCallback = void Function(Map<String, dynamic> data);

class RealtimeService {
  WebSocketChannel? _channel;
  StreamSubscription? _subscription;
  Timer? _pingTimer;
  Timer? _reconnectTimer;

  int? _currentRideId;
  bool _isConnected = false;

  LocationCallback? onLocationUpdate;
  StatusCallback? onStatusUpdate;
  GuardianAlertCallback? onTripGuardianAlert;
  SOSAlertCallback? onSOSAlert;
  VoidCallback? onConnected;
  VoidCallback? onDisconnected;

  bool get isConnected => _isConnected;

  void connectToRide(int rideId) {
    if (_currentRideId == rideId && _isConnected) return;

    disconnect();
    _currentRideId = rideId;
    _establishConnection();
  }

  void _establishConnection() {
    if (_currentRideId == null) return;

    final wsUri = Uri.parse('${ApiConstants.wsUrl}/$_currentRideId');
    try {
      _channel = WebSocketChannel.connect(wsUri);
      _isConnected = true;
      onConnected?.call();

      _subscription = _channel!.stream.listen(
        (message) {
          _handleMessage(message);
        },
        onError: (err) {
          debugPrint('Realtime WS error: $err');
          _handleDisconnect();
        },
        onDone: () {
          debugPrint('Realtime WS closed');
          _handleDisconnect();
        },
      );

      // Start ping heartbeat every 20 seconds
      _pingTimer?.cancel();
      _pingTimer = Timer.periodic(const Duration(seconds: 20), (_) {
        if (_isConnected && _channel != null) {
          _channel!.sink.add('ping');
        }
      });
    } catch (e) {
      debugPrint('Failed to connect to WS: $e');
      _handleDisconnect();
    }
  }

  void _handleMessage(dynamic rawMessage) {
    try {
      final json = jsonDecode(rawMessage.toString());
      final event = json['event'] as String?;
      final data = json['data'] as Map<String, dynamic>? ?? {};

      switch (event) {
        case 'LOCATION_UPDATE':
          final lat = (data['latitude'] as num).toDouble();
          final lng = (data['longitude'] as num).toDouble();
          final heading = (data['heading'] as num?)?.toDouble() ?? 0.0;
          onLocationUpdate?.call(lat, lng, heading);
          break;

        case 'DRIVER_ASSIGNED':
        case 'DRIVER_ARRIVED':
        case 'TRIP_STARTED':
        case 'TRIP_COMPLETED':
        case 'TRIP_CANCELLED':
          final status = data['status'] as String? ?? event!;
          onStatusUpdate?.call(status, data);
          break;

        case 'TRIP_GUARDIAN_ALERT':
          final alert = TripGuardianEventModel(
            id: data['event_id'] as int? ?? 0,
            rideId: _currentRideId ?? 0,
            monitoringScore: (data['score'] as num?)?.toDouble() ?? 0.5,
            eventType: data['event_type'] as String? ?? 'CHECKIN_REQUIRED',
            userResponse: 'PENDING',
            createdAt: DateTime.now(),
          );
          onTripGuardianAlert?.call(alert);
          break;

        case 'SOS_ALERT_TRIGGERED':
          onSOSAlert?.call(data);
          break;
      }
    } catch (e) {
      debugPrint('Error parsing realtime payload: $e');
    }
  }

  void _handleDisconnect() {
    _isConnected = false;
    _pingTimer?.cancel();
    _subscription?.cancel();
    onDisconnected?.call();

    // Auto-reconnect after 3 seconds if ride is still active
    if (_currentRideId != null) {
      _reconnectTimer?.cancel();
      _reconnectTimer = Timer(const Duration(seconds: 3), () {
        debugPrint('Attempting realtime reconnect...');
        _establishConnection();
      });
    }
  }

  void disconnect() {
    _currentRideId = null;
    _isConnected = false;
    _pingTimer?.cancel();
    _reconnectTimer?.cancel();
    _subscription?.cancel();
    _channel?.sink.close();
    _channel = null;
  }
}
