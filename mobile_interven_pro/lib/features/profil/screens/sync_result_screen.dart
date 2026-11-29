import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../shared/theme/app_theme.dart';

class SyncResultScreen extends StatelessWidget {
  /// Références des rapports réellement envoyés (vide si rien n'est parti).
  final List<String> syncedReferences;

  /// Nombre de rapports qui n'ont pas pu partir et restent sur le téléphone.
  final int failedCount;

  /// Au moins un rapport envoyé contenait des photos.
  final bool hadPhotos;

  const SyncResultScreen({
    super.key,
    required this.syncedReferences,
    required this.failedCount,
    this.hadPhotos = false,
  });

  @override
  Widget build(BuildContext context) {
    final hourStr = DateFormat('HH:mm').format(DateTime.now());
    final synced = syncedReferences.length;

    // 4 cas : tout envoyé / envoi partiel / échec total / rien à envoyer.
    final bool isFailure = synced == 0 && failedCount > 0;
    final bool isPartial = synced > 0 && failedCount > 0;
    final bool isEmpty = synced == 0 && failedCount == 0;

    final Color accent = isFailure
        ? AppColors.urgentRed
        : (isPartial ? AppColors.warningOrange : AppColors.successGreen);
    final Color accentBg = isFailure
        ? AppColors.urgentBg
        : (isPartial ? AppColors.warningBg : AppColors.successBg);
    final IconData heroIcon = isFailure
        ? Icons.sync_problem_rounded
        : Icons.sync_rounded;

    final String eyebrow = isFailure
        ? 'ÉCHEC DE LA SYNCHRONISATION'
        : (isPartial
              ? 'SYNCHRONISATION PARTIELLE'
              : (isEmpty ? 'À JOUR' : 'CONNEXION RÉTABLIE'));
    final String title = isFailure
        ? 'Aucun rapport envoyé'
        : (isPartial
              ? '$synced envoyé${synced > 1 ? 's' : ''}, $failedCount en attente'
              : (isEmpty ? 'Rien à synchroniser' : 'Données synchronisées'));
    final String message = isFailure
        ? 'Vos rapports restent enregistrés sur le téléphone. Un nouvel essai aura lieu au retour du réseau.'
        : (isPartial
              ? 'Les rapports restants seront renvoyés au prochain essai.'
              : (isEmpty
                    ? 'Aucun rapport n\'est en attente d\'envoi.'
                    : 'Vos rapports en attente ont bien été transmis.'));

    // Au plus 3 lignes détaillées, le reste est résumé.
    final shown = syncedReferences.take(3).toList();
    final extra = synced - shown.length;

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Synchronisation'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            const Spacer(flex: 1),

            // Carré vert clair avec icône synchro (Maquette)
            Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(
                color: accentBg,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Icon(heroIcon, size: 34, color: accent),
            ),
            const SizedBox(height: 18),

            Text(
              eyebrow,
              style: TextStyle(
                color: accent,
                fontSize: 11,
                fontWeight: FontWeight.w800,
                letterSpacing: 1.2,
              ),
            ),
            const SizedBox(height: 6),

            Text(
              title,
              textAlign: TextAlign.center,
              style: const TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 6),

            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(
                fontSize: 13,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(height: 28),

            // Carte des rapports réellement envoyés (jamais en cas d'échec)
            if (synced > 0)
              Container(
                decoration: BoxDecoration(
                  color: AppColors.cardWhite,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: AppColors.borderLight, width: 0.9),
                ),
                child: Column(
                  children: [
                    for (var i = 0; i < shown.length; i++) ...[
                      if (i > 0)
                        const Divider(color: AppColors.borderLight, height: 1),
                      _SyncSuccessRow(
                        title: 'Rapport ${shown[i].toUpperCase()}',
                        subtitle: 'Envoyé à $hourStr',
                      ),
                    ],
                    if (extra > 0) ...[
                      const Divider(color: AppColors.borderLight, height: 1),
                      _SyncSuccessRow(
                        title: '+ $extra autre${extra > 1 ? 's' : ''} rapport${extra > 1 ? 's' : ''}',
                        subtitle: 'Envoyés à $hourStr',
                      ),
                    ],
                    if (hadPhotos) ...[
                      const Divider(color: AppColors.borderLight, height: 1),
                      _SyncSuccessRow(
                        title: 'Photos compressées',
                        subtitle: 'Envoyées à $hourStr',
                      ),
                    ],
                  ],
                ),
              ),

            const Spacer(flex: 2),
          ],
        ),
      ),
      bottomNavigationBar: Container(
        color: AppColors.cardWhite,
        padding: EdgeInsets.fromLTRB(
          20,
          12,
          20,
          MediaQuery.of(context).padding.bottom + 12,
        ),
        child: ElevatedButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Continuer'),
        ),
      ),
    );
  }
}

class _SyncSuccessRow extends StatelessWidget {
  final String title;
  final String subtitle;

  const _SyncSuccessRow({required this.title, required this.subtitle});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(
              color: AppColors.successBg,
              borderRadius: BorderRadius.circular(10),
            ),
            child: const Icon(
              Icons.check_rounded,
              size: 18,
              color: AppColors.successGreen,
            ),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: const TextStyle(
                    fontSize: 14,
                    fontWeight: FontWeight.w800,
                    color: AppColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  subtitle,
                  style: const TextStyle(
                    fontSize: 12,
                    color: AppColors.textMuted,
                  ),
                ),
              ],
            ),
          ),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            decoration: BoxDecoration(
              color: AppColors.successBg,
              borderRadius: BorderRadius.circular(8),
            ),
            child: const Text(
              'RÉUSSI',
              style: TextStyle(
                color: AppColors.successGreen,
                fontSize: 11,
                fontWeight: FontWeight.w800,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
