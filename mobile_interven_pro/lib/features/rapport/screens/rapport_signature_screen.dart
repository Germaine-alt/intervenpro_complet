import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:signature/signature.dart';

import '../../../shared/theme/app_theme.dart';
import '../providers/rapport_provider.dart';

class RapportSignatureScreen extends ConsumerStatefulWidget {
  final int missionId;
  final String missionReference;

  const RapportSignatureScreen({
    super.key,
    required this.missionId,
    required this.missionReference,
  });

  @override
  ConsumerState<RapportSignatureScreen> createState() =>
      _RapportSignatureScreenState();
}

class _RapportSignatureScreenState
    extends ConsumerState<RapportSignatureScreen> {
  late SignatureController _signatureController;
  late TextEditingController _signerNameController;

  @override
  void initState() {
    super.initState();
    final draft = ref
        .read(rapportProvider.notifier)
        .getOrCreate(widget.missionId, widget.missionReference);

    _signerNameController = TextEditingController(text: draft.signerName);
    _signatureController = SignatureController(
      penStrokeWidth: 3.0,
      penColor: AppColors.navyDark,
      exportBackgroundColor: Colors.white,
    );
  }

  @override
  void dispose() {
    _signatureController.dispose();
    _signerNameController.dispose();
    super.dispose();
  }

  Future<void> _confirmSignature() async {
    final bytes = await _signatureController.toPngBytes();
    ref
        .read(rapportProvider.notifier)
        .setSignature(
          widget.missionId,
          widget.missionReference,
          bytes: bytes,
          signerName: _signerNameController.text.trim(),
        );
    if (mounted) Navigator.of(context).pop();
  }

  void _skipSignature() {
    ref
        .read(rapportProvider.notifier)
        .setSignature(
          widget.missionId,
          widget.missionReference,
          signerName: '',
          clear: true,
        );
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Signature du client'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            const SizedBox(height: 8),
            // Icône signature
            Container(
              width: 52,
              height: 52,
              decoration: BoxDecoration(
                color: AppColors.lightBlueBg,
                borderRadius: BorderRadius.circular(14),
              ),
              child: const Icon(
                Icons.draw_outlined,
                color: AppColors.primaryBlue,
                size: 26,
              ),
            ),
            const SizedBox(height: 14),
            const Text(
              'Signature de validation',
              style: TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w800,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 6),
            const Text(
              'Invitez le client à signer dans la zone ci-dessous. Cette étape reste facultative.',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontSize: 13,
                height: 1.4,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(height: 20),

            // Pad de signature blanc (Maquette)
            Container(
              height: 210,
              decoration: BoxDecoration(
                color: AppColors.cardWhite,
                borderRadius: BorderRadius.circular(18),
                border: Border.all(color: AppColors.borderLight, width: 1.2),
              ),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(18),
                child: Stack(
                  children: [
                    Signature(
                      controller: _signatureController,
                      backgroundColor: AppColors.cardWhite,
                    ),
                    const Positioned(
                      bottom: 12,
                      left: 0,
                      right: 0,
                      child: IgnorePointer(
                        child: Text(
                          'SIGNATURE DU CLIENT',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 1.0,
                            color: AppColors.textMuted,
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 8),

            // Bouton rouge "Effacer la signature"
            TextButton.icon(
              onPressed: () => _signatureController.clear(),
              icon: const Icon(
                Icons.delete_outline_rounded,
                size: 17,
                color: AppColors.urgentRed,
              ),
              label: const Text(
                'Effacer la signature',
                style: TextStyle(
                  color: AppColors.urgentRed,
                  fontWeight: FontWeight.w600,
                  fontSize: 13,
                ),
              ),
            ),
            const SizedBox(height: 12),

            // Champ Nom du signataire
            const Align(
              alignment: Alignment.centerLeft,
              child: Text(
                'Nom du signataire',
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _signerNameController,
              decoration: const InputDecoration(hintText: 'Ex : Kodjo Mensah'),
            ),
            const SizedBox(height: 16),

            // Encadré bouclier sans engagement financier (Maquette)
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
                    Icons.verified_user_outlined,
                    size: 18,
                    color: AppColors.primaryBlue,
                  ),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'Cette signature confirme la réalisation de l’intervention, sans engagement financier.',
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
      bottomNavigationBar: Container(
        color: AppColors.cardWhite,
        padding: EdgeInsets.fromLTRB(
          20,
          12,
          20,
          MediaQuery.of(context).padding.bottom + 12,
        ),
        child: Row(
          children: [
            Expanded(
              flex: 2,
              child: OutlinedButton(
                onPressed: _skipSignature,
                child: const Text('Passer'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              flex: 3,
              child: ElevatedButton.icon(
                onPressed: _confirmSignature,
                icon: const Icon(Icons.check_rounded, size: 19),
                label: const Text('Confirmer'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
