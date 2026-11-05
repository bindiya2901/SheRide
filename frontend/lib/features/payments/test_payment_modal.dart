import 'package:flutter/material.dart';
import 'package:razorpay_flutter/razorpay_flutter.dart';

import '../../core/constants/api_constants.dart';
import '../../services/api_service.dart';

class TestPaymentModal extends StatefulWidget {
  final int rideId;
  final double amount;
  final VoidCallback onPaymentSuccess;

  const TestPaymentModal({
    super.key,
    required this.rideId,
    required this.amount,
    required this.onPaymentSuccess,
  });

  static Future<void> show(
    BuildContext context, {
    required int rideId,
    required double amount,
    required VoidCallback onPaymentSuccess,
  }) {
    return showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => TestPaymentModal(
        rideId: rideId,
        amount: amount,
        onPaymentSuccess: onPaymentSuccess,
      ),
    );
  }

  @override
  State<TestPaymentModal> createState() =>
      _TestPaymentModalState();
}

class _TestPaymentModalState extends State<TestPaymentModal> {
  late Razorpay _razorpay;

  bool _isLoading = false;
  bool _paymentCompleted = false;

  String? _error;

  Map<String, dynamic>? _orderData;

  @override
  void initState() {
    super.initState();

    _razorpay = Razorpay();

    _razorpay.on(
      Razorpay.EVENT_PAYMENT_SUCCESS,
      _handlePaymentSuccess,
    );

    _razorpay.on(
      Razorpay.EVENT_PAYMENT_ERROR,
      _handlePaymentError,
    );

    _razorpay.on(
      Razorpay.EVENT_EXTERNAL_WALLET,
      _handleExternalWallet,
    );

    _createOrder();
  }

  // ---------------------------------------
  // CREATE ORDER
  // ---------------------------------------

