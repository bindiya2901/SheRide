import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'core/theme/app_theme.dart';
import 'features/admin/admin_dashboard_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/auth/profile_screen.dart';
import 'features/community/community_screen.dart';
import 'features/driver/driver_home_screen.dart';
import 'features/learn_driving/learn_driving_screen.dart';
import 'features/rider/rider_home_screen.dart';
import 'features/shefix/shefix_screen.dart';
import 'repositories/admin_repository.dart';
import 'repositories/auth_repository.dart';
import 'repositories/community_repository.dart';
import 'repositories/education_repository.dart';
import 'repositories/ride_repository.dart';
import 'repositories/safety_repository.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SheRideApp());
}

class SheRideApp extends StatelessWidget {
  const SheRideApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => AuthRepository()),
        ChangeNotifierProvider(create: (_) => RideRepository()),
        ChangeNotifierProvider(create: (_) => SafetyRepository()),
        ChangeNotifierProvider(create: (_) => CommunityRepository()),
        ChangeNotifierProvider(create: (_) => EducationRepository()),
        ChangeNotifierProvider(create: (_) => AdminRepository()),
      ],
      child: MaterialApp(
        title: 'SheRide: Women-Centric Smart Mobility',
        theme: AppTheme.lightTheme,
        debugShowCheckedModeBanner: false,
        home: const AuthWrapper(),
      ),
    );
  }
}

class AuthWrapper extends StatelessWidget {
  const AuthWrapper({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthRepository>();

    if (!auth.isAuthenticated) {
      return const LoginScreen();
    }

    final user = auth.currentUser!;
    return MainNavigationShell(userRole: user.role);
  }
}

class MainNavigationShell extends StatefulWidget {
  final String userRole;

  const MainNavigationShell({super.key, required this.userRole});

  @override
  State<MainNavigationShell> createState() => _MainNavigationShellState();
}

class _MainNavigationShellState extends State<MainNavigationShell> {
  int _currentIndex = 0;

  @override
  Widget build(BuildContext context) {
    final isDriver = widget.userRole == 'driver';
    final isAdmin = widget.userRole == 'admin';

    List<Widget> screens;
    List<NavigationDestination> destinations;

    if (isAdmin) {
      screens = const [
        AdminDashboardScreen(),
        RiderHomeScreen(),
        DriverHomeScreen(),
        ProfileScreen(),
      ];
      destinations = const [
        NavigationDestination(icon: Icon(Icons.admin_panel_settings_outlined), selectedIcon: Icon(Icons.admin_panel_settings), label: 'Admin'),
        NavigationDestination(icon: Icon(Icons.directions_car_outlined), selectedIcon: Icon(Icons.directions_car), label: 'Rider View'),
        NavigationDestination(icon: Icon(Icons.drive_eta_outlined), selectedIcon: Icon(Icons.drive_eta), label: 'Driver View'),
        NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Profile'),
      ];
    } else if (isDriver) {
      screens = const [
        DriverHomeScreen(),
        CommunityScreen(),
        SheFixScreen(),
        ProfileScreen(),
      ];
      destinations = const [
        NavigationDestination(icon: Icon(Icons.drive_eta_outlined), selectedIcon: Icon(Icons.drive_eta), label: 'Driver'),
        NavigationDestination(icon: Icon(Icons.groups_outlined), selectedIcon: Icon(Icons.groups), label: 'Tribes'),
        NavigationDestination(icon: Icon(Icons.build_outlined), selectedIcon: Icon(Icons.build), label: 'SheFix'),
        NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Profile'),
      ];
    } else {
      // Rider is default
      screens = const [
        RiderHomeScreen(),
        CommunityScreen(),
        LearnDrivingScreen(),
        SheFixScreen(),
        ProfileScreen(),
      ];
      destinations = const [
        NavigationDestination(icon: Icon(Icons.directions_car_outlined), selectedIcon: Icon(Icons.directions_car), label: 'Ride'),
        NavigationDestination(icon: Icon(Icons.groups_outlined), selectedIcon: Icon(Icons.groups), label: 'Tribes'),
        NavigationDestination(icon: Icon(Icons.school_outlined), selectedIcon: Icon(Icons.school), label: 'Learn'),
        NavigationDestination(icon: Icon(Icons.build_outlined), selectedIcon: Icon(Icons.build), label: 'SheFix'),
        NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Profile'),
      ];
    }

    final safeIndex = _currentIndex < screens.length ? _currentIndex : 0;

    return Scaffold(
      body: screens[safeIndex],
      bottomNavigationBar: NavigationBar(
        selectedIndex: safeIndex,
        onDestinationSelected: (idx) => setState(() => _currentIndex = idx),
        destinations: destinations,
      ),
    );
  }
}
