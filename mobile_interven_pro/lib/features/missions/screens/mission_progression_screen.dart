import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../rapport/screens/rapport_form_screen.dart';
import '../../../shared/theme/app_theme.dart';
import '../models/mission_model.dart';
import '../providers/mission_provider.dart';
import '../widgets/status_stepper_bar.dart';
import 'arrival_confirmation_screen.dart';

class MissionProgressionScreen extends ConsumerStatefulWidget {
  final int missionId;

  const MissionProgressionScreen({super.key, required this.missionId});

  @override
  ConsumerState<MissionProgressionScreen> createState() =>
      _MissionProgressionScreenState();
}

class _MissionProgressionScreenState
    extends ConsumerState<MissionProgressionScreen> {
  bool _isUpdating = false;
  late Map<String, String> _stepTimestamps;

  @override
  void initState() {
    super.initState();
    final missions = ref.read(missionsProvider).missions;
    final mission = missions.firstWhere(
      (m) => m.id == widget.missionId,
      orElse: () => missions.first,
    );
    _stepTimestamps = {'planifiee': mission.formattedHour};
  }

  String _nextStatus(String current) {
    switch (current.toLowerCase()) {
      case 'planifiee':
      case 'planifiée':
        return 'en_route';
      case 'en_route':
      case 'en route':
        return 'arrive';
      case 'arrive':
      case 'arrivé':
        return 'en_cours';
      default:
        return 'terminee';
    }
  }

  String _nextButtonLabel(String current) {
    switch (current.toLowerCase()) {
      case 'planifiee':
      case 'planifiée':
        return 'Je pars';
      case 'en_route':
      case 'en route':
        return 'Je suis arrivé';
      case 'arrive':
      case 'arrivé':
        return 'Commencer';
      case 'en_cours':
      case 'en cours':
        return 'Rédiger le rapport';
      default:
        return 'Intervention terminée';
    }
  }

  IconData _nextButtonIcon(String current) {
    switch (current.toLowerCase()) {
      case 'planifiee':
      case 'planifiée':
        return Icons.near_me_outlined;
      case 'en_route':
      case 'en route':
        return Icons.map_outlined;
      case 'arrive':
      case 'arrivé':
        return Icons.play_arrow_outlined;
      case 'en_cours':
      case 'en cours':
        return Icons.description_outlined;
      default:
        return Icons.check_circle_outline;
    }
  }

  Future<void> _handleAction(MissionModel mission) async {
    final current = mission.status.toLowerCase();

    // Étape 4 -> Ouverture du formulaire de rapport
    if (current == 'en_cours' || current == 'en cours') {
      Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => RapportFormScreen(
            missionId: mission.id,
            missionReference: mission.reference,
          ),
        ),
      );
      return;
    }

    // Étape 2 ("Je suis arrivé") -> Ouvre l'écran de confirmation d'arrivée (Maquette 3)
    String confirmedTime = DateFormat('HH:mm').format(DateTime.now());
    if (current == 'en_route' || current == 'en route') {
      final result = await Navigator.of(context).push<String>(
        MaterialPageRoute(
          builder: (_) => ArrivalConfirmationScreen(mission: mission),
        ),
      );
      if (result == null) return; // L'utilisateur a appuyé sur retour
      confirmedTime = result;
    }

    setState(() => _isUpdating = true);
    final next = _nextStatus(mission.status);
    final ok = await ref
        .read(missionsProvider.notifier)
        .changeStatus(widget.missionId, next);

    if (!mounted) return;
    if (!ok) {
      setState(() => _isUpdating = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            ref.read(missionsProvider.notifier).lastActionError ??
                'Action impossible.',
          ),
          backgroundColor: AppColors.urgentRed,
        ),
      );
      return;
    }
    setState(() {
      _stepTimestamps[next] = confirmedTime;
      _isUpdating = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final missions = ref.watch(missionsProvider).missions;
    final mission = missions.firstWhere(
      (m) => m.id == widget.missionId,
      orElse: () => missions.first,
    );

    final stepIndex = StatusStepperBar.stepIndexFromStatus(mission.status);

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Progression'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Carte supérieure bleu nuit dégradé (Maquette)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [Color(0xFF0A2240), Color(0xFF143D73)],
                ),
                borderRadius: BorderRadius.circular(18),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    mission.reference.toUpperCase(),
                    style: const TextStyle(
                      color: Color(0xFF93C5FD),
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.8,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    mission.client.name,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 20,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    mission.title,
                    style: const TextStyle(color: Colors.white70, fontSize: 13),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),

            // Carte Suivi de la mission + pilule "1/5 étapes"
            Container(
              padding: const EdgeInsets.all(20),
              decoration: BoxDecoration(
                color: AppColors.cardWhite,
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: AppColors.borderLight, width: 0.9),
              ),
              child: Column(
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text(
                        'Suivi de la mission',
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 5,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.lightBlueBg,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: Text(
                          '${stepIndex + 1}/5 étapes',
                          style: const TextStyle(
                            color: AppColors.primaryBlue,
                            fontWeight: FontWeight.w700,
                            fontSize: 12,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 22),
                  StatusStepperBar(
                    currentStatus: mission.status,
                    timestamps: _stepTimestamps,
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),

            // Encadré d'information en bas (Maquette)
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppColors.lightBlueBg.withValues(alpha: 0.65),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: AppColors.primaryBlue.withValues(alpha: 0.15),
                ),
              ),
              child: const Row(
                children: [
                  Icon(
                    Icons.info_outline_rounded,
                    size: 18,
                    color: AppColors.primaryBlue,
                  ),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'Les heures sont enregistrées automatiquement à chaque confirmation.',
                      style: TextStyle(
                        fontSize: 12,
                        height: 1.4,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: mission.isCompleted
          ? null
          : Container(
              color: AppColors.cardWhite,
              padding: EdgeInsets.fromLTRB(
                20,
                12,
                20,
                MediaQuery.of(context).padding.bottom + 12,
              ),
              child: ElevatedButton.icon(
                onPressed: _isUpdating ? null : () => _handleAction(mission),
                icon: _isUpdating
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.5,
                          color: Colors.white,
                        ),
                      )
                    : Icon(_nextButtonIcon(mission.status), size: 20),
                label: Text(_nextButtonLabel(mission.status)),
              ),
            ),
    );
  }
}
