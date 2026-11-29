import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/notification_model.dart';
import '../services/notification_service.dart';

class NotificationsState {
  final List<AppNotificationModel> items;
  final bool isLoading;

  const NotificationsState({this.items = const [], this.isLoading = false});

  List<AppNotificationModel> get todayItems =>
      items.where((n) => n.isToday).toList();

  List<AppNotificationModel> get earlierItems =>
      items.where((n) => !n.isToday).toList();

  int get unreadCount => items.where((n) => !n.isRead).length;

  NotificationsState copyWith({
    List<AppNotificationModel>? items,
    bool? isLoading,
  }) {
    return NotificationsState(
      items: items ?? this.items,
      isLoading: isLoading ?? this.isLoading,
    );
  }
}

class NotificationsNotifier extends Notifier<NotificationsState> {
  @override
  NotificationsState build() {
    Future.microtask(loadNotifications);
    return const NotificationsState(isLoading: true);
  }

  Future<void> loadNotifications() async {
    state = state.copyWith(isLoading: true);
    try {
      final list = await ref
          .read(notificationServiceProvider)
          .fetchNotifications();
      state = state.copyWith(items: list, isLoading: false);
    } catch (_) {
      state = state.copyWith(isLoading: false);
    }
  }

  /// Mise à jour immédiate de l'écran, puis confirmation par Django.
  /// Si Django refuse, on recharge la vérité du serveur : l'écran ne reste
  /// plus « lu » alors que le serveur dit « non lu ».
  Future<void> markOneRead(int id) async {
    state = state.copyWith(
      items: state.items
          .map((n) => n.id == id ? n.copyWith(isRead: true) : n)
          .toList(),
    );
    try {
      await ref.read(notificationServiceProvider).markAsRead(id);
    } catch (_) {
      await loadNotifications();
    }
  }

  Future<void> markAllRead() async {
    state = state.copyWith(
      items: state.items.map((n) => n.copyWith(isRead: true)).toList(),
    );
    try {
      await ref.read(notificationServiceProvider).markAllAsRead();
    } catch (_) {
      await loadNotifications();
    }
  }
}

final notificationsProvider =
    NotifierProvider<NotificationsNotifier, NotificationsState>(
      NotificationsNotifier.new,
    );
