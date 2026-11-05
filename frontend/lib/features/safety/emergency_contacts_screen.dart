import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../repositories/safety_repository.dart';
import '../../shared/widgets/app_button.dart';
import '../../shared/widgets/app_text_field.dart';

class EmergencyContactsScreen extends StatefulWidget {
  const EmergencyContactsScreen({super.key});

  @override
  State<EmergencyContactsScreen> createState() => _EmergencyContactsScreenState();
}

class _EmergencyContactsScreenState extends State<EmergencyContactsScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<SafetyRepository>().fetchEmergencyContacts();
    });
  }

  void _showAddContactDialog() {
    final nameCtrl = TextEditingController();
    final relationCtrl = TextEditingController(text: 'Guardian');
    final phoneCtrl = TextEditingController(text: '+91');

    showDialog(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Add Trusted Emergency Contact'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            AppTextField(controller: nameCtrl, label: 'Full Name', prefixIcon: Icons.person),
            const SizedBox(height: 12),
            AppTextField(controller: relationCtrl, label: 'Relationship', prefixIcon: Icons.family_restroom),
            const SizedBox(height: 12),
            AppTextField(controller: phoneCtrl, label: 'Phone Number', prefixIcon: Icons.phone, keyboardType: TextInputType.phone),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          ElevatedButton(
            onPressed: () async {
              if (nameCtrl.text.isNotEmpty && phoneCtrl.text.length >= 10) {
                final success = await context.read<SafetyRepository>().addEmergencyContact(
                      name: nameCtrl.text.trim(),
                      relationship: relationCtrl.text.trim(),
                      phoneNumber: phoneCtrl.text.trim(),
                    );
                if (success && mounted) Navigator.pop(ctx);
              }
            },
            child: const Text('Save Contact'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final safetyRepo = context.watch<SafetyRepository>();
    final contacts = safetyRepo.emergencyContacts;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Emergency Contacts'),
      ),
      body: contacts.isEmpty
          ? Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(Icons.contact_phone_outlined, size: 64, color: Colors.grey.shade400),
                    const SizedBox(height: 16),
                    const Text(
                      'No emergency contacts added yet',
                      style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'Add trusted guardians who will receive your live location when SOS is triggered.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: AppTheme.textMuted, fontSize: 13),
                    ),
                    const SizedBox(height: 24),
                    AppButton(
                      text: 'Add First Contact',
                      icon: Icons.add,
                      onPressed: _showAddContactDialog,
                    ),
                  ],
                ),
              ),
            )
          : ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: contacts.length,
              itemBuilder: (ctx, index) {
                final c = contacts[index];
                return Card(
                  child: ListTile(
                    leading: const CircleAvatar(
                      backgroundColor: AppTheme.primaryLight,
                      child: Icon(Icons.shield, color: AppTheme.primaryRose),
                    ),
                    title: Text(c.name, style: const TextStyle(fontWeight: FontWeight.bold)),
                    subtitle: Text('${c.relationship} • ${c.phoneNumber}'),
                    trailing: IconButton(
                      icon: const Icon(Icons.delete_outline, color: Colors.red),
                      onPressed: () => safetyRepo.deleteEmergencyContact(c.id),
                    ),
                  ),
                );
              },
            ),
      floatingActionButton: contacts.isNotEmpty
          ? FloatingActionButton(
              onPressed: _showAddContactDialog,
              child: const Icon(Icons.add),
            )
          : null,
    );
  }
}
