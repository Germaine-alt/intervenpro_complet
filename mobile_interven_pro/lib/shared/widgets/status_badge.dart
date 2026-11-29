import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

enum MissionBadgeType { urgent, enRoute, planifiee, enCours, terminee }

class StatusBadge extends StatelessWidget {
  final MissionBadgeType type;

  const StatusBadge({super.key, required this.type});

  factory StatusBadge.fromString(String status, {bool isUrgent = false}) {
    if (isUrgent || status.toUpperCase() == 'URGENT') {
      return const StatusBadge(type: MissionBadgeType.urgent);
    }
    switch (status.toLowerCase()) {
      case 'en_route':
      case 'en route':
        return const StatusBadge(type: MissionBadgeType.enRoute);
      case 'en_cours':
      case 'en cours':
        return const StatusBadge(type: MissionBadgeType.enCours);
      case 'terminee':
      case 'terminée':
        return const StatusBadge(type: MissionBadgeType.terminee);
      case 'planifiee':
      case 'planifiée':
      default:
        return const StatusBadge(type: MissionBadgeType.planifiee);
    }
  }

  @override
  Widget build(BuildContext context) {
    final String label;
    final Color textColor;
    final Color bgColor;

    switch (type) {
      case MissionBadgeType.urgent:
        label = 'URGENT';
        textColor = AppColors.urgentRed;
        bgColor = AppColors.urgentBg;
        break;
      case MissionBadgeType.enRoute:
        label = 'EN ROUTE';
        textColor = AppColors.primaryBlue;
        bgColor = AppColors.lightBlueBg;
        break;
      case MissionBadgeType.enCours:
        label = 'EN COURS';
        textColor = AppColors.primaryBlue;
        bgColor = AppColors.lightBlueBg;
        break;
      case MissionBadgeType.terminee:
        label = 'TERMINÉE';
        textColor = AppColors.successGreen;
        bgColor = AppColors.successBg;
        break;
      case MissionBadgeType.planifiee:
        label = 'PLANIFIÉE';
        textColor = AppColors.warningOrange;
        bgColor = AppColors.warningBg;
        break;
    }

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: textColor,
          fontSize: 11,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.4,
        ),
      ),
    );
  }
}
