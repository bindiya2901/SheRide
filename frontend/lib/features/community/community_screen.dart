import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../../core/theme/app_theme.dart';
import '../../models/community_model.dart';
import '../../repositories/community_repository.dart';
import '../../shared/widgets/app_text_field.dart';

class CommunityScreen extends StatefulWidget {
  const CommunityScreen({super.key});

  @override
  State<CommunityScreen> createState() => _CommunityScreenState();
}

class _CommunityScreenState extends State<CommunityScreen> with SingleTickerProviderStateMixin {
  late TabController _tabController;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 2, vsync: this);
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final repo = context.read<CommunityRepository>();
      repo.fetchPosts();
      repo.fetchTribes();
    });
  }

  void _showCreatePostDialog() {
    final titleCtrl = TextEditingController();
    final contentCtrl = TextEditingController();
    String category = 'Safety Tip';

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('Share with Ride Tribes'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                AppTextField(controller: titleCtrl, label: 'Post Title', prefixIcon: Icons.title),
                const SizedBox(height: 12),
                DropdownButtonFormField<String>(
                  value: category,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: const [
                    DropdownMenuItem(value: 'Safety Tip', child: Text('Safety Tip')),
                    DropdownMenuItem(value: 'Night Commute', child: Text('Night Commute Alert')),
                    DropdownMenuItem(value: 'Group Ride', child: Text('Group Ride Coordination')),
                    DropdownMenuItem(value: 'Vehicle Tip', child: Text('Vehicle Maintenance Tip')),
                  ],
                  onChanged: (val) {
                    if (val != null) setDialogState(() => category = val);
                  },
                ),
                const SizedBox(height: 12),
                AppTextField(
                  controller: contentCtrl,
                  label: 'Share your tip, safe route, or query...',
                  maxLines: 4,
                ),
                const SizedBox(height: 8),
                const Text(
                  'Privacy Note: Never publish private live ride locations or passenger numbers to the public feed.',
                  style: TextStyle(fontSize: 11, color: AppTheme.textMuted),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            ElevatedButton(
              onPressed: () async {
                if (titleCtrl.text.isNotEmpty && contentCtrl.text.isNotEmpty) {
                  await context.read<CommunityRepository>().createPost(
                        title: titleCtrl.text.trim(),
                        content: contentCtrl.text.trim(),
                        category: category,
                      );
                  if (mounted) Navigator.pop(ctx);
                }
              },
              child: const Text('Publish Post'),
            ),
          ],
        ),
      ),
    );
  }

  void _showCommentsModal(BuildContext context, PostModel post) {
    final commentCtrl = TextEditingController();
    final repo = context.read<CommunityRepository>();

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (ctx) => Container(
        height: MediaQuery.of(context).size.height * 0.7,
        padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
        decoration: const BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
        ),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.all(16),
              child: Row(
                children: [
                  const Icon(Icons.comment, color: AppTheme.primaryRose),
                  const SizedBox(width: 8),
                  Text('Comments on "${post.title}"', style: const TextStyle(fontWeight: FontWeight.bold)),
                  const Spacer(),
                  IconButton(icon: const Icon(Icons.close), onPressed: () => Navigator.pop(ctx)),
                ],
              ),
            ),
            Expanded(
              child: FutureBuilder<List<CommentModel>>(
                future: repo.getComments(post.id),
                builder: (ctx, snapshot) {
                  if (snapshot.connectionState == ConnectionState.waiting) {
                    return const Center(child: CircularProgressIndicator());
                  }
                  final comments = snapshot.data ?? [];
                  if (comments.isEmpty) {
                    return const Center(child: Text('No comments yet. Be the first to reply!'));
                  }
                  return ListView.builder(
                    itemCount: comments.length,
                    itemBuilder: (ctx, idx) {
                      final c = comments[idx];
                      return ListTile(
                        leading: CircleAvatar(
                          backgroundColor: AppTheme.primaryLight,
                          child: Text(c.userName[0], style: const TextStyle(color: AppTheme.primaryDark)),
                        ),
                        title: Text(c.userName, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13)),
                        subtitle: Text(c.comment),
                      );
                    },
                  );
                },
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: commentCtrl,
                      decoration: const InputDecoration(hintText: 'Add a helpful comment...'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    icon: const Icon(Icons.send, color: AppTheme.primaryRose),
                    onPressed: () async {
                      if (commentCtrl.text.isNotEmpty) {
                        await repo.addComment(post.id, commentCtrl.text.trim());
                        commentCtrl.clear();
                        Navigator.pop(ctx);
                      }
                    },
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final repo = context.watch<CommunityRepository>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Ride Tribes Community'),
        bottom: TabBar(
          controller: _tabController,
          labelColor: AppTheme.primaryRose,
          indicatorColor: AppTheme.primaryRose,
          tabs: const [
            Tab(text: 'Community Feed'),
            Tab(text: 'Explore Tribes'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabController,
        children: [
          // 1. Feed
          repo.isLoading
              ? const Center(child: CircularProgressIndicator())
              : ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: repo.posts.length,
                  itemBuilder: (ctx, index) {
                    final post = repo.posts[index];
                    return Card(
                      margin: const EdgeInsets.only(bottom: 12),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                CircleAvatar(
                                  radius: 18,
                                  backgroundColor: AppTheme.primaryLight,
                                  child: Text(post.authorName[0], style: const TextStyle(fontWeight: FontWeight.bold, color: AppTheme.primaryDark)),
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(post.authorName, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                                      Text(post.category, style: const TextStyle(fontSize: 11, color: AppTheme.primaryRose, fontWeight: FontWeight.bold)),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 12),
                            Text(post.title, style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
                            const SizedBox(height: 6),
                            Text(post.content, style: const TextStyle(fontSize: 14, height: 1.35)),
                            const Divider(height: 20),
                            Row(
                              children: [
                                InkWell(
                                  onTap: () => repo.toggleLike(post.id),
                                  child: Row(
                                    children: [
                                      Icon(
                                        post.isLiked ? Icons.favorite : Icons.favorite_border,
                                        color: post.isLiked ? AppTheme.primaryRose : Colors.grey,
                                        size: 20,
                                      ),
                                      const SizedBox(width: 4),
                                      Text('${post.likesCount}'),
                                    ],
                                  ),
                                ),
                                const SizedBox(width: 24),
                                InkWell(
                                  onTap: () => _showCommentsModal(context, post),
                                  child: Row(
                                    children: [
                                      const Icon(Icons.chat_bubble_outline, size: 20, color: Colors.grey),
                                      const SizedBox(width: 4),
                                      Text('${post.commentsCount}'),
                                    ],
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),

          // 2. Tribes
          ListView.builder(
            padding: const EdgeInsets.all(16),
            itemCount: repo.tribes.length,
            itemBuilder: (ctx, index) {
              final tribe = repo.tribes[index];
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: ListTile(
                  leading: const CircleAvatar(
                    backgroundColor: AppTheme.primaryLight,
                    child: Icon(Icons.groups, color: AppTheme.primaryDark),
                  ),
                  title: Text(tribe.name, style: const TextStyle(fontWeight: FontWeight.bold)),
                  subtitle: Text('${tribe.description}\n${tribe.membersCount} active women members'),
                  isThreeLine: true,
                  trailing: ElevatedButton(
                    onPressed: () {},
                    child: Text(tribe.isMember ? 'Joined' : 'Join Tribe'),
                  ),
                ),
              );
            },
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: _showCreatePostDialog,
        backgroundColor: AppTheme.primaryRose,
        child: const Icon(Icons.edit, color: Colors.white),
      ),
    );
  }
}
