/// A tiny declarative form engine: a [FormSpec] lists [FieldSpec]s; [SpecForm] renders them and the
/// helpers here convert between the wire JSON and the form's working values, validate, and build
/// payloads. Used by the onboarding wizard and every create/edit form in the app, so adding a field
/// is one line in a spec, not a widget.
library;

enum FieldKind {
  text,
  multiline,
  date,
  time,

  /// A wall-clock `YYYY-MM-DDTHH:mm`, interpreted by the caller in the company zone.
  dateTime,
  select,

  /// Options supplied at runtime (`choices[choiceKey]` on the form) — stores the option's value.
  choice,

  /// Several runtime options at once — stores a list of values.
  multiChoice,

  /// A repeating list of sub-forms ([FieldSpec.rowSpec]) — bands, breaks, rate rows, …
  rows,
  toggle,
  integer,
  decimal,
  money,
  pan,
  aadhaar,
  upper,
  email,

  /// A phone number: the phone keypad and autofill (audit MOB-UX-025).
  phone,

  /// An Indian PIN code: six digits on the number pad.
  pincode,
  hidden,

  /// Not an input: a heading that starts a collapsible group of the fields that follow it, up to
  /// the next section. [FieldSpec.label] is the title and [FieldSpec.hint] a one-line summary. It
  /// carries no value, is never sent, and a form without any section renders exactly as before.
  section,
}

class FieldSpec {
  const FieldSpec(
    this.key,
    this.label, {
    this.kind = FieldKind.text,
    this.required = false,
    this.options = const [],
    this.optionLabels = const {},
    this.choiceKey,
    this.showWhen,
    this.hint,
    this.exactLength,
    this.readOnlyOnEdit = false,
    this.editOnly = false,
    this.rowSpec,
    this.rowNoun = 'row',
    this.orderKey,
    this.orderStart = 0,
    this.intValue = false,
    this.dependsOn,
    this.countryKey,
    this.choiceMap = const {},
  });

  /// Wire key in the JSON (e.g. `pan_number_enc`).
  final String key;
  final String label;
  final FieldKind kind;
  final bool required;

  /// Allowed values for [FieldKind.select]; shown via [optionLabels] when present.
  final List<String> options;
  final Map<String, String> optionLabels;

  /// Key into the runtime `choices` map for [FieldKind.choice].
  final String? choiceKey;

  /// Only shown (and sent) when this toggle key in the same row is true (or false when `!`-prefixed).
  final String? showWhen;
  final String? hint;

  /// For [FieldKind.upper] codes (e.g. a 3-letter currency).
  final int? exactLength;

  /// Create-only field (e.g. a code that can't change once set).
  final bool readOnlyOnEdit;

  /// Shown only when editing an existing record (e.g. the active flag).
  final bool editOnly;

  /// The sub-form of each entry of a [FieldKind.rows] field.
  final FormSpec? rowSpec;
  final String rowNoun;

  /// For [FieldKind.rows]: a key in each row that is set to the row's position on save
  /// (`sort_order`, `sequence`), so the user orders rows by arranging them, not by typing numbers.
  final String? orderKey;
  final int orderStart;

  /// For [FieldKind.select]: the options are integers on the wire (weekday 0–6).
  final bool intValue;

  /// For a [FieldKind.choice] whose options depend on another field: the options come from
  /// `choiceMap[values[dependsOn]]` (a choice source key) instead of a fixed [choiceKey].
  final String? dependsOn;

  /// For a [FieldKind.pincode]: the field holding the address's country. With it, only an Indian
  /// address needs a six-digit PIN code ([indianPincodeOnly]); without it, every value does.
  final String? countryKey;
  final Map<String, String> choiceMap;
}

typedef RowValidator = Map<String, String> Function(Map<String, dynamic> values);

class FormSpec {
  const FormSpec({
    required this.name,
    required this.label,
    required this.fields,
    this.description = '',
    this.repeatable = false,
    this.itemNoun = 'entry',
    this.defaults = const {},
    this.extraValidate,
  });

