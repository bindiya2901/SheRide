import 'package:flutter/foundation.dart';
import '../core/constants/api_constants.dart';
import '../models/education_model.dart';
import '../services/api_service.dart';

class EducationRepository extends ChangeNotifier {
  List<DrivingLessonModel> _lessons = [];
  List<SheFixArticleModel> _shefixArticles = [];
  bool _isLoading = false;

  List<DrivingLessonModel> get lessons => _lessons;
  List<SheFixArticleModel> get shefixArticles => _shefixArticles;
  bool get isLoading => _isLoading;

  Future<void> fetchLessons() async {
    _isLoading = true;
    notifyListeners();

    try {
      final res = await ApiService.get(ApiConstants.drivingLessons);
      if (res is List) {
        _lessons = res.map((l) => DrivingLessonModel.fromJson(l)).toList();
      }
      _isLoading = false;
      notifyListeners();
    } catch (e) {
      _isLoading = false;
      debugPrint('Error fetching driving lessons: $e');
      notifyListeners();
    }
  }

  Future<bool> submitQuizProgress(int lessonId, int score) async {
    try {
      await ApiService.post(
        '/api/v1/education/lessons/$lessonId/progress',
        body: {'quiz_score': score, 'completed': true},
      );
      await fetchLessons();
      return true;
    } catch (e) {
      debugPrint('Error saving quiz progress: $e');
      return false;
    }
  }

  Future<void> fetchSheFixArticles() async {
    try {
      final res = await ApiService.get(ApiConstants.shefixArticles);
      if (res is List) {
        _shefixArticles = res.map((a) => SheFixArticleModel.fromJson(a)).toList();
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching SheFix articles: $e');
    }
  }

  Future<String> askAIHelpDesk(String message) async {
    try {
      final res = await ApiService.post(
        ApiConstants.aiChat,
        body: {'message': message},
      );
      return res['reply'] as String? ?? 'I am here to guide your safe ride with SheRide.';
    } catch (e) {
      return 'AI Help Desk is temporarily unreachable. For immediate assistance, tap SOS.';
    }
  }

  // Alias for backward compatibility
  Future<String> askAiAssistant(String message) => askAIHelpDesk(message);
}
