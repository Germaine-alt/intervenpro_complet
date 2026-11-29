import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../missions/providers/mission_provider.dart';
import '../models/rapport_model.dart';
import '../providers/rapport_provider.dart';
import '../services/rapport_service.dart';
import 'rapport_photos_screen.dart';
import 'rapport_signature_screen.dart';
import 'rapport_success_screen.dart';

class RapportFormScreen extends ConsumerStatefulWidget {
  final int missionId;
  final String missionReference;

  const RapportFormScreen({
    super.key,
    required this.missionId,
    required this.missionReference,
  });

  @override
  ConsumerState<RapportFormScreen> createState() => _RapportFormScreenState();
}

class _RapportFormScreenState extends ConsumerState<RapportFormScreen> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _diagnosticController;
  late TextEditingController _travauxController;
  late TextEditingController _observationsController;
  bool _isSubmitting = false;

  @override
  void initState() {
    super.initState();
    final draft = ref
        .read(rapportProvider.notifier)
        .getOrCreate(widget.missionId, widget.missionReference);

    _diagnosticController = TextEditingController(text: draft.diagnostic);
    _travauxController = TextEditingController(text: draft.travauxRealises);
    _observationsController = TextEditingController(text: draft.observations);

    // Si le brouillon vient de Hive (redémarrage de l'app), on le remet dans
    // le provider pour que pièces, photos et signature s'affichent aussi.
    // Interdit de modifier un provider pendant initState : après le 1er rendu.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      ref.read(rapportProvider.notifier).updateDraft(widget.missionId, draft);
    });
  }

  @override
  void dispose() {
    _diagnosticController.dispose();
    _travauxController.dispose();
    _observationsController.dispose();
    super.dispose();
  }

  void _syncTextFieldsToState() {
    final notifier = ref.read(rapportProvider.notifier);
    final current = notifier.getOrCreate(
      widget.missionId,
      widget.missionReference,
    );
    notifier.updateDraft(
      widget.missionId,
      current.copyWith(
        diagnostic: _diagnosticController.text,
        travauxRealises: _travauxController.text,
        observations: _observationsController.text,
      ),
    );
  }

  void _openAddPartDialog() {
    final nameCtrl = TextEditingController();
    int qty = 1;

    showDialog(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          backgroundColor: AppColors.cardWhite,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(18),
          ),
          title: const Text(
            'Ajouter une pièce',
            style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18),
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text(
                'Désignation de la pièce',
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 8),
              TextField(
                controller: nameCtrl,
                autofocus: true,
                decoration: const InputDecoration(
                  hintText: 'Ex : Filtre climatiseur',
                ),
              ),
              const SizedBox(height: 16),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  const Text(
                    'Quantité',
                    style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                  ),
                  Row(
                    children: [
                      IconButton(
                        onPressed: qty > 1
                            ? () => setDialogState(() => qty--)
                            : null,
                        icon: const Icon(Icons.remove_circle_outline),
                      ),
                      Text(
                        '$qty',
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      IconButton(
                        onPressed: () => setDialogState(() => qty++),
                        icon: const Icon(
                          Icons.add_circle_outline,
                          color: AppColors.primaryBlue,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(ctx),
              child: const Text('Annuler'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(minimumSize: const Size(100, 44)),
              onPressed: () {
                if (nameCtrl.text.trim().isEmpty) return;
                ref
                    .read(rapportProvider.notifier)
                    .addPart(
                      widget.missionId,
                      widget.missionReference,
                      UsedPartItem(name: nameCtrl.text.trim(), quantity: qty),
                    );
                Navigator.pop(ctx);
              },
              child: const Text('Ajouter'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _saveDraft() async {
    _syncTextFieldsToState();
    final draft = ref
        .read(rapportProvider.notifier)
        .getOrCreate(widget.missionId, widget.missionReference);

    await ref.read(rapportServiceProvider).saveDraftLocally(draft);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        content: Text('Brouillon enregistré localement.'),
        backgroundColor: AppColors.navyDark,
      ),
    );
  }

  Future<void> _submitRapport() async {
    if (!_formKey.currentState!.validate()) return;
    _syncTextFieldsToState();

    setState(() => _isSubmitting = true);
    final draft = ref
        .read(rapportProvider.notifier)
        .getOrCreate(widget.missionId, widget.missionReference);

    final bool isSyncedOnline;
    try {
      isSyncedOnline = await ref
          .read(rapportServiceProvider)
          .submitRapport(draft);
    } catch (e) {
      if (!mounted) return;
      setState(() => _isSubmitting = false);
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(e.toString())));
      return;
    }

    if (isSyncedOnline) {
      // Le serveur a terminé l'intervention : on relit son état réel.
      await ref
          .read(missionsProvider.notifier)
          .changeStatus(widget.missionId, 'terminee');
    } else {
      // Rapport en file d'attente hors ligne : affichage « terminée » en attendant.
      ref
          .read(missionsProvider.notifier)
          .markCompletedLocally(widget.missionId);
    }

    // Le rapport est parti (serveur ou file d'envoi) : le brouillon ne doit
    // plus réapparaître si on rouvre le formulaire de cette mission.
    await ref.read(rapportProvider.notifier).clearDraft(widget.missionId);

    if (!mounted) return;
    setState(() => _isSubmitting = false);

    Navigator.of(context).pushReplacement(
      MaterialPageRoute(
        builder: (_) => RapportSuccessScreen(
          missionReference: widget.missionReference,
          isSyncedOnline: isSyncedOnline,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final draftsMap = ref.watch(rapportProvider);
    final draft =
        draftsMap[widget.missionId] ??
        RapportDraft(
          missionId: widget.missionId,
          missionReference: widget.missionReference,
        );

    final completed = draft.completedSectionsCount;

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text("Rapport d'intervention"),
        actions: [
          Padding(
            padding: const EdgeInsets.only(right: 16),
            child: Center(
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 5,
                ),
                decoration: BoxDecoration(
                  color: AppColors.warningBg,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: const Text(
                  'Brouillon',
                  style: TextStyle(
                    color: AppColors.warningOrange,
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
            ),
          ),
        ],
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(34),
          child: Container(
            color: AppColors.cardWhite,
            padding: const EdgeInsets.fromLTRB(20, 0, 20, 10),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(4),
                  child: LinearProgressIndicator(
                    value: completed / 5,
                    minHeight: 4,
                    backgroundColor: AppColors.borderLight,
                    valueColor: const AlwaysStoppedAnimation<Color>(
                      AppColors.primaryBlue,
                    ),
                  ),
                ),
                const SizedBox(height: 6),
                Text(
                  '$completed sections sur 5 complétées',
                  style: const TextStyle(
                    fontSize: 11,
                    color: AppColors.textMuted,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
      body: Form(
        key: _formKey,
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              // 1. Diagnostic
              _SectionBox(
                stepNumber: 1,
                isCompleted: _diagnosticController.text.trim().isNotEmpty,
                title: 'Diagnostic',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Panne constatée *',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: AppColors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _diagnosticController,
                      maxLines: 3,
                      onChanged: (_) {
                        _syncTextFieldsToState();
                        setState(() {});
                      },
                      decoration: const InputDecoration(
                        hintText: 'Décrivez la panne constatée sur place...',
                      ),
                      validator: (v) => v == null || v.trim().isEmpty
                          ? 'Le diagnostic est obligatoire'
                          : null,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // 2. Travaux réalisés
              _SectionBox(
                stepNumber: 2,
                isCompleted: _travauxController.text.trim().isNotEmpty,
                title: 'Travaux réalisés',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Opérations effectuées *',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: AppColors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _travauxController,
                      maxLines: 3,
                      onChanged: (_) {
                        _syncTextFieldsToState();
                        setState(() {});
                      },
                      decoration: const InputDecoration(
                        hintText:
                            'Détaillez les opérations techniques réalisées...',
                      ),
                      validator: (v) => v == null || v.trim().isEmpty
                          ? 'Les travaux réalisés sont obligatoires'
                          : null,
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // 3. Pièces utilisées (Maquette 3 : liste + quantité + poubelle rouge)
              _SectionBox(
                stepNumber: 3,
                isCompleted: draft.piecesUtilisees.isNotEmpty,
                title: 'Pièces utilisées',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    ...List.generate(draft.piecesUtilisees.length, (idx) {
                      final part = draft.piecesUtilisees[idx];
                      return Container(
                        margin: const EdgeInsets.only(bottom: 10),
                        padding: const EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 12,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.scaffoldBg,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Row(
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    part.name,
                                    style: const TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    'Quantité : ${part.quantity}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: AppColors.textSecondary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            IconButton(
                              onPressed: () => ref
                                  .read(rapportProvider.notifier)
                                  .removePart(
                                    widget.missionId,
                                    widget.missionReference,
                                    idx,
                                  ),
                              icon: const Icon(
                                Icons.delete_outline_rounded,
                                color: AppColors.urgentRed,
                                size: 20,
                              ),
                            ),
                          ],
                        ),
                      );
                    }),
                    // Bouton "+ Ajouter une pièce"
                    OutlinedButton.icon(
                      onPressed: _openAddPartDialog,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: AppColors.primaryBlue,
                        minimumSize: const Size(double.infinity, 46),
                      ),
                      icon: const Icon(Icons.add_rounded, size: 19),
                      label: const Text('Ajouter une pièce'),
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      "Les prix de l'entreprise ne sont pas affichés.",
                      style: TextStyle(
                        fontSize: 11,
                        color: AppColors.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // 4. Observations
              _SectionBox(
                stepNumber: 4,
                isCompleted: _observationsController.text.trim().isNotEmpty,
                title: 'Observations',
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Notes complémentaires (facultatif)',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: AppColors.textPrimary,
                      ),
                    ),
                    const SizedBox(height: 8),
                    TextFormField(
                      controller: _observationsController,
                      maxLines: 3,
                      onChanged: (_) {
                        _syncTextFieldsToState();
                        setState(() {});
                      },
                      decoration: const InputDecoration(
                        hintText:
                            'Ajoutez une recommandation pour le client...',
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              // 5. Photos et signature (Maquette 2)
              _SectionBox(
                stepNumber: 5,
                isCompleted: draft.totalPhotosCount > 0 || draft.hasSignature,
                title: 'Photos et signature',
                child: Column(
                  children: [
                    // Ligne Photos de l'intervention
                    InkWell(
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => RapportPhotosScreen(
                              missionId: widget.missionId,
                              missionReference: widget.missionReference,
                            ),
                          ),
                        );
                      },
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 8),
                        child: Row(
                          children: [
                            Container(
                              width: 40,
                              height: 40,
                              decoration: BoxDecoration(
                                color: AppColors.lightBlueBg,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.camera_alt_outlined,
                                size: 20,
                                color: AppColors.primaryBlue,
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text(
                                    "Photos de l'intervention",
                                    style: TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    draft.totalPhotosCount == 0
                                        ? 'Aucune photo ajoutée'
                                        : '${draft.totalPhotosCount} photo${draft.totalPhotosCount > 1 ? 's' : ''} ajoutée${draft.totalPhotosCount > 1 ? 's' : ''}',
                                    style: TextStyle(
                                      fontSize: 12,
                                      color: draft.totalPhotosCount > 0
                                          ? AppColors.primaryBlue
                                          : AppColors.textMuted,
                                      fontWeight: draft.totalPhotosCount > 0
                                          ? FontWeight.w600
                                          : FontWeight.w400,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            const Icon(
                              Icons.chevron_right_rounded,
                              color: AppColors.textMuted,
                            ),
                          ],
                        ),
                      ),
                    ),
                    const Divider(color: AppColors.borderLight, height: 16),

                    // Ligne Signature du client
                    InkWell(
                      onTap: () {
                        Navigator.of(context).push(
                          MaterialPageRoute(
                            builder: (_) => RapportSignatureScreen(
                              missionId: widget.missionId,
                              missionReference: widget.missionReference,
                            ),
                          ),
                        );
                      },
                      child: Padding(
                        padding: const EdgeInsets.symmetric(vertical: 8),
                        child: Row(
                          children: [
                            Container(
                              width: 40,
                              height: 40,
                              decoration: BoxDecoration(
                                color: AppColors.lightBlueBg,
                                borderRadius: BorderRadius.circular(10),
                              ),
                              child: const Icon(
                                Icons.draw_outlined,
                                size: 20,
                                color: AppColors.primaryBlue,
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  const Text(
                                    'Signature du client',
                                    style: TextStyle(
                                      fontSize: 14,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(height: 2),
                                  Text(
                                    draft.hasSignature
                                        ? (draft.signerName.isNotEmpty
                                              ? 'Signé par ${draft.signerName}'
                                              : 'Signature enregistrée')
                                        : 'Facultative',
                                    style: TextStyle(
                                      fontSize: 12,
                                      color: draft.hasSignature
                                          ? AppColors.successGreen
                                          : AppColors.textMuted,
                                      fontWeight: draft.hasSignature
                                          ? FontWeight.w600
                                          : FontWeight.w400,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            const Icon(
                              Icons.chevron_right_rounded,
                              color: AppColors.textMuted,
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),
            ],
          ),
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
        child: Row(
          children: [
            Expanded(
              flex: 2,
              child: OutlinedButton(
                onPressed: _isSubmitting ? null : _saveDraft,
                child: const Text('Enregistrer'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              flex: 3,
              child: ElevatedButton.icon(
                onPressed: _isSubmitting ? null : _submitRapport,
                icon: _isSubmitting
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.5,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.send_outlined, size: 18),
                label: const Text('Soumettre'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SectionBox extends StatelessWidget {
  final int stepNumber;
  final bool isCompleted;
  final String title;
  final Widget child;

  const _SectionBox({
    required this.stepNumber,
    required this.isCompleted,
    required this.title,
    required this.child,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: AppColors.cardWhite,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.borderLight, width: 0.9),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 24,
                height: 24,
                decoration: BoxDecoration(
                  color: isCompleted
                      ? AppColors.successBg
                      : AppColors.scaffoldBg,
                  borderRadius: BorderRadius.circular(7),
                ),
                alignment: Alignment.center,
                child: isCompleted
                    ? const Icon(
                        Icons.check_rounded,
                        size: 15,
                        color: AppColors.successGreen,
                      )
                    : Text(
                        '$stepNumber',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textMuted,
                        ),
                      ),
              ),
              const SizedBox(width: 10),
              Text(
                title,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          child,
        ],
      ),
    );
  }
}
