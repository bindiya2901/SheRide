import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/education_model.dart';
import '../../repositories/education_repository.dart';
import '../../shared/widgets/app_button.dart';

class LearnDrivingScreen extends StatefulWidget {
  const LearnDrivingScreen({super.key});

  @override
  State<LearnDrivingScreen> createState() => _LearnDrivingScreenState();
}

class _LearnDrivingScreenState extends State<LearnDrivingScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      context.read<EducationRepository>().fetchLessons();
    });
  }

  void _openLessonReader(BuildContext context, DrivingLessonModel lesson) {
    Navigator.push(
      context,
      MaterialPageRoute(builder: (ctx) => _LessonDetailScreen(lesson: lesson)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final repo = context.watch<EducationRepository>();
    final lessons = repo.lessons;

    return Scaffold(
      appBar: AppBar(title: const Text('Learn Driving Education')),
      body: repo.isLoading
          ? const Center(child: CircularProgressIndicator())
          : ListView.builder(
              padding: const EdgeInsets.all(16),
              itemCount: lessons.length,
              itemBuilder: (ctx, index) {
                final lesson = lessons[index];
                return Card(
                  margin: const EdgeInsets.only(bottom: 12),
                  child: ListTile(
                    contentPadding: const EdgeInsets.all(16),
                    leading: CircleAvatar(
                      radius: 24,
                      backgroundColor: lesson.completed ? Colors.teal.shade50 : AppTheme.primaryLight,
                      child: Icon(
                        lesson.completed ? Icons.check_circle : Icons.school_outlined,
                        color: lesson.completed ? AppTheme.accentTeal : AppTheme.primaryRose,
                      ),
                    ),
                    title: Text(
                      lesson.title,
                      style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
                    ),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const SizedBox(height: 4),
                        Text('${lesson.category} • ${lesson.durationMinutes} mins'),
                        if (lesson.description != null) ...[
                          const SizedBox(height: 4),
                          Text(lesson.description!, style: const TextStyle(fontSize: 12, color: AppTheme.textMuted)),
                        ],
                      ],
                    ),
                    trailing: const Icon(Icons.arrow_forward_ios, size: 16, color: AppTheme.textMuted),
                    onTap: () => _openLessonReader(context, lesson),
                  ),
                );
              },
            ),
    );
  }
}

class _LessonDetailScreen extends StatefulWidget {
  final DrivingLessonModel lesson;

  const _LessonDetailScreen({required this.lesson});

  @override
  State<_LessonDetailScreen> createState() => _LessonDetailScreenState();
}

class _LessonDetailScreenState extends State<_LessonDetailScreen> {
  int? _selectedQuizAnswer;
  bool _quizSubmitted = false;
  int _score = 0;

  void _submitQuiz() {
    final quizList = widget.lesson.quiz;
    if (quizList == null || quizList.isEmpty) return;

    final q = quizList.first as Map<String, dynamic>;
    final int correct = q['correct'] as int;

    final int calculatedScore = (_selectedQuizAnswer == correct) ? 100 : 0;
    setState(() {
      _score = calculatedScore;
      _quizSubmitted = true;
    });

    context.read<EducationRepository>().submitQuizProgress(widget.lesson.id, calculatedScore);
  }

  @override
  Widget build(BuildContext context) {
    final quizList = widget.lesson.quiz;

    return Scaffold(
      appBar: AppBar(title: Text(widget.lesson.title)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            MarkdownBody(
              data: widget.lesson.contentMarkdown,
              styleSheet: MarkdownStyleSheet(
                h1: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: AppTheme.primaryDark),
                h3: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: AppTheme.textDark),
                p: const TextStyle(fontSize: 14, height: 1.5),
              ),
            ),
            const SizedBox(height: 28),

            // Quiz Section if exists
            if (quizList != null && quizList.isNotEmpty) ...[
              const Divider(height: 32),
              const Text('Interactive Knowledge Check', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
              const SizedBox(height: 8),
              Builder(
                builder: (ctx) {
                  final q = quizList.first as Map<String, dynamic>;
                  final questionText = q['question'] as String;
                  final options = (q['options'] as List).cast<String>();

                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(questionText, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                      const SizedBox(height: 12),
                      ...List.generate(options.length, (idx) {
                        return RadioListTile<int>(
                          value: idx,
                          groupValue: _selectedQuizAnswer,
                          title: Text(options[idx]),
                          onChanged: _quizSubmitted ? null : (val) => setState(() => _selectedQuizAnswer = val),
                        );
                      }),
                      const SizedBox(height: 16),
                      if (!_quizSubmitted)
                        AppButton(
                          text: 'Submit Quiz Answer',
                          onPressed: _selectedQuizAnswer != null ? _submitQuiz : null,
                        )
                      else
                        Container(
                          padding: const EdgeInsets.all(16),
                          decoration: BoxDecoration(
                            color: _score == 100 ? Colors.teal.shade50 : Colors.red.shade50,
                            borderRadius: BorderRadius.circular(14),
                            border: Border.all(color: _score == 100 ? Colors.teal : Colors.red),
                          ),
                          child: Row(
                            children: [
                              Icon(_score == 100 ? Icons.check_circle : Icons.cancel, color: _score == 100 ? Colors.teal : Colors.red),
                              const SizedBox(width: 12),
                              Text(
                                _score == 100 ? 'Correct! Score: 100%' : 'Incorrect. Review guidelines and retry.',
                                style: const TextStyle(fontWeight: FontWeight.bold),
                              ),
                            ],
                          ),
                        ),
                    ],
                  );
                },
              ),
            ],
          ],
        ),
      ),
    );
  }
}
