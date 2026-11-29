/// Notification d'après NotificationSerializer :
/// {id, titre, message, type_objet, objet_id, lue, created_at}
/// Pour un technicien : « Nouvelle mission » avec type_objet = 'intervention'
/// et objet_id = id de l'intervention.
class AppNotificationModel {
  final int id;
  final String type; // type_objet Django : 'intervention', 'facture'…
  final String title;
  final String message;
  final DateTime createdAt;
  final bool isRead;
  final int? interventionId;

  const AppNotificationModel({
    required this.id,
    required this.type,
    required this.title,
    required this.message,
    required this.createdAt,
    this.isRead = false,
    this.interventionId,
  });

  bool get isToday {
    final now = DateTime.now();
    return createdAt.year == now.year &&
        createdAt.month == now.month &&
        createdAt.day == now.day;
  }

  bool get isYesterday {
    final y = DateTime.now().subtract(const Duration(days: 1));
    return createdAt.year == y.year &&
        createdAt.month == y.month &&
        createdAt.day == y.day;
  }

  String get relativeTimeLabel {
    final diff = DateTime.now().difference(createdAt);
    final hm =
        '${createdAt.hour.toString().padLeft(2, '0')}:${createdAt.minute.toString().padLeft(2, '0')}';

    if (isToday) {
      if (diff.inMinutes < 1) return "À l'instant";
      if (diff.inMinutes < 60) return 'Il y a ${diff.inMinutes} min';
      return 'Il y a ${diff.inHours} h';
    }
    if (isYesterday) return 'Hier, $hm';

    final d = createdAt.day.toString().padLeft(2, '0');
    final m = createdAt.month.toString().padLeft(2, '0');
    return '$d/$m, $hm';
  }

  factory AppNotificationModel.fromJson(Map<String, dynamic> json) {
    final typeObjet = (json['type_objet'] ?? '').toString();
    final objetId = json['objet_id'];

    return AppNotificationModel(
      id: (json['id'] as num?)?.toInt() ?? 0,
      type: typeObjet,
      title: (json['titre'] ?? 'Notification').toString(),
      message: (json['message'] ?? '').toString(),
      // Django envoie de l'UTC : on convertit en heure locale du téléphone.
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString())?.toLocal() ??
          DateTime.now(),
      isRead: json['lue'] == true,
      interventionId: typeObjet == 'intervention' && objetId is num
          ? objetId.toInt()
          : null,
    );
  }

  AppNotificationModel copyWith({bool? isRead}) {
    return AppNotificationModel(
      id: id,
      type: type,
      title: title,
      message: message,
      createdAt: createdAt,
      isRead: isRead ?? this.isRead,
      interventionId: interventionId,
    );
  }
}