  /// Wire section name / form id.
  final String name;
  final String label;
  final String description;
  final List<FieldSpec> fields;

  /// Stored as `{"items": [ {...}, ... ]}` instead of a flat object (onboarding sections).
  final bool repeatable;
  final String itemNoun;
  final Map<String, dynamic> defaults;

  /// Cross-field rules a per-field spec can't express.
  final RowValidator? extraValidate;
}

/// A runtime option for [FieldKind.choice].
typedef Choice = ({String value, String label});

// ---- wire <-> form-string conversion ----------------------------------------------------------

final _panPattern = RegExp(r'^[A-Z]{5}[0-9]{4}[A-Z]$');
final _aadhaarPattern = RegExp(r'^[0-9]{12}$');
final _emailPattern = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
final _phonePattern = RegExp(r'^\+?[0-9 ()-]{7,20}$');
final _pincodePattern = RegExp(r'^[1-9][0-9]{5}$');
final _dateTimePattern = RegExp(r'^\d{4}-\d{2}-\d{2}T([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$');
final _timePattern = RegExp(r'^([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?$');

/// The API's own rule for an address in any country (`Pincode` in `employee/schemas.py`).
final _postcodePattern = RegExp(r'^[A-Za-z0-9][A-Za-z0-9 -]{1,8}[A-Za-z0-9]$');

/// Whether the PIN code field [f] accepts only an Indian PIN code. A country left blank accepts any
/// postcode, so an older record without one can still be saved.
bool indianPincodeOnly(FieldSpec f, Map<String, dynamic> values) =>
    f.countryKey == null || (values[f.countryKey] as String? ?? '').trim().toUpperCase() == 'IN';

/// Whether [f] applies given the other values. (`editOnly` is the form's concern, not this one's.)
bool fieldVisible(FieldSpec f, Map<String, dynamic> values) {
  final cond = f.showWhen;
  if (cond == null) return true;
  // Several conditions joined with `&&` must all hold.
  return cond.split('&&').every((part) => _conditionHolds(part.trim(), values));
}

bool _conditionHolds(String cond, Map<String, dynamic> values) {
  // `key=VALUE` / `key!=VALUE` compare another field's value; `key` / `!key` test a toggle.
  final neq = cond.indexOf('!=');
  if (neq > 0) return '${values[cond.substring(0, neq)] ?? ''}' != cond.substring(neq + 2);
  final eq = cond.indexOf('=');
  if (eq > 0) return '${values[cond.substring(0, eq)] ?? ''}' == cond.substring(eq + 1);
  if (cond.startsWith('!')) return values[cond.substring(1)] != true;
  return values[cond] == true;
}

/// Wire JSON value -> the form's working value (strings for text-like, bool for toggles).
dynamic toFormValue(FieldSpec f, dynamic wire) {
  switch (f.kind) {
    case FieldKind.toggle:
      return wire == true;
    case FieldKind.money:
      return wire is num ? (wire / 100).toString().replaceAll(RegExp(r'\.0$'), '') : '';
    case FieldKind.multiChoice:
      return wire is List ? [for (final v in wire) v.toString()] : <String>[];
    case FieldKind.rows:
      return [
        for (final r in (wire is List ? wire : const []))
          if (r is Map) rowFromWire(f.rowSpec!, Map<String, dynamic>.from(r)),
      ];
    case FieldKind.hidden:
      return wire;
    default:
      return wire == null ? '' : wire.toString();
  }
}

