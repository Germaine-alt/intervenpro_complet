import 'client_info_model.dart';

/// Mission vue par le technicien = une `Intervention` Django (InterventionSerializer).
///
/// Champs Django lus : id, numero, service_nom, description_probleme, priorite,
/// statut, date_prevue, depart_le, arrivee_le, debut_le, fin_le, rapport, created_at
/// + infos client/adresse/équipement (voir ClientInfoModel).
class MissionModel {
  final int id;
  final String reference;
  final String title;
  final String description;

  /// Statut utilisé par l'interface : planifiee, en_route, arrive, en_cours, terminee.
  /// Django n'a que : nouvelle, planifiee, en_cours, terminee, validee, annulee.
  /// « en_route » et « arrive » sont déduits de depart_le et arrivee_le.
  final String status;

  /// Statut brut renvoyé par Django.
  final String rawStatus;

  final String priority; // normale | urgente
  final DateTime scheduledDate;
  final String? timeSlot;
  final ClientInfoModel client;

  /// true seulement si le rapport a été SOUMIS (soumis_le renseigné).
  final bool hasReport;

  final DateTime? departedAt;
  final DateTime? arrivedAt;
  final DateTime? startedAt;
  final DateTime? finishedAt;

  const MissionModel({
    required this.id,
    required this.reference,
    required this.title,
    required this.description,
    required this.status,
    this.rawStatus = '',
    required this.priority,
    required this.scheduledDate,
    this.timeSlot,
    required this.client,
    this.hasReport = false,
    this.departedAt,
    this.arrivedAt,
    this.startedAt,
    this.finishedAt,
  });

  bool get isUrgent => priority.toLowerCase().contains('urg');

  bool get isCompleted => status.toLowerCase() == 'terminee';

  bool get isToday {
    final now = DateTime.now();
    return scheduledDate.year == now.year &&
        scheduledDate.month == now.month &&
        scheduledDate.day == now.day;
  }

  String get formattedHour {
    if (timeSlot != null && timeSlot!.isNotEmpty) return timeSlot!;
    final h = scheduledDate.hour.toString().padLeft(2, '0');
    final m = scheduledDate.minute.toString().padLeft(2, '0');
    return '$h:$m';
  }

  /// Convertit le statut Django (+ horodatages) en statut d'interface.
  static String uiStatus(
    String raw, {
    required bool departed,
    required bool arrived,
  }) {
    switch (raw) {
      case 'en_cours':
        return 'en_cours';
      case 'terminee':
      case 'validee':
        return 'terminee';
      case 'annulee':
        return 'annulee';
      default: // nouvelle, planifiee
        if (arrived) return 'arrive';
        if (departed) return 'en_route';
        return 'planifiee';
    }
  }

  static DateTime? _parseDate(dynamic value) {
    if (value == null) return null;
    return DateTime.tryParse(value.toString())?.toLocal();
  }

  static String? _nonEmpty(dynamic value) {
    final s = value?.toString().trim();
    return (s == null || s.isEmpty) ? null : s;
  }

  factory MissionModel.fromJson(Map<String, dynamic> json) {
    final rawStatus = (json['statut'] ?? 'planifiee').toString();
    final departedAt = _parseDate(json['depart_le']);
    final arrivedAt = _parseDate(json['arrivee_le']);
    final rapport = json['rapport'];

    return MissionModel(
      id: (json['id'] as num?)?.toInt() ?? 0,
      reference: _nonEmpty(json['numero']) ?? 'INT-${json['id'] ?? 0}',
      title: _nonEmpty(json['service_nom']) ?? 'Intervention technique',
      description:
          _nonEmpty(json['description_probleme']) ??
          'Aucune description supplémentaire.',
      status: uiStatus(
        rawStatus,
        departed: departedAt != null,
        arrived: arrivedAt != null,
      ),
      rawStatus: rawStatus,
      priority: (json['priorite'] ?? 'normale').toString(),
      scheduledDate:
          _parseDate(json['date_prevue']) ??
          _parseDate(json['created_at']) ??
          DateTime.now(),
      timeSlot: null,
      client: ClientInfoModel.fromJson(json),
      hasReport: rapport is Map && rapport['soumis_le'] != null,
      departedAt: departedAt,
      arrivedAt: arrivedAt,
      startedAt: _parseDate(json['debut_le']),
      finishedAt: _parseDate(json['fin_le']),
    );
  }

  MissionModel copyWith({String? status, bool? hasReport}) {
    return MissionModel(
      id: id,
      reference: reference,
      title: title,
      description: description,
      status: status ?? this.status,
      rawStatus: rawStatus,
      priority: priority,
      scheduledDate: scheduledDate,
      timeSlot: timeSlot,
      client: client,
      hasReport: hasReport ?? this.hasReport,
      departedAt: departedAt,
      arrivedAt: arrivedAt,
      startedAt: startedAt,
      finishedAt: finishedAt,
    );
  }
}
