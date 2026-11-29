import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/mission_model.dart';
import '../services/mission_service.dart';

class MissionsState {
  final List<MissionModel> missions;
  final bool isLoading;
  final String? error;

  const MissionsState({
    this.missions = const [],
    this.isLoading = false,
    this.error,
  });

  List<MissionModel> get todayMissions =>
      missions.where((m) => m.isToday && !m.isCompleted).toList();

  List<MissionModel> get upcomingMissions =>
      missions.where((m) => !m.isToday && !m.isCompleted).toList();

  List<MissionModel> get completedMissions =>
      missions.where((m) => m.isCompleted).toList();

  int get todayCompletedCount =>
      missions.where((m) => m.isToday && m.isCompleted).length;

  int get todayTotalCount => missions.where((m) => m.isToday).length;

  MissionModel? get nextPriorityMission {
    final active = todayMissions;
    if (active.isEmpty) {
      return upcomingMissions.isNotEmpty ? upcomingMissions.first : null;
    }
    final urgent = active.where((m) => m.isUrgent).toList();
    return urgent.isNotEmpty ? urgent.first : active.first;
  }

  MissionsState copyWith({
    List<MissionModel>? missions,
    bool? isLoading,
    String? error,
  }) {
    return MissionsState(
      missions: missions ?? this.missions,
      isLoading: isLoading ?? this.isLoading,
      error: error,
    );
  }
}

class MissionsNotifier extends Notifier<MissionsState> {
  /// Message de la dernière action refusée (à afficher dans un SnackBar).
  String? lastActionError;

  @override
  MissionsState build() {
    Future.microtask(loadMissions);
    return const MissionsState(isLoading: true);
  }

  Future<void> loadMissions() async {
    state = state.copyWith(isLoading: true, error: null);
    try {
      final list = await ref.read(missionServiceProvider).fetchMissions();
      state = state.copyWith(missions: list, isLoading: false);
    } catch (e) {
      state = state.copyWith(isLoading: false, error: e.toString());
    }
  }

  /// Rafraîchissement discret (après un push, au retour au premier plan) :
  /// pas d'écran de chargement, pas d'erreur affichée.
  Future<void> refreshChanges() async {
    try {
      final list = await ref
          .read(missionServiceProvider)
          .fetchMissionsModifiees();
      state = state.copyWith(missions: list, error: null);
    } catch (_) {}
  }

  void _replace(MissionModel updated) {
    state = state.copyWith(
      missions: state.missions
          .map((m) => m.id == updated.id ? updated : m)
          .toList(),
    );
  }

  /// Envoie l'étape à Django et remplace la mission par la réponse du serveur.
  /// Retourne false (sans toucher à l'écran) si Django refuse ou est injoignable :
  /// l'interface ne doit plus avancer quand le serveur n'a rien enregistré.
  Future<bool> changeStatus(int missionId, String newStatus) async {
    lastActionError = null;
    try {
      final updated = await ref
          .read(missionServiceProvider)
          .updateStatus(missionId, newStatus);
      _replace(updated);
      return true;
    } catch (e) {
      lastActionError = e.toString();
      return false;
    }
  }

  /// À utiliser UNIQUEMENT quand le rapport a été mis en file d'attente
  /// hors ligne : la mission s'affiche terminée en attendant la synchronisation.
  void markCompletedLocally(int missionId) {
    state = state.copyWith(
      missions: state.missions
          .map((m) => m.id == missionId ? m.copyWith(status: 'terminee') : m)
          .toList(),
    );
  }
}

final missionsProvider = NotifierProvider<MissionsNotifier, MissionsState>(
  MissionsNotifier.new,
);
