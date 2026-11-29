import 'package:flutter/material.dart';

import '../../../shared/theme/app_theme.dart';

class StatusStepperBar extends StatelessWidget {
  final String currentStatus;
  final Map<String, String> timestamps;

  const StatusStepperBar({
    super.key,
    required this.currentStatus,
    this.timestamps = const {},
  });

  static const List<Map<String, String>> steps = [
    {'key': 'planifiee', 'label': 'Planifiée'},
    {'key': 'en_route', 'label': 'Je pars'},
    {'key': 'arrive', 'label': 'Je suis arrivé'},
    {'key': 'en_cours', 'label': 'Intervention en cours'},
    {'key': 'terminee', 'label': 'Terminée'},
  ];

  static int stepIndexFromStatus(String status) {
    switch (status.toLowerCase()) {
      case 'en_route':
      case 'en route':
        return 1;
      case 'arrive':
      case 'arrivé':
        return 2;
      case 'en_cours':
      case 'en cours':
        return 3;
      case 'terminee':
      case 'terminée':
        return 4;
      case 'planifiee':
      case 'planifiée':
      default:
        return 0;
    }
  }

  @override
  Widget build(BuildContext context) {
    final activeIndex = stepIndexFromStatus(currentStatus);

    return Column(
      children: List.generate(steps.length, (index) {
        final step = steps[index];
        final key = step['key']!;
        final label = step['label']!;
        final isCompleted = index < activeIndex;
        final isCurrent = index == activeIndex;
        final isFuture = index > activeIndex;
        final isLast = index == steps.length - 1;
        final timeText = timestamps[key];

        return IntrinsicHeight(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Colonne cercle numéroté / coché + ligne verticale
              Column(
                children: [
                  Container(
                    width: 30,
                    height: 30,
                    decoration: BoxDecoration(
                      color: isFuture
                          ? AppColors.cardWhite
                          : AppColors.primaryBlue,
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: isFuture
                            ? AppColors.borderLight
                            : AppColors.primaryBlue,
                        width: 1.8,
                      ),
                    ),
                    alignment: Alignment.center,
                    child: isCompleted
                        ? const Icon(
                            Icons.check_rounded,
                            size: 16,
                            color: Colors.white,
                          )
                        : Text(
                            '${index + 1}',
                            style: TextStyle(
                              fontSize: 13,
                              fontWeight: FontWeight.w700,
                              color: isCurrent
                                  ? Colors.white
                                  : AppColors.textMuted,
                            ),
                          ),
                  ),
                  if (!isLast)
                    Expanded(
                      child: Container(
                        width: 2,
                        margin: const EdgeInsets.symmetric(vertical: 4),
                        color: index < activeIndex
                            ? AppColors.primaryBlue
                            : AppColors.borderLight,
                      ),
                    ),
                ],
              ),
              const SizedBox(width: 14),

              // Titre de l'étape + "Étape actuelle" + Heure à droite
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.only(top: 4, bottom: 26),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              label,
                              style: TextStyle(
                                fontSize: 15,
                                fontWeight: isFuture
                                    ? FontWeight.w500
                                    : FontWeight.w700,
                                color: isFuture
                                    ? AppColors.textSecondary
                                    : AppColors.textPrimary,
                              ),
                            ),
                            if (isCurrent) ...[
                              const SizedBox(height: 4),
                              const Text(
                                'Étape actuelle',
                                style: TextStyle(
                                  fontSize: 12,
                                  fontWeight: FontWeight.w600,
                                  color: AppColors.primaryBlue,
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                      if (timeText != null && timeText.isNotEmpty)
                        Text(
                          timeText,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w500,
                            color: AppColors.textMuted,
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        );
      }),
    );
  }
}
