import 'package:flutter/material.dart';

import '../../../../core/icons/app_icon.dart';
import '../../../../core/icons/app_icon_widget.dart';
import '../../domain/roster_views.dart';

/// Stitch design system tokens for the Shift Roster module (portrait 360–412px, light theme).
abstract final class RColors {
  static const canvas = Color(0xFFF6F6F8);
  static const surface = Color(0xFFFFFFFF);
  static const surfaceDim = Color(0xFFF8FAFC);
  static const surfaceContainer = Color(0xFFF1F5F9);
  static const primary = Color(0xFF2563EB);
  static const primarySoft = Color(0xFFEFF6FF);
  static const textPrimary = Color(0xFF0F172A);
  static const textSecondary = Color(0xFF475569);
  static const textMuted = Color(0xFF94A3B8);
  static const border = Color(0xFFE2E8F0);
  static const borderSubtle = Color(0xFFF1F5F9);

  // Entry & shift badge palettes
  static const morningBg = Color(0xFFFEF3C7);
  static const morningFg = Color(0xFF92400E);
  static const eveningBg = Color(0xFFE0E7FF);
  static const eveningFg = Color(0xFF3730A3);
  static const nightBg = Color(0xFFEDE9FE);
  static const nightFg = Color(0xFF5B21B6);
  static const weekOffBg = Color(0xFFF1F5F9);
  static const weekOffFg = Color(0xFF475569);
  static const holidayBg = Color(0xFFCCFBF1);
  static const holidayFg = Color(0xFF0F766E);

  // Status badge palettes
  static const draftBg = Color(0xFFFFFBEB);
  static const draftFg = Color(0xFFB45309);
  static const draftBorder = Color(0xFFF59E0B);
  static const liveBg = Color(0xFFDCFCE7);
  static const liveFg = Color(0xFF15803D);
  static const understaffedBg = Color(0xFFFEE2E2);
  static const understaffedFg = Color(0xFFB91C1C);
  static const swapBg = Color(0xFFEFF6FF);
  static const swapFg = Color(0xFF1D4ED8);
}

const tabularStyle = TextStyle(fontFeatures: [FontFeature.tabularFigures()]);

const _weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _monthsShort = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const _monthsFull = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

/// Formats `"2026-12-21"` as `"Mon 21 Dec"`.
String formatRosterDay(String iso) {
  final d = DateTime.tryParse('${iso}T00:00:00Z');
  if (d == null) return iso;
  return '${_weekdays[d.weekday - 1]} ${d.day} ${_monthsShort[d.month - 1]}';
}

/// Formats a Mon–Sun week starting at [mondayIso] as `"21–27 Dec 2026"` (or `"28 Dec–3 Jan 2027"`).
String formatRosterWeekRange(String mondayIso) {
  final start = DateTime.tryParse('${mondayIso}T00:00:00Z');
  if (start == null) return mondayIso;
  final end = start.add(const Duration(days: 6));
  if (start.year == end.year && start.month == end.month) {
    return '${start.day}–${end.day} ${_monthsShort[end.month - 1]} ${end.year}';
  }
  if (start.year == end.year) {
    return '${start.day} ${_monthsShort[start.month - 1]}–${end.day} ${_monthsShort[end.month - 1]} ${end.year}';
  }
  return '${start.day} ${_monthsShort[start.month - 1]} ${start.year}–${end.day} ${_monthsShort[end.month - 1]} ${end.year}';
}

String formatRosterMonthYear(int year, int month) => '${_monthsFull[month - 1]} $year';

String isoDate(DateTime d) => '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

enum RosterEntryKind { shift, weekOff, holidayDuty }

enum RosterVisibility { everyone, onlyRostered, onlyDrafts }

class RosterFilterState {
  const RosterFilterState({
    this.query = '',
    this.branchId = '',
    this.departmentId = '',
    this.shiftIds = const {},
    this.visibility = RosterVisibility.everyone,
  });

  final String query;
  final String branchId;
  final String departmentId;
  final Set<String> shiftIds;
  final RosterVisibility visibility;

  int get activeCount {
    var count = 0;
    if (query.trim().isNotEmpty) count++;
    if (branchId.isNotEmpty) count++;
    if (departmentId.isNotEmpty) count++;
    if (shiftIds.isNotEmpty) count++;
    if (visibility != RosterVisibility.everyone) count++;
    return count;
  }

  bool get isActive => activeCount > 0;

  RosterFilterState copyWith({
    String? query,
    String? branchId,
    String? departmentId,
    Set<String>? shiftIds,
    RosterVisibility? visibility,
  }) =>
      RosterFilterState(
        query: query ?? this.query,
        branchId: branchId ?? this.branchId,
        departmentId: departmentId ?? this.departmentId,
        shiftIds: shiftIds ?? this.shiftIds,
        visibility: visibility ?? this.visibility,
      );
}

