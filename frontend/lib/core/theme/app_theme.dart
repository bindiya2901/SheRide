import 'package:flutter/material.dart';

class AppTheme {
  // SheRide Modern Women-Centric Luxe Palette
  static const Color primaryRose = Color(0xFFE91E63);       // Vibrant Fuchsia/Rose
  static const Color primaryDark = Color(0xFFC2185B);       // Deep Raspberry
  static const Color primaryLight = Color(0xFFFCE4EC);      // Soft Blush
  static const Color primaryAccent = Color(0xFFFF4081);     // Bright Neon Rose

  static const Color secondaryPlum = Color(0xFF4A154B);     // Rich Midnight Plum
  static const Color royalViolet = Color(0xFF7B1FA2);       // Royal Violet

  static const Color safetyTeal = Color(0xFF00BFA5);        // Verified Safety Emerald
  static const Color safetyTealLight = Color(0xFFE0F2F1);   // Light Mint
  static const Color alertRed = Color(0xFFE53935);          // Vivid Urgent Red
  static const Color alertRedLight = Color(0xFFFFEBEE);     // Soft Coral
  static const Color warningAmber = Color(0xFFFF9800);      // Warm Amber

  static const Color surfaceWhite = Color(0xFFFFFFFF);
  static const Color backgroundLight = Color(0xFFF9F7FA);   // Ultra soft rose-tinted neutral
  static const Color cardBorder = Color(0xFFF0E5ED);
  static const Color textDark = Color(0xFF1F1224);          // Deep Midnight
  static const Color textMuted = Color(0xFF756877);         // Warm muted slate

  // Backward compatibility aliases
  static const Color accentTeal = safetyTeal;
  static const Color safetyAlertRed = alertRed;
  static const Color secondaryViolet = royalViolet;
  static const Color primaryPink = primaryRose;
  static const Color surfaceLightPink = primaryLight;

  static ThemeData get lightTheme {
    return ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.light(
        primary: primaryRose,
        primaryContainer: primaryLight,
        secondary: secondaryPlum,
        tertiary: safetyTeal,
        error: alertRed,
        surface: surfaceWhite,
        surfaceContainerHighest: backgroundLight,
        onPrimary: Colors.white,
        onSecondary: Colors.white,
        onSurface: textDark,
      ),
      scaffoldBackgroundColor: backgroundLight,
      fontFamily: 'Roboto',
      appBarTheme: const AppBarTheme(
        backgroundColor: surfaceWhite,
        foregroundColor: textDark,
        elevation: 0,
        centerTitle: false,
        iconTheme: IconThemeData(color: primaryRose),
        titleTextStyle: TextStyle(
          color: textDark,
          fontSize: 20,
          fontWeight: FontWeight.bold,
          letterSpacing: -0.3,
        ),
      ),
      cardTheme: CardThemeData(
        color: surfaceWhite,
        elevation: 1.5,
        shadowColor: primaryRose.withValues(alpha: 0.08),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: cardBorder, width: 1.2),
        ),
        margin: const EdgeInsets.symmetric(vertical: 6, horizontal: 16),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: primaryRose,
          foregroundColor: Colors.white,
          elevation: 2,
          shadowColor: primaryRose.withValues(alpha: 0.35),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
          textStyle: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
            letterSpacing: 0.3,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: primaryRose,
          side: const BorderSide(color: primaryRose, width: 1.8),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(16),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 14),
          textStyle: const TextStyle(
            fontSize: 15,
            fontWeight: FontWeight.bold,
          ),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: cardBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: cardBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: primaryRose, width: 2),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(16),
          borderSide: const BorderSide(color: alertRed),
        ),
        labelStyle: const TextStyle(color: textMuted),
      ),
      floatingActionButtonTheme: const FloatingActionButtonThemeData(
        backgroundColor: primaryRose,
        foregroundColor: Colors.white,
        elevation: 4,
      ),
    );
  }
}
