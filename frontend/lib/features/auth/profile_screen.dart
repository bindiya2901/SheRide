import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/auth_repository.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/status_badge.dart';
import '../safety/emergency_contacts_screen.dart';
import '../verification/identity_verification_screen.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthRepository>();
    final user = auth.currentUser;

    if (user == null) {
      return const Scaffold(body: Center(child: Text('Not logged in')));
    }

    return Scaffold(
      appBar: AppBar(title: const Text('My Profile & Safety Settings')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            // Avatar & Name Card
            Card(
              margin: EdgeInsets.zero,
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 34,
                      backgroundColor: AppTheme.primaryLight,
                      child: Text(
                        user.fullName.isNotEmpty ? user.fullName[0].toUpperCase() : 'U',
                        style: const TextStyle(
                          fontSize: 28,
                          fontWeight: FontWeight.bold,
                          color: AppTheme.primaryRose,
                        ),
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  user.fullName,
                                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
                                ),
                              ),
                              if (user.isVerified)
                                const Icon(Icons.verified, color: AppTheme.accentTeal, size: 20),
                            ],
                          ),
                          const SizedBox(height: 4),
                          Text(user.email, style: const TextStyle(color: AppTheme.textMuted, fontSize: 13)),
                          const SizedBox(height: 6),
                          StatusBadge(status: user.role),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),

            // Settings Menu List
            _buildSettingTile(
              context,
              icon: Icons.shield_outlined,
              title: 'Identity Verification',
              subtitle: user.isVerified ? 'Verified Profile' : 'Pending Verification Review',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (ctx) => const IdentityVerificationScreen()),
                );
              },
            ),
            _buildSettingTile(
              context,
              icon: Icons.contact_phone_outlined,
              title: 'Emergency Contacts & SOS',
              subtitle: 'Manage family/guardian safety alerts',
              onTap: () {
                Navigator.push(
                  context,
                  MaterialPageRoute(builder: (ctx) => const EmergencyContactsScreen()),
                );
              },
            ),
            _buildSettingTile(
              context,
              icon: Icons.phone_android_outlined,
              title: 'Phone Number',
              subtitle: user.phone,
              onTap: () {},
            ),
            _buildSettingTile(
              context,
              icon: Icons.notifications_none_outlined,
              title: 'Safety & Realtime Notifications',
              subtitle: 'In-app real-time trip alerts enabled',
              onTap: () {},
            ),
            const SizedBox(height: 28),

            AppButton(
              text: 'Log Out',
              isOutlined: true,
              backgroundColor: Colors.red,
              icon: Icons.logout,
              onPressed: () => auth.logout(),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildSettingTile(
    BuildContext context, {
    required IconData icon,
    required String title,
    required String subtitle,
    required VoidCallback onTap,
  }) {
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: AppTheme.primaryLight.withOpacity(0.5),
          child: Icon(icon, color: AppTheme.primaryDark, size: 22),
        ),
        title: Text(title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
        subtitle: Text(subtitle, style: const TextStyle(fontSize: 12, color: AppTheme.textMuted)),
        trailing: const Icon(Icons.arrow_forward_ios, size: 14, color: AppTheme.textMuted),
        onTap: onTap,
      ),
    );
  }
}