  Future<void> _createOrder() async {
    if (_isLoading) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final response = await ApiService.post(
        ApiConstants.paymentCreateOrder,
        body: {
          'ride_id': widget.rideId,
        },
      );

      if (!mounted) return;

      setState(() {
        _orderData = Map<String, dynamic>.from(response);
        _isLoading = false;
      });
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _isLoading = false;
        _error = 'Unable to create payment order: $e';
      });
    }
  }

  // ---------------------------------------
  // OPEN RAZORPAY CHECKOUT
  // ---------------------------------------

  Future<void> _startPayment() async {
    if (_orderData == null) {
      await _createOrder();
    }

    if (_orderData == null || !mounted) return;

    try {
      final customer =
          _orderData!['customer'] as Map<String, dynamic>;

      final options = {
        'key': _orderData!['key_id'],
        'amount': _orderData!['amount'],
        'currency': 'INR',
        'name': 'SheRide',
        'description': 'Ride Payment',
        'order_id': _orderData!['order_id'],
        'prefill': {
          'name': customer['name'] ?? '',
          'email': customer['email'] ?? '',
          'contact': customer['contact'] ?? '',
        },
        'theme': {
          'color': '#C2185B',
        },
      };

      _razorpay.open(options);
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _error = 'Unable to open Razorpay Checkout: $e';
      });
    }
  }

  // ---------------------------------------
  // PAYMENT SUCCESS
  // ---------------------------------------

  Future<void> _handlePaymentSuccess(
    PaymentSuccessResponse response,
  ) async {
    if (_paymentCompleted) return;

    final orderId = response.orderId;
    final paymentId = response.paymentId;
    final signature = response.signature;

    if (orderId == null ||
        paymentId == null ||
        signature == null) {
      if (!mounted) return;

      setState(() {
        _error = 'Razorpay returned incomplete payment details.';
      });

      return;
    }

    if (!mounted) return;

    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      final result = await ApiService.post(
        ApiConstants.paymentVerify,
        body: {
          'order_id': orderId,
          'razorpay_payment_id': paymentId,
          'razorpay_signature': signature,
        },
      );

      if (!mounted) return;

      if (result['success'] == true &&
          result['status'] == 'completed') {
        _paymentCompleted = true;

        Navigator.of(context).pop();

        widget.onPaymentSuccess();
      } else {
        setState(() {
          _isLoading = false;
          _error = 'Payment is not yet captured. Please check again.';
        });
      }
    } catch (e) {
      if (!mounted) return;

      setState(() {
        _isLoading = false;
        _error = 'Payment verification failed: $e';
      });
    }
  }

  // ---------------------------------------
  // PAYMENT FAILURE
  // ---------------------------------------

  void _handlePaymentError(
    PaymentFailureResponse response,
  ) {
    if (!mounted) return;

    setState(() {
      _isLoading = false;
      _error = response.message ??
          'Payment failed. Please try again.';
    });
  }

  // ---------------------------------------
  // EXTERNAL WALLET
  // ---------------------------------------

  void _handleExternalWallet(
    ExternalWalletResponse response,
  ) {
    if (!mounted) return;

    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          'Selected wallet: ${response.walletName ?? "External wallet"}',
        ),
      ),
    );
  }

  @override
  void dispose() {
    _razorpay.clear();
    super.dispose();
  }

  // ---------------------------------------
  // UI
  // ---------------------------------------

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.fromLTRB(
        22,
        24,
        22,
        MediaQuery.of(context).viewInsets.bottom + 24,
      ),
      decoration: const BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.vertical(
          top: Radius.circular(28),
        ),
      ),
      child: SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 45,
              height: 5,
              decoration: BoxDecoration(
                color: Colors.grey.shade300,
                borderRadius: BorderRadius.circular(10),
              ),
            ),

            const SizedBox(height: 24),

            const Icon(
              Icons.shield_rounded,
              color: Color(0xFFC2185B),
              size: 55,
            ),

            const SizedBox(height: 12),

            const Text(
              'SheRide SafePay',
              style: TextStyle(
                fontSize: 23,
                fontWeight: FontWeight.bold,
              ),
            ),

            const SizedBox(height: 6),

            const Text(
              'Secure payment powered by Razorpay',
              style: TextStyle(
                color: Colors.grey,
                fontSize: 13,
              ),
            ),

            const SizedBox(height: 25),

            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: const Color(0xFFFCE4EC),
                borderRadius: BorderRadius.circular(18),
              ),
              child: Column(
                children: [
                  const Text(
                    'Total Ride Fare',
                    style: TextStyle(
                      color: Colors.black54,
                    ),
                  ),

                  const SizedBox(height: 8),

                  Text(
                    '₹${widget.amount.toStringAsFixed(2)}',
                    style: const TextStyle(
                      fontSize: 30,
                      fontWeight: FontWeight.bold,
                      color: Color(0xFFC2185B),
                    ),
                  ),
                ],
              ),
            ),

            const SizedBox(height: 22),

            if (_isLoading)
              const CircularProgressIndicator(
                color: Color(0xFFC2185B),
              )
            else
              SizedBox(
                width: double.infinity,
                height: 52,
                child: ElevatedButton.icon(
                  onPressed: _orderData == null
                      ? _createOrder
                      : _startPayment,
                  icon: const Icon(Icons.lock),
                  label: Text(
                    _orderData == null
                        ? 'Create Payment Order'
                        : 'Pay ₹${widget.amount.toStringAsFixed(2)}',
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFFC2185B),
                    foregroundColor: Colors.white,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(14),
                    ),
                  ),
                ),
              ),

            if (_error != null) ...[
              const SizedBox(height: 16),

              Text(
                _error!,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  color: Colors.red,
                  fontSize: 12,
                ),
              ),

              TextButton(
                onPressed: _createOrder,
                child: const Text('Retry'),
              ),
            ],

            const SizedBox(height: 15),

            const Text(
              'TEST MODE • Secure Razorpay Checkout',
              style: TextStyle(
                fontSize: 11,
                color: Colors.grey,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }
}