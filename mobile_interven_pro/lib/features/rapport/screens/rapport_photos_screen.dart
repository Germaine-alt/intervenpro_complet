import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../../../core/utils/image_compressor.dart';
import '../../../shared/theme/app_theme.dart';
import '../providers/rapport_provider.dart';

class RapportPhotosScreen extends ConsumerStatefulWidget {
  final int missionId;
  final String missionReference;

  const RapportPhotosScreen({
    super.key,
    required this.missionId,
    required this.missionReference,
  });

  @override
  ConsumerState<RapportPhotosScreen> createState() =>
      _RapportPhotosScreenState();
}

class _RapportPhotosScreenState extends ConsumerState<RapportPhotosScreen> {
  final ImagePicker _picker = ImagePicker();
  late List<String> _avantPaths;
  late List<String> _apresPaths;
  bool _targetIsBefore = true; // true = Avant, false = Après
  bool _isCompressing = false;

  @override
  void initState() {
    super.initState();
    final draft = ref
        .read(rapportProvider.notifier)
        .getOrCreate(widget.missionId, widget.missionReference);
    _avantPaths = [...draft.photosAvantPaths];
    _apresPaths = [...draft.photosApresPaths];
  }

  int get _totalCount => _avantPaths.length + _apresPaths.length;

  Future<void> _pickImage(ImageSource source, {bool? forceBefore}) async {
    if (_totalCount >= 10) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Limite maximale de 10 photos atteinte.'),
          backgroundColor: AppColors.warningOrange,
        ),
      );
      return;
    }

    final isBefore = forceBefore ?? _targetIsBefore;
    final XFile? picked = await _picker.pickImage(source: source);
    if (picked == null) return;

    setState(() => _isCompressing = true);
    final compressed = await ImageCompressor.compressImage(File(picked.path));

    if (!mounted) return;
    setState(() {
      if (isBefore) {
        _avantPaths.add(compressed.path);
      } else {
        _apresPaths.add(compressed.path);
      }
      _isCompressing = false;
    });
  }

  void _saveAndClose() {
    ref
        .read(rapportProvider.notifier)
        .setPhotos(
          widget.missionId,
          widget.missionReference,
          avant: _avantPaths,
          apres: _apresPaths,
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
        title: const Text('Photos'),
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
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  '$_totalCount/10',
                  style: const TextStyle(
                    color: AppColors.warningOrange,
                    fontWeight: FontWeight.w800,
                    fontSize: 12,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Encadré bleu clair (Maquette)
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppColors.lightBlueBg.withValues(alpha: 0.75),
                borderRadius: BorderRadius.circular(14),
              ),
              child: const Row(
                children: [
                  Icon(
                    Icons.camera_alt_outlined,
                    size: 20,
                    color: AppColors.primaryBlue,
                  ),
                  SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          "Documentez l'intervention",
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        SizedBox(height: 2),
                        Text(
                          'Les images sont compressées automatiquement.',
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
            ),
            const SizedBox(height: 22),

            // Section 1 : Avant l'intervention
            _PhotoSectionGrid(
              title: "Avant l'intervention",
              paths: _avantPaths,
              isSelectedSection: _targetIsBefore,
              onSelectSection: () => setState(() => _targetIsBefore = true),
              onAddTap: () {
                setState(() => _targetIsBefore = true);
                _showSourceSheet(true);
              },
              onRemove: (idx) => setState(() => _avantPaths.removeAt(idx)),
            ),
            const SizedBox(height: 24),

            // Section 2 : Après l'intervention
            _PhotoSectionGrid(
              title: "Après l'intervention",
              paths: _apresPaths,
              isSelectedSection: !_targetIsBefore,
              onSelectSection: () => setState(() => _targetIsBefore = false),
              onAddTap: () {
                setState(() => _targetIsBefore = false);
                _showSourceSheet(false);
              },
              onRemove: (idx) => setState(() => _apresPaths.removeAt(idx)),
            ),
            const SizedBox(height: 24),

            if (_isCompressing)
              const Padding(
                padding: EdgeInsets.only(bottom: 16),
                child: Center(
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                      SizedBox(width: 10),
                      Text('Compression en cours...'),
                    ],
                  ),
                ),
              ),

            // 2 Boutons : Prendre une photo / Choisir dans la galerie (Maquette)
            Row(
              children: [
                Expanded(
                  child: _SourceTileButton(
                    icon: Icons.camera_alt_outlined,
                    label: 'Prendre une photo',
                    onTap: () => _pickImage(ImageSource.camera),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _SourceTileButton(
                    icon: Icons.photo_library_outlined,
                    label: 'Choisir dans la galerie',
                    onTap: () => _pickImage(ImageSource.gallery),
                  ),
                ),
              ],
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
        child: ElevatedButton(
          onPressed: _saveAndClose,
          child: const Text('Enregistrer les photos'),
        ),
      ),
    );
  }

  void _showSourceSheet(bool isBefore) {
    showModalBottomSheet(
      context: context,
      backgroundColor: AppColors.cardWhite,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (ctx) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(
                Icons.camera_alt_outlined,
                color: AppColors.primaryBlue,
              ),
              title: const Text('Prendre une photo'),
              onTap: () {
                Navigator.pop(ctx);
                _pickImage(ImageSource.camera, forceBefore: isBefore);
              },
            ),
            ListTile(
              leading: const Icon(
                Icons.photo_library_outlined,
                color: AppColors.primaryBlue,
              ),
              title: const Text('Choisir dans la galerie'),
              onTap: () {
                Navigator.pop(ctx);
                _pickImage(ImageSource.gallery, forceBefore: isBefore);
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _PhotoSectionGrid extends StatelessWidget {
  final String title;
  final List<String> paths;
  final bool isSelectedSection;
  final VoidCallback onSelectSection;
  final VoidCallback onAddTap;
  final ValueChanged<int> onRemove;

  const _PhotoSectionGrid({
    required this.title,
    required this.paths,
    required this.isSelectedSection,
    required this.onSelectSection,
    required this.onAddTap,
    required this.onRemove,
  });

  @override
  Widget build(BuildContext context) {
    final countText = '${paths.length} photo${paths.length > 1 ? 's' : ''}';

    return GestureDetector(
      onTap: onSelectSection,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                title,
                style: const TextStyle(
                  fontSize: 15,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
              Text(
                countText,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textMuted,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            itemCount: paths.length + 1,
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 2,
              crossAxisSpacing: 12,
              mainAxisSpacing: 12,
              childAspectRatio: 1.35,
            ),
            itemBuilder: (context, index) {
              if (index == paths.length) {
                // Carte "+ Ajouter"
                return InkWell(
                  onTap: onAddTap,
                  borderRadius: BorderRadius.circular(14),
                  child: Container(
                    decoration: BoxDecoration(
                      color: AppColors.cardWhite,
                      borderRadius: BorderRadius.circular(14),
                      border: Border.all(
                        color: isSelectedSection
                            ? AppColors.textPrimary
                            : AppColors.borderLight,
                        width: isSelectedSection ? 1.4 : 1.0,
                      ),
                    ),
                    child: const Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(
                          Icons.add_rounded,
                          size: 24,
                          color: AppColors.primaryBlue,
                        ),
                        SizedBox(height: 4),
                        Text(
                          'Ajouter',
                          style: TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w700,
                            color: AppColors.primaryBlue,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }
              // Miniature photo avec icône poubelle en haut à droite
              return Stack(
                fit: StackFit.expand,
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(14),
                    child: Image.file(File(paths[index]), fit: BoxFit.cover),
                  ),
                  Positioned(
                    top: 8,
                    right: 8,
                    child: GestureDetector(
                      onTap: () => onRemove(index),
                      child: Container(
                        width: 28,
                        height: 28,
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Icon(
                          Icons.delete_outline_rounded,
                          size: 16,
                          color: Colors.white,
                        ),
                      ),
                    ),
                  ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}

class _SourceTileButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  const _SourceTileButton({
    required this.icon,
    required this.label,
    required this.onTap,
  });
  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 10),
        decoration: BoxDecoration(
          color: AppColors.cardWhite,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: AppColors.borderLight),
        ),
        child: Column(
          children: [
            Icon(icon, size: 22, color: AppColors.primaryBlue),
            const SizedBox(height: 8),
            Text(
              label,
              textAlign: TextAlign.center,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: AppColors.textPrimary,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