/// Form working value -> wire JSON value.
dynamic toWireValue(FieldSpec f, dynamic form) {
  switch (f.kind) {
    case FieldKind.toggle:
      return form == true;
    case FieldKind.hidden:
      return form;
    case FieldKind.multiChoice:
      final picked = form is List ? form : const [];
      return f.intValue ? [for (final v in picked) int.parse(v.toString())] : [for (final v in picked) v.toString()];
    case FieldKind.rows:
      final rows = form is List ? form : const [];
      return [
        for (var i = 0; i < rows.length; i++)
          {
            ...rowToPayload(f.rowSpec!, Map<String, dynamic>.from(rows[i] as Map)),
            if (f.orderKey != null) f.orderKey!: f.orderStart + i,
          },
      ];
    case FieldKind.integer:
      final s = (form ?? '').toString().trim();
      return s.isEmpty ? null : num.tryParse(s)?.truncate();
    case FieldKind.decimal:
      final s = (form ?? '').toString().trim();
      return s.isEmpty ? null : num.tryParse(s);
    case FieldKind.money:
      final s = (form ?? '').toString().trim();
      final n = s.isEmpty ? null : num.tryParse(s);
      return n == null ? null : (n * 100).round();
    case FieldKind.select:
      final s = (form ?? '').toString().trim();
      if (s.isEmpty) return null;
      return f.intValue ? int.tryParse(s) : s;
    case FieldKind.pan:
    case FieldKind.upper:
      final s = (form ?? '').toString().trim().toUpperCase();
      return s.isEmpty ? null : s;
    case FieldKind.aadhaar:
      final s = (form ?? '').toString().replaceAll(RegExp(r'\s+'), '');
      return s.isEmpty ? null : s;
    default:
      final s = (form ?? '').toString().trim();
      return s.isEmpty ? null : s;
  }
}

/// Form values -> wire payload (fields hidden by their condition are sent as null/false).
Map<String, dynamic> rowToPayload(FormSpec spec, Map<String, dynamic> values) {
  return {
    for (final f in spec.fields)
      if (f.kind != FieldKind.section)
        f.key: fieldVisible(f, values) ? toWireValue(f, values[f.key]) : (f.kind == FieldKind.toggle ? false : null),
  };
}

Map<String, dynamic> rowFromWire(FormSpec spec, Map<String, dynamic> wire) {
  return {
    for (final f in spec.fields)
      if (f.kind != FieldKind.section) f.key: toFormValue(f, wire.containsKey(f.key) ? wire[f.key] : spec.defaults[f.key]),
  };
}

/// Only the keys whose value differs from [original] (a wire JSON map) — for PATCH.
Map<String, dynamic> changedOnly(Map<String, dynamic> original, Map<String, dynamic> payload) {
  return {
    for (final e in payload.entries)
      if (!_sameWire(original[e.key], e.value)) e.key: e.value,
  };
}

bool _sameWire(dynamic a, dynamic b) {
  if (a is Map && b is Map) {
    if (a.length != b.length) return false;
    for (final e in b.entries) {
      if (!a.containsKey(e.key) || !_sameWire(a[e.key], e.value)) return false;
    }
    return true;
  }
  if (a is List && b is List && b.isNotEmpty && b.first is Map) {
    // Rows: equal when each new row's keys match the stored row's (the stored row also carries
    // ids and server-managed fields the form doesn't edit).
    if (a.length != b.length) return false;
    for (var i = 0; i < b.length; i++) {
      if (a[i] is! Map) return false;
      for (final e in (b[i] as Map).entries) {
        if (!_sameWire((a[i] as Map)[e.key], e.value)) return false;
      }
    }
    return true;
  }
  if (a is List && b is List) {
    final x = a.map((e) => e.toString()).toSet();
    final y = b.map((e) => e.toString()).toSet();
    return x.length == y.length && x.containsAll(y);
  }
  if (a is num && b is num) return a == b;
  if (a is String && b is num) return num.tryParse(a) == b;
  if (a is num && b is String) return a == num.tryParse(b);
  return a == b;
}

