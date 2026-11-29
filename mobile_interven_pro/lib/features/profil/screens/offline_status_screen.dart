import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/sync/sync_manager.dart';
import '../../../shared/theme/app_theme.dart';
import 'sync_result_screen.dart';

class OfflineStatusScreen extends ConsumerStatefulWidget {
  const OfflineStatusScreen({super.key});

  @override
  ConsumerState<OfflineStatusScreen> createState() =>
      _OfflineStatusScreenState();
}

class _OfflineStatusScreenState extends ConsumerState<OfflineStatusScreen> {
  bool _isSyncing = false;

  Future<void> _triggerSync() async {
    setState(() => _isSyncing = true);
    final cache = ref.read(localCacheProvider);

    // Ce qui était en attente AVANT l'essai (brouillons exclus par le cache).
    final before = cache.getAllPendingRapports();
    await ref.read(syncManagerProvider).syncPendingRapports();
    // Ce qui reste APRÈS : tout job encore présent n'a PAS été envoyé.
    final stillPendingIds = cache
        .getAllPendingRapports()
        .map((e) => e['mission_id'])
        .toSet();

    if (!mounted) return;
    setState(() => _isSyncing = false);

    final synced = before
        .where((e) => !stillPendingIds.contains(e['mission_id']))
        .toList();

    String refOf(Map<String, dynamic> job) =>
        (job['mission_reference'] ?? 'Mission #${job['mission_id']}')
            .toString();

    Navigator.of(context).pushReplacement(
      MaterialPageRoute(
        builder: (_) => SyncResultScreen(
          syncedReferences: synced.map(refOf).toList(),
          failedCount: before.length - synced.length,
          hadPhotos: synced.any(
            (e) => (e['photos'] is List) && (e['photos'] as List).isNotEmpty,
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final pendingCount = ref.watch(localCacheProvider).pendingCount;

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Mode hors connexion'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            const SizedBox(height: 12),

            // Carré pêche avec icône Wi-Fi barré (Maquette)
            Container(
              width: 72,
              height: 72,
              decoration: BoxDecoration(
                color: AppColors.warningBg,
                borderRadius: BorderRadius.circular(20),
              ),
              child: const Icon(
                Icons.wifi_off_rounded,
                size: 32,
                color: AppColors.warningOrange,
              ),
            ),
            const SizedBox(height: 14),

            // Pilule "Mode hors connexion"
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
              decoration: BoxDecoration(
                color: AppColors.warningBg,
                borderRadius: BorderRadius.circular(20),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(
                    Icons.wifi_off_rounded,
                    size: 14,
                    color: AppColors.warningOrange,
                  ),
                  SizedBox(width: 6),
                  Text(
                    'Mode hors connexion',
                    style: TextStyle(
                      color: AppColors.warningOrange,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),

            const Text(
              'Vous êtes hors ligne',
              style: TextStyle(
                fontSize: 22,
                fontWeight: FontWeight.w800,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 8),

            const Text(
              'Les missions déjà chargées restent accessibles. Vous pouvez aussi rédiger vos rapports.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 13,
                height: 1.45,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(height: 24),

            // Carte blanche Rapport en attente d'envoi
            Container(
              padding: const EdgeInsets.all(16),
              decoration: BoxDecoration(
                color: AppColors.cardWhite,
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: AppColors.borderLight, width: 0.9),
              ),
              child: Column(
                children: [
                  Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: AppColors.warningBg,
                          borderRadius: BorderRadius.circular(11),
                        ),
                        alignment: Alignment.center,
                        child: Text(
                          '$pendingCount',
                          style: const TextStyle(
                            color: AppColors.warningOrange,
                            fontWeight: FontWeight.w800,
                            fontSize: 16,
                          ),
                        ),
                      ),
                      const SizedBox(width: 14),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              "Rapport en attente d'envoi",
                              style: TextStyle(
                                fontSize: 15,
                                fontWeight: FontWeight.w800,
                                color: AppColors.textPrimary,
                              ),
                            ),
                            SizedBox(height: 2),
                            Text(
                              'Il sera envoyé au retour du réseau.',
                              style: TextStyle(
                                fontSize: 12,
                                color: AppColors.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  const Divider(color: AppColors.borderLight, height: 1),
                  const SizedBox(height: 12),
                  InkWell(
                    onTap: () => Navigator.of(context).pop(),
                    child: const Row(
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Text(
                          'Continuer le rapport',
                          style: TextStyle(
                            color: AppColors.primaryBlue,
                            fontWeight: FontWeight.w700,
                            fontSize: 14,
                          ),
                        ),
                        Icon(
                          Icons.chevron_right_rounded,
                          color: AppColors.primaryBlue,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),

            // Section "Disponible hors connexion"
            const Align(
              alignment: Alignment.centerLeft,
              child: Text(
                'Disponible hors connexion',
                style: TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
            const SizedBox(height: 12),
            const _CapabilityRow(
              icon: Icons.check_rounded,
              iconColor: AppColors.successGreen,
              text: 'Consulter les missions chargées',
              isAvailable: true,
            ),
            const SizedBox(height: 10),
            const _CapabilityRow(
              icon: Icons.check_rounded,
              iconColor: AppColors.successGreen,
              text: 'Rédiger et enregistrer un rapport',
              isAvailable: true,
            ),
            const SizedBox(height: 10),
            const _CapabilityRow(
              icon: Icons.wifi_off_rounded,
              iconColor: AppColors.textMuted,
              text: 'Appels et cartes nécessitent Internet',
              isAvailable: false,
            ),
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
        child: ElevatedButton.icon(
          onPressed: _isSyncing ? null : _triggerSync,
          icon: _isSyncing
              ? const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    color: Colors.white,
                  ),
                )
              : const Icon(Icons.sync_rounded, size: 20),
          label: const Text('Simuler le retour du réseau'),
        ),
      ),
    );
  }
}

class _CapabilityRow extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final String text;
  final bool isAvailable;
  const _CapabilityRow({
    required this.icon,
    required this.iconColor,
    required this.text,
    required this.isAvailable,
  });
  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Icon(icon, size: 17, color: iconColor),
        const SizedBox(width: 10),
        Text(
          text,
          style: TextStyle(
            fontSize: 13,
            color: isAvailable ? AppColors.textSecondary : AppColors.textMuted,
          ),
        ),
      ],
    );
  }
}
