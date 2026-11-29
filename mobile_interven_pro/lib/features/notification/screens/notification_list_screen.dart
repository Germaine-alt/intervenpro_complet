import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../missions/screens/mission_detail_screen.dart';
import '../models/notification_model.dart';
import '../providers/notification_provider.dart';

class NotificationListScreen extends ConsumerWidget {
  const NotificationListScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(notificationsProvider);

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        title: const Text('Notifications'),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: Center(
              child: InkWell(
                onTap: state.unreadCount > 0
                    ? () =>
                          ref.read(notificationsProvider.notifier).markAllRead()
                    : null,
                borderRadius: BorderRadius.circular(8),
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 10,
                    vertical: 5,
                  ),
                  decoration: BoxDecoration(
                    color: AppColors.lightBlueBg.withValues(alpha: 0.6),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(
                      color: AppColors.primaryBlue.withValues(alpha: 0.4),
                      width: 1,
                    ),
                  ),
                  child: const Text(
                    'Tout lire',
                    style: TextStyle(
                      color: AppColors.primaryBlue,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
      body: state.isLoading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: () =>
                  ref.read(notificationsProvider.notifier).loadNotifications(),
              child: state.items.isEmpty
                  ? ListView(
                      children: const [
                        SizedBox(height: 140),
                        Icon(
                          Icons.notifications_none_rounded,
                          size: 52,
                          color: AppColors.textMuted,
                        ),
                        SizedBox(height: 12),
                        Center(
                          child: Text(
                            'Aucune notification pour le moment',
                            style: TextStyle(
                              color: AppColors.textSecondary,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    )
                  : ListView(
                      padding: const EdgeInsets.fromLTRB(20, 20, 20, 28),
                      children: [
                        if (state.todayItems.isNotEmpty) ...[
                          const Text(
                            "AUJOURD'HUI",
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              color: AppColors.textMuted,
                              letterSpacing: 0.8,
                            ),
                          ),
                          const SizedBox(height: 10),
                          _NotificationGroupCard(items: state.todayItems),
                          const SizedBox(height: 24),
                        ],
                        if (state.earlierItems.isNotEmpty) ...[
                          const Text(
                            'HIER',
                            style: TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              color: AppColors.textMuted,
                              letterSpacing: 0.8,
                            ),
                          ),
                          const SizedBox(height: 10),
                          _NotificationGroupCard(items: state.earlierItems),
                        ],
                      ],
                    ),
            ),
    );
  }
}

class _NotificationGroupCard extends ConsumerWidget {
  final List<AppNotificationModel> items;

  const _NotificationGroupCard({required this.items});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: AppColors.cardWhite,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.borderLight, width: 0.9),
      ),
      child: Column(
        children: List.generate(items.length, (index) {
          final item = items[index];
          final isLast = index == items.length - 1;
          final visual = _getNotificationVisual(item.type, item.title);

          return Column(
            children: [
              InkWell(
                onTap: () {
                  ref.read(notificationsProvider.notifier).markOneRead(item.id);
                  if (item.interventionId != null) {
                    Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) => MissionDetailScreen(
                          missionId: item.interventionId!,
                        ),
                      ),
                    );
                  }
                },
                child: Container(
                  padding: const EdgeInsets.all(16),
                  color: item.isRead
                      ? AppColors.cardWhite
                      : AppColors.lightBlueBg.withValues(alpha: 0.35),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Icône dans carré arrondi coloré
                      Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          color: visual.bgColor,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Icon(
                          visual.icon,
                          size: 20,
                          color: visual.iconColor,
                        ),
                      ),
                      const SizedBox(width: 14),

                      // Titre + message + horodatage
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    item.title,
                                    style: const TextStyle(
                                      fontSize: 15,
                                      fontWeight: FontWeight.w800,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                ),
                                if (!item.isRead)
                                  Container(
                                    width: 8,
                                    height: 8,
                                    margin: const EdgeInsets.only(left: 8),
                                    decoration: const BoxDecoration(
                                      color: AppColors.primaryBlue,
                                      shape: BoxShape.circle,
                                    ),
                                  ),
                              ],
                            ),
                            const SizedBox(height: 4),
                            Text(
                              item.message,
                              style: const TextStyle(
                                fontSize: 13,
                                height: 1.35,
                                color: AppColors.textSecondary,
                              ),
                            ),
                            const SizedBox(height: 8),
                            Text(
                              item.relativeTimeLabel,
                              style: const TextStyle(
                                fontSize: 11,
                                color: AppColors.textMuted,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              if (!isLast)
                const Divider(color: AppColors.borderLight, height: 1),
            ],
          );
        }),
      ),
    );
  }

  _NotifVisual _getNotificationVisual(String type, String title) {
    final t = '${type.toLowerCase()} ${title.toLowerCase()}';
    if (t.contains('planning') || t.contains('modifi')) {
      return const _NotifVisual(
        icon: Icons.calendar_today_outlined,
        iconColor: AppColors.warningOrange,
        bgColor: AppColors.warningBg,
      );
    }
    if (t.contains('rappel')) {
      return const _NotifVisual(
        icon: Icons.access_time_rounded,
        iconColor: Color(0xFF7C3AED),
        bgColor: Color(0xFFEDE9FE),
      );
    }
    if (t.contains('sync') || t.contains('rapport')) {
      return const _NotifVisual(
        icon: Icons.sync_rounded,
        iconColor: AppColors.successGreen,
        bgColor: AppColors.successBg,
      );
    }
    return const _NotifVisual(
      icon: Icons.work_outline_rounded,
      iconColor: AppColors.primaryBlue,
      bgColor: AppColors.lightBlueBg,
    );
  }
}

class _NotifVisual {
  final IconData icon;
  final Color iconColor;
  final Color bgColor;
  const _NotifVisual({
    required this.icon,
    required this.iconColor,
    required this.bgColor,
  });
}
