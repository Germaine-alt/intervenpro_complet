import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/config/api_config.dart';
import '../../../core/network/dio_client.dart';
import '../models/notification_model.dart';

final notificationServiceProvider = Provider<NotificationService>((ref) {
  return NotificationService(dio: ref.watch(dioProvider));
});

class NotificationService {
  final Dio dio;

  NotificationService({required this.dio});

  /// Les 25 plus récentes (l'API trie déjà par date décroissante).
  Future<List<AppNotificationModel>> fetchNotifications() async {
    try {
      final response = await dio.get(ApiConfig.notifications);
      final data = response.data;
      final List<dynamic> rawList;

      if (data is Map<String, dynamic> && data['results'] is List) {
        rawList = data['results'] as List<dynamic>;
      } else if (data is List) {
        rawList = data;
      } else {
        rawList = [];
      }

      return rawList
          .cast<Map<String, dynamic>>()
          .map(AppNotificationModel.fromJson)
          .toList();
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de charger les notifications.';
    }
  }

  /// Nombre réel de notifications non lues côté serveur : {"nombre": n}.
  Future<int> fetchUnreadCount() async {
    try {
      final response = await dio.get(ApiConfig.unreadNotifications);
      final data = response.data;
      return data is Map ? (data['nombre'] as num?)?.toInt() ?? 0 : 0;
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de compter les notifications.';
    }
  }

  /// POST /notifications/{id}/lire/ — lève une erreur si Django refuse.
  Future<void> markAsRead(int id) async {
    try {
      await dio.post(ApiConfig.notificationRead(id));
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de marquer comme lue.';
    }
  }

  /// POST /notifications/tout-lire/
  Future<void> markAllAsRead() async {
    try {
      await dio.post(ApiConfig.readAllNotifications);
    } on DioException catch (e) {
      throw e.error?.toString() ?? 'Impossible de tout marquer comme lu.';
    }
  }
}
