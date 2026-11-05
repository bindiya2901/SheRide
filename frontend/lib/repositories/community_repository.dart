import 'package:flutter/foundation.dart';
import '../core/constants/api_constants.dart';
import '../models/community_model.dart';
import '../services/api_service.dart';

class CommunityRepository extends ChangeNotifier {
  List<TribeModel> _tribes = [];
  List<PostModel> _posts = [];
  bool _isLoading = false;

  List<TribeModel> get tribes => _tribes;
  List<PostModel> get posts => _posts;
  bool get isLoading => _isLoading;

  Future<void> fetchTribes() async {
    try {
      final res = await ApiService.get(ApiConstants.communityTribes);
      if (res is List) {
        _tribes = res.map((t) => TribeModel.fromJson(t)).toList();
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error fetching tribes: $e');
    }
  }

  Future<void> fetchPosts({int? tribeId}) async {
    _isLoading = true;
    notifyListeners();

    try {
      final Map<String, String>? query = tribeId != null ? {'tribe_id': tribeId.toString()} : null;
      final res = await ApiService.get(ApiConstants.communityPosts, queryParams: query);
      if (res is List) {
        _posts = res.map((p) => PostModel.fromJson(p)).toList();
      }
      _isLoading = false;
      notifyListeners();
    } catch (e) {
      _isLoading = false;
      debugPrint('Error fetching community posts: $e');
      notifyListeners();
    }
  }

  Future<bool> createPost({
    required String title,
    required String content,
    String category = 'Safety Tip',
    int? tribeId,
  }) async {
    try {
      await ApiService.post(
        ApiConstants.communityPosts,
        body: {
          'title': title,
          'content': content,
          'category': category,
          'tribe_id': tribeId,
        },
      );
      await fetchPosts(tribeId: tribeId);
      return true;
    } catch (e) {
      debugPrint('Error creating post: $e');
      return false;
    }
  }

  Future<void> toggleLike(int postId) async {
    try {
      final res = await ApiService.post('/api/v1/community/posts/$postId/like');
      final isLiked = res['is_liked'] as bool;
      final count = res['likes_count'] as int;

      final index = _posts.indexWhere((p) => p.id == postId);
      if (index != -1) {
        _posts[index] = _posts[index].copyWith(isLiked: isLiked, likesCount: count);
        notifyListeners();
      }
    } catch (e) {
      debugPrint('Error toggling like: $e');
    }
  }

  Future<List<CommentModel>> getComments(int postId) async {
    try {
      final res = await ApiService.get('/api/v1/community/posts/$postId/comments');
      if (res is List) {
        return res.map((c) => CommentModel.fromJson(c)).toList();
      }
    } catch (e) {
      debugPrint('Error fetching comments: $e');
    }
    return [];
  }

  Future<bool> addComment(int postId, String comment) async {
    try {
      await ApiService.post(
        '/api/v1/community/posts/$postId/comments',
        body: {'comment': comment},
      );
      final index = _posts.indexWhere((p) => p.id == postId);
      if (index != -1) {
        _posts[index] = _posts[index].copyWith(
          commentsCount: _posts[index].commentsCount + 1,
        );
        notifyListeners();
      }
      return true;
    } catch (e) {
      return false;
    }
  }
}
