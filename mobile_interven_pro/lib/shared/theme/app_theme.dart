import 'package:flutter/material.dart';

class AppColors {
  // Couleurs principales (Maquettes IntervenPro)
  static const Color navyDark = Color(
    0xFF0B2545,
  ); // Fond Splash, Header Accueil & Détail
  static const Color navyLight = Color(0xFF133863); // Dégradé subtil bleu nuit
  static const Color primaryBlue = Color(
    0xFF1366D6,
  ); // Boutons principaux ("Se connecter", "Commencer")
  static const Color lightBlueBg = Color(
    0xFFEAF2FD,
  ); // Fond badges bleus & icônes

  // Fonds & Surfaces
  static const Color scaffoldBg = Color(
    0xFFF4F6F9,
  ); // Fond gris très clair des écrans
  static const Color cardWhite = Color(0xFFFFFFFF); // Cartes blanches
  static const Color inputFill = Color(0xFFF8FAFC); // Fond des champs de saisie
  static const Color borderLight = Color(0xFFE2E8F0); // Bordures fines

  // Textes
  static const Color textPrimary = Color(0xFF0F172A); // Titres foncés
  static const Color textSecondary = Color(
    0xFF64748B,
  ); // Sous-titres & labels gris
  static const Color textMuted = Color(0xFF94A3B8); // Placeholders & heures

  // Statuts & Alertes
  static const Color urgentRed = Color(0xFFDC2626); // Texte badge URGENT
  static const Color urgentBg = Color(0xFFFEE2E2); // Fond badge URGENT
  static const Color successGreen = Color(
    0xFF16A34A,
  ); // Icônes validées & Synchronisé
  static const Color successBg = Color(0xFFDCFCE7); // Fond vert clair
  static const Color warningOrange = Color(
    0xFFD97706,
  ); // Texte PLANIFIÉE / Hors ligne
  static const Color warningBg = Color(0xFFFEF3C7); // Fond badge PLANIFIÉE
}

class AppTheme {
  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      scaffoldBackgroundColor: AppColors.scaffoldBg,
      primaryColor: AppColors.primaryBlue,
      colorScheme: ColorScheme.fromSeed(
        seedColor: AppColors.primaryBlue,
        primary: AppColors.primaryBlue,
        secondary: AppColors.navyDark,
        surface: AppColors.cardWhite,
        error: AppColors.urgentRed,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: AppColors.cardWhite,
        foregroundColor: AppColors.textPrimary,
        elevation: 0,
        centerTitle: true,
        titleTextStyle: TextStyle(
          color: AppColors.textPrimary,
          fontSize: 18,
          fontWeight: FontWeight.w700,
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.primaryBlue,
          foregroundColor: Colors.white,
          minimumSize: const Size(double.infinity, 52),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          elevation: 0,
          textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.textPrimary,
          minimumSize: const Size(double.infinity, 52),
          side: const BorderSide(color: AppColors.borderLight, width: 1.5),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
          ),
          textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.inputFill,
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 16,
        ),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: AppColors.borderLight),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(color: AppColors.borderLight),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: const BorderSide(
            color: AppColors.primaryBlue,
            width: 1.5,
          ),
        ),
        hintStyle: const TextStyle(color: AppColors.textMuted, fontSize: 14),
      ),
      cardTheme: CardThemeData(
        color: AppColors.cardWhite,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: const BorderSide(color: AppColors.borderLight, width: 0.8),
        ),
      ),
    );
  }
}
