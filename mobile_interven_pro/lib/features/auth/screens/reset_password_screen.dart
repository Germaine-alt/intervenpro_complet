import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../providers/auth_provider.dart';

/// Étape 2 du « mot de passe oublié » : code à 6 chiffres reçu par e-mail
/// + nouveau mot de passe.
class ResetPasswordScreen extends ConsumerStatefulWidget {
  /// Identifiant / e-mail saisi à l'étape 1.
  final String identifier;

  const ResetPasswordScreen({super.key, required this.identifier});

  @override
  ConsumerState<ResetPasswordScreen> createState() =>
      _ResetPasswordScreenState();
}

class _ResetPasswordScreenState extends ConsumerState<ResetPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _codeController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmController = TextEditingController();
  bool _obscure = true;
  bool _isDone = false;
  bool _isResending = false;

  @override
  void dispose() {
    _codeController.dispose();
    _passwordController.dispose();
    _confirmController.dispose();
    super.dispose();
  }

  void _showError(String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message), backgroundColor: AppColors.urgentRed),
    );
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    final ok = await ref
        .read(authProvider.notifier)
        .confirmPasswordReset(
          identifier: widget.identifier,
          code: _codeController.text.trim(),
          newPassword: _passwordController.text,
        );

    if (!mounted) return;
    if (ok) {
      setState(() => _isDone = true);
    } else {
      _showError(
        ref.read(authProvider).error ?? 'Impossible de réinitialiser.',
      );
    }
  }

  Future<void> _resendCode() async {
    setState(() => _isResending = true);
    final ok = await ref
        .read(authProvider.notifier)
        .sendPasswordReset(widget.identifier);
    if (!mounted) return;
    setState(() => _isResending = false);

    if (ok) {
      _codeController.clear();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Un nouveau code vient d\'être envoyé par e-mail.'),
          backgroundColor: AppColors.navyDark,
        ),
      );
    } else {
      _showError(ref.read(authProvider).error ?? 'Erreur lors de l\'envoi.');
    }
  }

  void _backToLogin() =>
      Navigator.of(context).popUntil((route) => route.isFirst);

  @override
  Widget build(BuildContext context) {
    final isLoading = ref.watch(authProvider).isLoading;

    return Scaffold(
      backgroundColor: AppColors.cardWhite,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        leading: _isDone
            ? null
            : IconButton(
                icon: const Icon(
                  Icons.chevron_left_rounded,
                  size: 28,
                  color: AppColors.textPrimary,
                ),
                onPressed: () => Navigator.of(context).pop(),
              ),
        automaticallyImplyLeading: false,
        title: const Text('Nouveau mot de passe'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 32, 24, 24),
        child: _isDone ? _buildDoneView() : _buildFormView(isLoading),
      ),
    );
  }

  Widget _buildFormView(bool isLoading) {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 52,
            height: 52,
            decoration: BoxDecoration(
              color: AppColors.lightBlueBg,
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Icon(
              Icons.mark_email_read_outlined,
              color: AppColors.primaryBlue,
              size: 24,
            ),
          ),
          const SizedBox(height: 22),
          const Text(
            'Saisissez le code reçu',
            style: TextStyle(
              fontSize: 26,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          const Text(
            'Entrez le code à 6 chiffres envoyé par e-mail (valable 15 minutes), puis choisissez votre nouveau mot de passe.',
            style: TextStyle(
              fontSize: 14,
              height: 1.45,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 28),

          const Text(
            'Code de vérification',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          TextFormField(
            controller: _codeController,
            keyboardType: TextInputType.number,
            inputFormatters: [
              FilteringTextInputFormatter.digitsOnly,
              LengthLimitingTextInputFormatter(6),
            ],
            decoration: const InputDecoration(hintText: '6 chiffres'),
            validator: (v) => (v == null || v.trim().length != 6)
                ? 'Le code contient 6 chiffres'
                : null,
          ),
          const SizedBox(height: 18),

          const Text(
            'Nouveau mot de passe',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          TextFormField(
            controller: _passwordController,
            obscureText: _obscure,
            decoration: InputDecoration(
              hintText: '8 caractères minimum',
              suffixIcon: IconButton(
                icon: Icon(
                  _obscure
                      ? Icons.visibility_off_outlined
                      : Icons.visibility_outlined,
                  size: 20,
                ),
                onPressed: () => setState(() => _obscure = !_obscure),
              ),
            ),
            validator: (v) => (v == null || v.length < 8)
                ? 'Au moins 8 caractères'
                : null,
          ),
          const SizedBox(height: 18),

          const Text(
            'Confirmer le mot de passe',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),
          TextFormField(
            controller: _confirmController,
            obscureText: _obscure,
            decoration: const InputDecoration(
              hintText: 'Retapez le mot de passe',
            ),
            validator: (v) => v != _passwordController.text
                ? 'Les mots de passe ne correspondent pas'
                : null,
          ),
          const SizedBox(height: 24),

          ElevatedButton.icon(
            onPressed: (isLoading || _isResending) ? null : _submit,
            icon: isLoading
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.5,
                      color: Colors.white,
                    ),
                  )
                : const Icon(Icons.lock_reset_rounded, size: 20),
            label: const Text('Réinitialiser le mot de passe'),
          ),
          const SizedBox(height: 8),
          Center(
            child: TextButton(
              onPressed: (isLoading || _isResending) ? null : _resendCode,
              child: Text(
                _isResending ? 'Envoi en cours...' : 'Renvoyer le code',
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDoneView() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: 52,
          height: 52,
          decoration: BoxDecoration(
            color: AppColors.successBg,
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Icon(
            Icons.check_rounded,
            color: AppColors.successGreen,
            size: 26,
          ),
        ),
        const SizedBox(height: 22),
        const Text(
          'Mot de passe modifié',
          style: TextStyle(
            fontSize: 26,
            fontWeight: FontWeight.w800,
            color: AppColors.textPrimary,
          ),
        ),
        const SizedBox(height: 8),
        const Text(
          'Vous pouvez maintenant vous connecter avec votre nouveau mot de passe.',
          style: TextStyle(
            fontSize: 14,
            height: 1.45,
            color: AppColors.textSecondary,
          ),
        ),
        const SizedBox(height: 28),
        ElevatedButton.icon(
          onPressed: _backToLogin,
          icon: const Icon(Icons.login_rounded, size: 20),
          label: const Text('Retour à la connexion'),
        ),
      ],
    );
  }
}
