import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../providers/auth_provider.dart';
import 'reset_password_screen.dart';

class ForgotPasswordScreen extends ConsumerStatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  ConsumerState<ForgotPasswordScreen> createState() =>
      _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends ConsumerState<ForgotPasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _identifierController = TextEditingController();
  bool _isSent = false;

  @override
  void dispose() {
    _identifierController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    final success = await ref
        .read(authProvider.notifier)
        .sendPasswordReset(_identifierController.text.trim());

    if (!mounted) return;
    if (success) {
      setState(() => _isSent = true);
    } else {
      final error =
          ref.read(authProvider).error ?? 'Erreur lors de la demande.';
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(error), backgroundColor: AppColors.urgentRed),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authProvider);

    return Scaffold(
      backgroundColor: AppColors.cardWhite,
      appBar: AppBar(
        backgroundColor: AppColors.cardWhite,
        centerTitle: false,
        titleSpacing: 0,
        leading: IconButton(
          icon: const Icon(
            Icons.chevron_left_rounded,
            size: 28,
            color: AppColors.textPrimary,
          ),
          onPressed: () => Navigator.of(context).pop(),
        ),
        title: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Container(
                  width: 5,
                  height: 13,
                  decoration: BoxDecoration(
                    color: AppColors.primaryBlue,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                const SizedBox(width: 3),
                Container(
                  width: 5,
                  height: 20,
                  decoration: BoxDecoration(
                    color: AppColors.primaryBlue,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
                const SizedBox(width: 3),
                Container(
                  width: 5,
                  height: 16,
                  decoration: BoxDecoration(
                    color: const Color(0xFF60A5FA),
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ],
            ),
            const SizedBox(width: 8),
            RichText(
              text: const TextSpan(
                style: TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -0.3,
                ),
                children: [
                  TextSpan(
                    text: 'Interven',
                    style: TextStyle(color: AppColors.navyDark),
                  ),
                  TextSpan(
                    text: 'Pro',
                    style: TextStyle(color: AppColors.primaryBlue),
                  ),
                ],
              ),
            ),
          ],
        ),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(1),
          child: Container(height: 1, color: AppColors.borderLight),
        ),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(24, 32, 24, 24),
        child: _isSent ? _buildSentView() : _buildFormView(authState.isLoading),
      ),
    );
  }

  /// Maquette 1 : Formulaire "Mot de passe oublié ?"
  Widget _buildFormView(bool isLoading) {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Carré bleu clair avec cadenas aligné à gauche
          Container(
            width: 52,
            height: 52,
            decoration: BoxDecoration(
              color: AppColors.lightBlueBg,
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Icon(
              Icons.lock_outline_rounded,
              color: AppColors.primaryBlue,
              size: 24,
            ),
          ),
          const SizedBox(height: 22),

          const Text(
            'Mot de passe oublié ?',
            style: TextStyle(
              fontSize: 26,
              fontWeight: FontWeight.w800,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),

          const Text(
            'Saisissez votre identifiant (téléphone ou e-mail) pour recevoir un code de réinitialisation par e-mail.',
            style: TextStyle(
              fontSize: 14,
              height: 1.45,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 28),

          const Text(
            'Identifiant ou e-mail',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 8),

          TextFormField(
            controller: _identifierController,
            keyboardType: TextInputType.text,
            decoration: const InputDecoration(
              hintText: 'Ex. 90123456 ou nom@exemple.com',
            ),
            validator: (value) {
              if (value == null || value.trim().isEmpty) {
                return 'Veuillez saisir votre identifiant ou votre e-mail';
              }
              return null;
            },
          ),
          const SizedBox(height: 12),

          const Text(
            'Votre compte n’a pas d’e-mail ? Demandez à votre gérant de réinitialiser votre mot de passe : il vous remettra un mot de passe temporaire.',
            style: TextStyle(
              fontSize: 12.5,
              height: 1.4,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 22),

          ElevatedButton.icon(
            onPressed: isLoading ? null : _submit,
            icon: isLoading
                ? const SizedBox(
                    width: 20,
                    height: 20,
                    child: CircularProgressIndicator(
                      strokeWidth: 2.5,
                      color: Colors.white,
                    ),
                  )
                : const Icon(Icons.send_outlined, size: 18),
            label: const Text('Demander la réinitialisation'),
          ),
        ],
      ),
    );
  }

  /// Maquette 2 : Écran de confirmation "Demande envoyée"
  Widget _buildSentView() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Carré bleu clair avec coche bleue aligné à gauche
        Container(
          width: 52,
          height: 52,
          decoration: BoxDecoration(
            color: AppColors.lightBlueBg,
            borderRadius: BorderRadius.circular(14),
          ),
          child: const Icon(
            Icons.check_rounded,
            color: AppColors.primaryBlue,
            size: 26,
          ),
        ),
        const SizedBox(height: 22),

        const Text(
          'Demande envoyée',
          style: TextStyle(
            fontSize: 26,
            fontWeight: FontWeight.w800,
            color: AppColors.textPrimary,
          ),
        ),
        const SizedBox(height: 8),

        const Text(
          'Un code de réinitialisation vient de vous être envoyé par e-mail (valable 15 minutes). Vérifiez votre boîte de réception, et vos courriers indésirables.\n\nRien reçu ? Si votre compte n’a pas d’e-mail, demandez à votre gérant de réinitialiser votre mot de passe.',
          style: TextStyle(
            fontSize: 14,
            height: 1.45,
            color: AppColors.textSecondary,
          ),
        ),
        const SizedBox(height: 28),

        ElevatedButton.icon(
          onPressed: () => Navigator.of(context).push(
            MaterialPageRoute(
              builder: (_) => ResetPasswordScreen(
                identifier: _identifierController.text.trim(),
              ),
            ),
          ),
          icon: const Icon(Icons.pin_outlined, size: 20),
          label: const Text('Saisir le code reçu'),
        ),
        const SizedBox(height: 10),
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Retour à la connexion'),
        ),
      ],
    );
  }
}
