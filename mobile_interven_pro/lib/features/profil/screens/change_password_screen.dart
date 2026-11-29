import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../auth/providers/auth_provider.dart';

/// Changement de mot de passe d'un utilisateur connecté.
/// Le serveur déconnecte les autres appareils ; celui-ci reste connecté.
class ChangePasswordScreen extends ConsumerStatefulWidget {
  const ChangePasswordScreen({super.key});

  @override
  ConsumerState<ChangePasswordScreen> createState() =>
      _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends ConsumerState<ChangePasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _oldCtrl = TextEditingController();
  final _newCtrl = TextEditingController();
  final _confirmCtrl = TextEditingController();
  bool _obscure = true;

  @override
  void dispose() {
    _oldCtrl.dispose();
    _newCtrl.dispose();
    _confirmCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    FocusScope.of(context).unfocus();

    final ok = await ref
        .read(authProvider.notifier)
        .changePassword(
          oldPassword: _oldCtrl.text,
          newPassword: _newCtrl.text,
        );

    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    if (ok) {
      Navigator.of(context).pop();
      messenger.showSnackBar(
        const SnackBar(
          content: Text(
            'Mot de passe modifié. Vos autres appareils ont été déconnectés.',
          ),
          backgroundColor: AppColors.successGreen,
        ),
      );
    } else {
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            ref.read(authProvider).error ??
                'Impossible de changer le mot de passe.',
          ),
          backgroundColor: AppColors.urgentRed,
        ),
      );
    }
  }

  Widget _label(String text) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: Text(
      text,
      style: const TextStyle(
        fontSize: 13,
        fontWeight: FontWeight.w700,
        color: AppColors.textPrimary,
      ),
    ),
  );

  InputDecoration _decoration(String hint, {bool toggle = false}) =>
      InputDecoration(
        hintText: hint,
        suffixIcon: toggle
            ? IconButton(
                icon: Icon(
                  _obscure
                      ? Icons.visibility_off_outlined
                      : Icons.visibility_outlined,
                  size: 20,
                ),
                onPressed: () => setState(() => _obscure = !_obscure),
              )
            : null,
      );

  @override
  Widget build(BuildContext context) {
    final isLoading = ref.watch(authProvider).isLoading;

    return Scaffold(
      backgroundColor: AppColors.scaffoldBg,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: IconButton(
          icon: const Icon(Icons.chevron_left_rounded, size: 28),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: const Text('Changer mon mot de passe'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(20),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _label('Mot de passe actuel'),
              TextFormField(
                controller: _oldCtrl,
                obscureText: _obscure,
                decoration: _decoration('Votre mot de passe actuel'),
                validator: (v) => (v == null || v.isEmpty)
                    ? 'Saisissez votre mot de passe actuel'
                    : null,
              ),
              const SizedBox(height: 18),

              _label('Nouveau mot de passe'),
              TextFormField(
                controller: _newCtrl,
                obscureText: _obscure,
                decoration: _decoration('8 caractères minimum', toggle: true),
                validator: (v) {
                  if (v == null || v.length < 8) return 'Au moins 8 caractères';
                  if (v == _oldCtrl.text) {
                    return 'Doit être différent de l\'actuel';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 18),

              _label('Confirmer le nouveau mot de passe'),
              TextFormField(
                controller: _confirmCtrl,
                obscureText: _obscure,
                decoration: _decoration('Retapez le nouveau mot de passe'),
                validator: (v) => v != _newCtrl.text
                    ? 'Les mots de passe ne correspondent pas'
                    : null,
              ),
              const SizedBox(height: 10),
              const Text(
                'Après le changement, vos autres appareils seront déconnectés.',
                style: TextStyle(fontSize: 11, color: AppColors.textMuted),
              ),
            ],
          ),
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
          onPressed: isLoading ? null : _submit,
          icon: isLoading
              ? const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    color: Colors.white,
                  ),
                )
              : const Icon(Icons.lock_reset_rounded, size: 20),
          label: const Text('Valider'),
        ),
      ),
    );
  }
}
