class TribeModel {
  final int id;
  final String name;
  final String description;
  final String category;
  final int membersCount;
  final bool isMember;

  TribeModel({
    required this.id,
    required this.name,
    required this.description,
    required this.category,
    required this.membersCount,
    this.isMember = false,
  });

  factory TribeModel.fromJson(Map<String, dynamic> json) {
    return TribeModel(
      id: json['id'] as int? ?? 0,
      name: json['name'] as String? ?? '',
      description: json['description'] as String? ?? '',
      category: json['category'] as String? ?? 'General',
      membersCount: json['members_count'] as int? ?? 1,
      isMember: json['is_member'] as bool? ?? false,
    );
  }
}

class PostModel {
  final int id;
  final String title;
  final String content;
  final String category;
  final String? imageUrl;
  final String authorName;
  final int authorId;
  final int likesCount;
  final int commentsCount;
  final bool isLiked;
  final DateTime createdAt;

  PostModel({
    required this.id,
    required this.title,
    required this.content,
    required this.category,
    this.imageUrl,
    required this.authorName,
    required this.authorId,
    required this.likesCount,
    required this.commentsCount,
    required this.isLiked,
    required this.createdAt,
  });

  factory PostModel.fromJson(Map<String, dynamic> json) {
    return PostModel(
      id: json['id'] as int? ?? 0,
      title: json['title'] as String? ?? '',
      content: json['content'] as String? ?? '',
      category: json['category'] as String? ?? 'Safety Tip',
      imageUrl: json['image_url'] as String?,
      authorName: json['author_name'] as String? ?? 'Community Member',
      authorId: json['author_id'] as int? ?? 0,
      likesCount: json['likes_count'] as int? ?? 0,
      commentsCount: json['comments_count'] as int? ?? 0,
      isLiked: json['is_liked'] as bool? ?? false,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at']) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  PostModel copyWith({
    int? likesCount,
    bool? isLiked,
    int? commentsCount,
  }) {
    return PostModel(
      id: id,
      title: title,
      content: content,
      category: category,
      imageUrl: imageUrl,
      authorName: authorName,
      authorId: authorId,
      likesCount: likesCount ?? this.likesCount,
      commentsCount: commentsCount ?? this.commentsCount,
      isLiked: isLiked ?? this.isLiked,
      createdAt: createdAt,
    );
  }
}

class CommentModel {
  final int id;
  final int userId;
  final String userName;
  final String comment;
  final DateTime createdAt;

  CommentModel({
    required this.id,
    required this.userId,
    required this.userName,
    required this.comment,
    required this.createdAt,
  });

  factory CommentModel.fromJson(Map<String, dynamic> json) {
    return CommentModel(
      id: json['id'] as int? ?? 0,
      userId: json['user_id'] as int? ?? 0,
      userName: json['user_name'] as String? ?? 'User',
      comment: json['comment'] as String? ?? '',
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at']) ?? DateTime.now()
          : DateTime.now(),
    );
  }
}
