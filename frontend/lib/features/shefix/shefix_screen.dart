import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/education_model.dart';
import '../../repositories/education_repository.dart';

class SheFixScreen extends StatefulWidget {
  const SheFixScreen({super.key});

  @override
  State<SheFixScreen> createState() => _SheFixScreenState();
}

class _SheFixScreenState extends State<SheFixScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<EducationRepository>().fetchSheFixArticles();
    });
  }

  void _openArticle(BuildContext context, SheFixArticleModel article) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (ctx) => Scaffold(
          appBar: AppBar(title: Text(article.title)),
          body: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.amber.shade50,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.amber.shade300),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.warning_amber_rounded, color: Colors.amber),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          article.disclaimer,
                          style: TextStyle(fontSize: 12, color: Colors.brown.shade900),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 20),
                MarkdownBody(
                  data: article.contentMarkdown,
                  styleSheet: MarkdownStyleSheet(
                    h1: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: AppTheme.primaryDark),
                    h3: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: AppTheme.textDark),
                    p: const TextStyle(fontSize: 14, height: 1.5),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final repo = context.watch<EducationRepository>();
    final articles = repo.shefixArticles;

    return Scaffold(
      appBar: AppBar(title: const Text('SheFix Breakdown Assistance')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Prominent Mechanic Disclaimer Banner
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppTheme.primaryLight.withOpacity(0.4),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: AppTheme.primaryLight),
              ),
              child: const Row(
                children: [
                  Icon(Icons.handyman, color: AppTheme.primaryRose, size: 24),
                  SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'SheFix provides immediate roadside self-help and daily safety circle checks. It does not replace a professional mechanic.',
                      style: TextStyle(fontSize: 12, height: 1.3),
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 20),

            const Text(
              'Essential Roadside Guides',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),

            ...List.generate(articles.length, (index) {
              final a = articles[index];
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: AppTheme.primaryLight,
                    child: Icon(_getCategoryIcon(a.category), color: AppTheme.primaryRose),
                  ),
                  title: Text(a.title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                  subtitle: Text(a.summary, style: const TextStyle(fontSize: 12, color: AppTheme.textMuted), maxLines: 2),
                  trailing: const Icon(Icons.arrow_forward_ios, size: 14, color: AppTheme.textMuted),
                  onTap: () => _openArticle(context, a),
                ),
              );
            }),
          ],
        ),
      ),
    );
  }

  IconData _getCategoryIcon(String category) {
    switch (category.toLowerCase()) {
      case 'tyres':
        return Icons.tire_repair;
      case 'battery':
        return Icons.battery_charging_full;
      case 'fuel':
        return Icons.local_gas_station;
      case 'emergency checklist':
        return Icons.checklist;
      default:
        return Icons.build;
    }
  }
}