class ShiftVisual {
  const ShiftVisual({required this.bg, required this.fg, required this.isNight});
  final Color bg;
  final Color fg;
  final bool isNight;
}

ShiftVisual visualForShift(RosterShift? shift) {
  if (shift == null) return const ShiftVisual(bg: RColors.weekOffBg, fg: RColors.weekOffFg, isNight: false);
  final lower = shift.name.toLowerCase();
  if (shift.isNight || lower.contains('night')) {
    return const ShiftVisual(bg: RColors.nightBg, fg: RColors.nightFg, isNight: true);
  }
  if (lower.contains('evening') || lower.contains('afternoon') || lower.contains('second')) {
    return const ShiftVisual(bg: RColors.eveningBg, fg: RColors.eveningFg, isNight: false);
  }
  if (lower.contains('morning') || lower.contains('general') || lower.contains('day') || lower.contains('first')) {
    return const ShiftVisual(bg: RColors.morningBg, fg: RColors.morningFg, isNight: false);
  }
  const palette = [
    ShiftVisual(bg: RColors.morningBg, fg: RColors.morningFg, isNight: false),
    ShiftVisual(bg: RColors.eveningBg, fg: RColors.eveningFg, isNight: false),
    ShiftVisual(bg: RColors.nightBg, fg: RColors.nightFg, isNight: false),
  ];
  return palette[shift.toneIndex(palette.length)];
}

/// Color-coded chip for a shift (`Morning 06:00–14:00`), `Week off`, or `Holiday duty`.
class RosterShiftBadge extends StatelessWidget {
  const RosterShiftBadge({
    super.key,
    this.shift,
    this.isWeekOff = false,
    this.isHolidayWorking = false,
    this.compact = false,
  });

  final RosterShift? shift;
  final bool isWeekOff;
  final bool isHolidayWorking;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final Color bg;
    final Color fg;
    final String label;
    final bool showMoon;
    if (isWeekOff) {
      bg = RColors.weekOffBg;
      fg = RColors.weekOffFg;
      label = 'Week off';
      showMoon = false;
    } else if (isHolidayWorking && shift == null) {
      bg = RColors.holidayBg;
      fg = RColors.holidayFg;
      label = 'Holiday duty';
      showMoon = false;
    } else {
      final v = visualForShift(shift);
      bg = isHolidayWorking ? RColors.holidayBg : v.bg;
      fg = isHolidayWorking ? RColors.holidayFg : v.fg;
      label = shift == null ? 'Not rostered' : (compact ? shift!.name : shift!.fullName);
      showMoon = v.isNight && !isHolidayWorking;
    }
    return Container(
      padding: EdgeInsets.symmetric(horizontal: compact ? 8 : 10, vertical: compact ? 3 : 5),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(8)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        if (showMoon) ...[
          AppIconView(AppIcon.nightShift, size: AppIconSize.xs, color: fg),
          const SizedBox(width: 4),
        ],
        Flexible(
          child: Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: fg, fontFeatures: const [FontFeature.tabularFigures()]),
          ),
        ),
      ]),
    );
  }
}

enum RosterChipKind { draft, live, understaffed, swapPending, holidayDuty }

class RosterStatusBadge extends StatelessWidget {
  const RosterStatusBadge({super.key, required this.kind, this.label});
  final RosterChipKind kind;
  final String? label;

  @override
  Widget build(BuildContext context) {
    final (bg, fg, border, text) = switch (kind) {
      RosterChipKind.draft => (RColors.draftBg, RColors.draftFg, RColors.draftBorder, label ?? 'Draft'),
      RosterChipKind.live => (RColors.liveBg, RColors.liveFg, null, label ?? 'Live'),
      RosterChipKind.understaffed => (RColors.understaffedBg, RColors.understaffedFg, null, label ?? 'Understaffed'),
      RosterChipKind.swapPending => (RColors.swapBg, RColors.swapFg, null, label ?? 'Swap pending'),
      RosterChipKind.holidayDuty => (RColors.holidayBg, RColors.holidayFg, null, label ?? 'Holiday duty'),
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: bg,
        borderRadius: BorderRadius.circular(999),
        border: border == null ? null : Border.all(color: border),
      ),
      child: Text(
        text,
        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: fg, fontFeatures: const [FontFeature.tabularFigures()]),
      ),
    );
  }
}

/// Flat white rounded-xl (12px) card with 1px `#e2e8f0` border.
class RosterCard extends StatelessWidget {
  const RosterCard({super.key, required this.child, this.padding = const EdgeInsets.all(14), this.onTap});
  final Widget child;
  final EdgeInsetsGeometry padding;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => Material(
        color: RColors.surface,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12), side: const BorderSide(color: RColors.border)),
        clipBehavior: Clip.antiAlias,
        child: onTap == null
            ? Padding(padding: padding, child: child)
            : InkWell(
                onTap: onTap,
                child: Padding(padding: padding, child: child),
              ),
      );
}
