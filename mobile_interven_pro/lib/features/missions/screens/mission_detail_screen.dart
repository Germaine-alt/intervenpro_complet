import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../../core/utils/external_launcher.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/status_badge.dart';
import '../providers/mission_provider.dart';
import 'mission_progression_screen.dart';

class MissionDetailScreen extends ConsumerWidget {
  final int missionId;

  const MissionDetailScreen({super.key, required this.missionId});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final missions = ref.watch(missionsProvider).missions;
    final mission = missions.firstWhere(
      (m) => m.id == missionId,
      orElse: () => missions.first,
    );

    final rawDate = DateFormat(
      'EEEE d MMMM',
      'fr_FR',
    ).format(mission.scheduledDate);
    final dateFormatted = rawDate[0].toUpperCase() + rawDate.substring(1);

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Détail de la mission'),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: InkWell(
              onTap: () => ExternalLauncher.openWhatsApp(
                mission.client.whatsappPhone ?? mission.client.phone,
                message:
                    'Bonjour ${mission.client.name}, je suis votre technicien IntervenPro pour l’intervention ${mission.reference}.',
              ),
              borderRadius: BorderRadius.circular(12),
              child: Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  color: AppColors.cardWhite,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: AppColors.borderLight, width: 1.2),
                ),
                child: const Icon(
                  Icons.chat_bubble_outline_rounded,
                  size: 19,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
          ),
        ],
      ),
      body: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Bandeau pleine largeur bleu nuit (Maquette)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.fromLTRB(20, 18, 20, 24),
              color: AppColors.navyDark,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (mission.isUrgent)
                        const StatusBadge(type: MissionBadgeType.urgent)
                      else
                        Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 4,
                          ),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.14),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: const Text(
                            'NORMAL',
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              letterSpacing: 0.4,
                            ),
                          ),
                        ),
                      const Spacer(),
                      StatusBadge.fromString(mission.status),
                    ],
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'INTERVENTION ${mission.reference.toUpperCase()}',
                    style: const TextStyle(
                      color: Color(0xFF93C5FD),
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.8,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    mission.title,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 22,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  const SizedBox(height: 18),
                  Row(
                    children: [
                      Container(
                        width: 38,
                        height: 38,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(
                          Icons.calendar_today_outlined,
                          size: 18,
                          color: Colors.white70,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Date et heure',
                            style: TextStyle(
                              color: Colors.white60,
                              fontSize: 12,
                            ),
                          ),
                          const SizedBox(height: 2),
                          Text(
                            '$dateFormatted • ${mission.formattedHour}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 14,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ),
                ],
              ),
            ),

            // Contenu en cartes
            Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                children: [
                  // 1. Carte Client
                  _WhiteCard(
                    title: 'Client',
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Container(
                              width: 44,
                              height: 44,
                              decoration: BoxDecoration(
                                color: AppColors.lightBlueBg,
                                borderRadius: BorderRadius.circular(12),
                              ),
                              alignment: Alignment.center,
                              child: Text(
                                mission.client.initials,
                                style: const TextStyle(
                                  color: AppColors.primaryBlue,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 15,
                                ),
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    mission.client.name,
                                    style: const TextStyle(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w800,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    mission.client.phone.isNotEmpty
                                        ? mission.client.phone
                                        : 'Téléphone non renseigné',
                                    style: const TextStyle(
                                      fontSize: 13,
                                      color: AppColors.textSecondary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),

                        // Boutons Appeler / WhatsApp côte à côte
                        Row(
                          children: [
                            Expanded(
                              child: InkWell(
                                onTap: () => ExternalLauncher.callPhone(
                                  mission.client.phone,
                                ),
                                borderRadius: BorderRadius.circular(12),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    vertical: 12,
                                  ),
                                  decoration: BoxDecoration(
                                    color: AppColors.lightBlueBg,
                                    borderRadius: BorderRadius.circular(12),
                                  ),
                                  child: const Row(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      Icon(
                                        Icons.call_outlined,
                                        size: 18,
                                        color: AppColors.primaryBlue,
                                      ),
                                      SizedBox(width: 8),
                                      Text(
                                        'Appeler',
                                        style: TextStyle(
                                          color: AppColors.primaryBlue,
                                          fontWeight: FontWeight.w700,
                                          fontSize: 14,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: InkWell(
                                onTap: () => ExternalLauncher.openWhatsApp(
                                  mission.client.whatsappPhone ??
                                      mission.client.phone,
                                  message:
                                      'Bonjour ${mission.client.name}, je suis votre technicien IntervenPro pour l’intervention ${mission.reference}.',
                                ),
                                borderRadius: BorderRadius.circular(12),
                                child: Container(
                                  padding: const EdgeInsets.symmetric(
                                    vertical: 12,
                                  ),
                                  decoration: BoxDecoration(
                                    color: AppColors.successBg,
                                    borderRadius: BorderRadius.circular(12),
                                  ),
                                  child: const Row(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    children: [
                                      Icon(
                                        Icons.chat_bubble_outline_rounded,
                                        size: 18,
                                        color: AppColors.successGreen,
                                      ),
                                      SizedBox(width: 8),
                                      Text(
                                        'WhatsApp',
                                        style: TextStyle(
                                          color: AppColors.successGreen,
                                          fontWeight: FontWeight.w700,
                                          fontSize: 14,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        const Divider(color: AppColors.borderLight, height: 1),
                        const SizedBox(height: 14),

                        // Adresse
                        Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Icon(
                              Icons.map_outlined,
                              size: 18,
                              color: AppColors.primaryBlue,
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text(
                                    'ADRESSE',
                                    style: TextStyle(
                                      fontSize: 10,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textMuted,
                                      letterSpacing: 0.6,
                                    ),
                                  ),
                                  const SizedBox(height: 3),
                                  Text(
                                    mission.client.address,
                                    style: const TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w600,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                  if (mission.client.addressLandmark != null &&
                                      mission
                                          .client
                                          .addressLandmark!
                                          .isNotEmpty) ...[
                                    const SizedBox(height: 2),
                                    Text(
                                      mission.client.addressLandmark!,
                                      style: const TextStyle(
                                        fontSize: 13,
                                        color: AppColors.textSecondary,
                                      ),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 2. Carte Équipement (Grille 2 colonnes comme sur la maquette)
                  _WhiteCard(
                    title: 'Équipement',
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: _SpecField(
                                label: 'TYPE',
                                value:
                                    mission.client.equipmentName ??
                                    'Non spécifié',
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: _SpecField(
                                label: 'MARQUE',
                                value: mission.client.equipmentBrand ?? '—',
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 14),
                        Row(
                          children: [
                            Expanded(
                              child: _SpecField(
                                label: 'MODÈLE',
                                value: mission.client.equipmentModel ?? '—',
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: _SpecField(
                                label: 'N° DE SÉRIE',
                                value: mission.client.equipmentSerial ?? '—',
                              ),
                            ),
                          ],
                        ),
                        if (mission.client.equipmentLocation != null &&
                            mission.client.equipmentLocation!.isNotEmpty) ...[
                          const SizedBox(height: 14),
                          _SpecField(
                            label: 'EMPLACEMENT',
                            value: mission.client.equipmentLocation!,
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 3. Carte Problème signalé
                  _WhiteCard(
                    title: 'Problème signalé',
                    child: Text(
                      mission.description,
                      style: const TextStyle(
                        fontSize: 14,
                        height: 1.5,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 4. Bouton carte "Ouvrir dans Google Maps >"
                  InkWell(
                    onTap: () => ExternalLauncher.openMaps(
                      address: mission.client.address,
                      lat: mission.client.latitude,
                      lng: mission.client.longitude,
                    ),
                    borderRadius: BorderRadius.circular(16),
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 16,
                      ),
                      decoration: BoxDecoration(
                        color: AppColors.cardWhite,
                        borderRadius: BorderRadius.circular(16),
                        border: Border.all(color: AppColors.borderLight),
                      ),
                      child: const Row(
                        children: [
                          Icon(
                            Icons.map_outlined,
                            size: 20,
                            color: AppColors.primaryBlue,
                          ),
                          SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              'Ouvrir dans Google Maps',
                              style: TextStyle(
                                fontSize: 14,
                                fontWeight: FontWeight.w700,
                                color: AppColors.textPrimary,
                              ),
                            ),
                          ),
                          Icon(
                            Icons.chevron_right_rounded,
                            color: AppColors.textMuted,
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                ],
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: Container(
        color: AppColors.cardWhite,
        padding: EdgeInsets.fromLTRB(
          16,
          12,
          16,
          MediaQuery.of(context).padding.bottom + 12,
        ),
        child: ElevatedButton.icon(
          onPressed: () {
            Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => MissionProgressionScreen(missionId: mission.id),
              ),
            );
          },
          icon: Icon(
            mission.isCompleted
                ? Icons.visibility_outlined
                : Icons.handyman_outlined,
            size: 19,
          ),
          label: Text(
            mission.isCompleted
                ? 'Voir le suivi de mission'
                : "Commencer l'intervention",
          ),
        ),
      ),
    );
  }
}

class _WhiteCard extends StatelessWidget {
  final String title;
  final Widget child;

  const _WhiteCard({required this.title, required this.child});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.cardWhite,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: AppColors.borderLight, width: 0.9),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 14),
          child,
        ],
      ),
    );
  }
}

class _SpecField extends StatelessWidget {
  final String label;
  final String value;

  const _SpecField({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 10,
            fontWeight: FontWeight.w700,
            color: AppColors.textMuted,
            letterSpacing: 0.6,
          ),
        ),
        const SizedBox(height: 3),
        Text(
          value,
          style: const TextStyle(
            fontSize: 14,
            fontWeight: FontWeight.w700,
            color: AppColors.textPrimary,
          ),
        ),
      ],
    );
  }
}
