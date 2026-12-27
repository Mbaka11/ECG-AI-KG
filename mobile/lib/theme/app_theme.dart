import 'package:flutter/material.dart';

import 'tokens.dart';

/// Hand-written scheme: no seed colour, so no Material tint appears that we did not choose.
const _scheme = ColorScheme(
  brightness: Brightness.light,
  primary: Tokens.ink,
  onPrimary: Colors.white,
  primaryContainer: Tokens.band,
  onPrimaryContainer: Tokens.ink,
  secondary: Tokens.reading,
  onSecondary: Colors.white,
  secondaryContainer: Tokens.readingSoft,
  onSecondaryContainer: Tokens.ink,
  tertiary: Tokens.reading,
  onTertiary: Colors.white,
  error: Tokens.caution,
  onError: Colors.white,
  surface: Tokens.page,
  onSurface: Tokens.ink,
  onSurfaceVariant: Tokens.inkMuted,
  surfaceContainerLowest: Tokens.page,
  surfaceContainerLow: Tokens.page,
  surfaceContainer: Tokens.page,
  surfaceContainerHigh: Tokens.band,
  surfaceContainerHighest: Tokens.band,
  outline: Tokens.control,
  outlineVariant: Tokens.outline,
  inverseSurface: Tokens.ink,
  onInverseSurface: Colors.white,
);

ThemeData buildTheme() {
  final base = ThemeData(useMaterial3: true, colorScheme: _scheme, fontFamily: AppType.family);
  final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(Tokens.radius));
  const buttonPadding = EdgeInsets.symmetric(horizontal: Tokens.s4, vertical: Tokens.s3);
  return base.copyWith(
    scaffoldBackgroundColor: Tokens.page,
    // Keyboard focus has to be seen on white and on ink. Touch never shows it.
    focusColor: Tokens.control.withValues(alpha: 0.4),
    textTheme: base.textTheme
        .apply(bodyColor: Tokens.ink, displayColor: Tokens.ink)
        .copyWith(
          headlineSmall: AppType.title,
          titleLarge: AppType.heading,
          titleMedium: AppType.strong,
          bodyLarge: AppType.body,
          bodyMedium: AppType.body,
          bodySmall: AppType.small,
        ),
    dividerTheme: const DividerThemeData(color: Tokens.outline, space: 1, thickness: 1),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(Tokens.touch),
        padding: buttonPadding,
        textStyle: AppType.button,
        backgroundColor: Tokens.ink,
        foregroundColor: Colors.white,
        disabledBackgroundColor: Tokens.disabled,
        disabledForegroundColor: Tokens.inkMuted,
        shape: shape,
      ).copyWith(
        side: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.focused)
            ? const BorderSide(color: Tokens.control, width: 4, strokeAlign: BorderSide.strokeAlignOutside)
            : null),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(Tokens.touch),
        padding: buttonPadding,
        textStyle: AppType.button,
        backgroundColor: Tokens.page,
        foregroundColor: Tokens.ink,
        shape: shape,
      ).copyWith(
        side: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.focused)
            ? const BorderSide(color: Tokens.ink, width: 3)
            : const BorderSide(color: Tokens.control, width: 1.5)),
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        minimumSize: const Size(Tokens.touchMin, Tokens.touchMin),
        foregroundColor: Tokens.ink,
        padding: const EdgeInsets.symmetric(horizontal: Tokens.s2),
        textStyle: AppType.strong.copyWith(decoration: TextDecoration.underline),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 72,
      backgroundColor: Tokens.page,
      surfaceTintColor: Colors.transparent,
      indicatorColor: Tokens.ink,
      indicatorShape: shape,
      iconTheme: WidgetStateProperty.resolveWith((s) =>
          IconThemeData(color: s.contains(WidgetState.selected) ? Colors.white : Tokens.inkMuted)),
      labelTextStyle: WidgetStateProperty.resolveWith((s) => AppType.print.copyWith(
          fontSize: 14, color: s.contains(WidgetState.selected) ? Tokens.ink : Tokens.inkMuted)),
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: Tokens.ink,
      contentTextStyle: AppType.body.copyWith(color: Colors.white),
      shape: shape,
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Tokens.page,
      surfaceTintColor: Colors.transparent,
      constraints: BoxConstraints(maxWidth: Tokens.maxContent),
      shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(top: Radius.circular(Tokens.radius))),
    ),
  );
}
