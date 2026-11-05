class DrivingLessonModel {
  final int id;
  final String title;
  final String category;
  final String? description;
  final int durationMinutes;
  final String contentMarkdown;
  final List<dynamic>? quiz;
  final bool completed;
  final int? quizScore;

  DrivingLessonModel({
    required this.id,
    required this.title,
    required this.category,
    this.description,
    this.durationMinutes = 15,
    this.contentMarkdown = '',
    this.quiz,
    this.completed = false,
    this.quizScore,
  });

  factory DrivingLessonModel.fromJson(Map<String, dynamic> json) {
    return DrivingLessonModel(
      id: json['id'] as int? ?? 0,
      title: json['title'] as String? ?? '',
      category: json['category'] as String? ?? 'General',
      description: json['description'] as String?,
      durationMinutes: json['duration_minutes'] as int? ?? 15,
      contentMarkdown: json['content_markdown'] as String? ?? '',
      quiz: json['quiz'] as List<dynamic>?,
      completed: json['completed'] as bool? ?? false,
      quizScore: json['quiz_score'] as int?,
    );
  }
}

class SheFixArticleModel {
  final int id;
  final String title;
  final String category;
  final String summary;
  final String contentMarkdown;
  final int priorityOrder;
  final String disclaimer;

  SheFixArticleModel({
    required this.id,
    required this.title,
    required this.category,
    required this.summary,
    required this.contentMarkdown,
    required this.priorityOrder,
    required this.disclaimer,
  });

  factory SheFixArticleModel.fromJson(Map<String, dynamic> json) {
    return SheFixArticleModel(
      id: json['id'] as int? ?? 0,
      title: json['title'] as String? ?? '',
      category: json['category'] as String? ?? 'General',
      summary: json['summary'] as String? ?? '',
      contentMarkdown: json['content_markdown'] as String? ?? '',
      priorityOrder: json['priority_order'] as int? ?? 1,
      disclaimer: json['disclaimer'] as String? ??
          'SheFix provides practical emergency assistance and does not replace a certified mechanic.',
    );
  }
}