/// Per-field validation for one row/form. Returns `{fieldKey: message}`.
Map<String, String> validateRow(FormSpec spec, Map<String, dynamic> values) {
  final errors = <String, String>{};
  for (final f in spec.fields) {
    if (f.kind == FieldKind.section || !fieldVisible(f, values)) continue;
    final raw = values[f.key];
    final text = raw is String ? raw.trim() : '';
    if (f.kind == FieldKind.rows) {
      final rows = (raw is List ? raw : const []).cast<Map<String, dynamic>>();
      if (f.required && rows.isEmpty) errors[f.key] = 'Add at least one ${f.rowNoun}.';
      for (var i = 0; i < rows.length; i++) {
        for (final e in validateRow(f.rowSpec!, rows[i]).entries) {
          errors['${f.key}.$i.${e.key}'] = e.value;
        }
      }
      continue;
    }
    if (f.kind == FieldKind.multiChoice) {
      if (f.required && (raw is! List || raw.isEmpty)) errors[f.key] = 'Choose at least one ${f.label.toLowerCase()}.';
      continue;
    }
    if (f.required && f.kind != FieldKind.toggle && text.isEmpty) {
      // A question label ("What needs correcting?") reads badly as "… is required".
      errors[f.key] = f.label.endsWith('?') ? 'Choose an option.' : '${f.label} is required.';
      continue;
    }
    if (text.isEmpty) continue;
    switch (f.kind) {
      case FieldKind.pan:
        if (!_panPattern.hasMatch(text.toUpperCase())) errors[f.key] = 'Enter a valid 10-character PAN (e.g. ABCDE1234F).';
      case FieldKind.aadhaar:
        if (!_aadhaarPattern.hasMatch(text.replaceAll(RegExp(r'\s+'), ''))) errors[f.key] = 'Enter a valid 12-digit Aadhaar number.';
      case FieldKind.email:
        if (!_emailPattern.hasMatch(text)) errors[f.key] = 'Enter a valid email address.';
      case FieldKind.phone:
        final digits = text.replaceAll(RegExp(r'[^0-9]'), '').length;
        if (!_phonePattern.hasMatch(text) || digits < 7 || digits > 15) errors[f.key] = 'Enter a valid phone number.';
      case FieldKind.pincode:
        if (indianPincodeOnly(f, values)) {
          if (!_pincodePattern.hasMatch(text)) errors[f.key] = 'Enter a 6-digit PIN code.';
        } else if (!_postcodePattern.hasMatch(text)) {
          errors[f.key] = 'Enter a valid postcode.';
        }
      case FieldKind.time:
        if (!_timePattern.hasMatch(text)) errors[f.key] = 'Use HH:MM (24-hour).';
      case FieldKind.dateTime:
        if (!_dateTimePattern.hasMatch(text)) errors[f.key] = 'Pick a date and time.';
      case FieldKind.date:
        if (DateTime.tryParse(text) == null) errors[f.key] = 'Enter a valid date (YYYY-MM-DD).';
      case FieldKind.money:
        final n = num.tryParse(text);
        if (n == null || n < 0) errors[f.key] = 'Enter a valid amount.';
      case FieldKind.integer || FieldKind.decimal:
        if (num.tryParse(text) == null) errors[f.key] = 'Enter a valid number.';
      case FieldKind.upper:
        if (f.exactLength != null && text.length != f.exactLength) errors[f.key] = 'Enter ${f.exactLength} characters.';
      default:
        break;
    }
  }
  errors.addAll(spec.extraValidate?.call(values) ?? const {});
  return errors;
}

/// `FIRST_IN_LAST_OUT` -> `First in last out`, `ABSENT` -> `Absent`. Only touches SHOUTY_SNAKE
/// values; anything else is shown as-is.
String prettyEnum(String value) {
  if (!RegExp(r'^[A-Z][A-Z0-9_]*$').hasMatch(value)) return value;
  final spaced = value.toLowerCase().replaceAll('_', ' ');
  return '${spaced[0].toUpperCase()}${spaced.substring(1)}';
}

/// Every choice-source key a form needs loaded — fixed keys, the options of dependent choices,
/// and those of nested rows.
List<String> choiceSourcesOf(FormSpec spec) {
  final keys = <String>{};
  void walk(FormSpec s) {
    for (final f in s.fields) {
      if (f.kind == FieldKind.choice || f.kind == FieldKind.multiChoice) {
        if (f.choiceKey != null) keys.add(f.choiceKey!);
        keys.addAll(f.choiceMap.values);
      }
      if (f.rowSpec != null) walk(f.rowSpec!);
    }
  }

  walk(spec);
  return keys.toList();
}
