import 'dart:math' as math;

const personalQuestionMaxCharacters = 600;

enum FilterDecision { allowed, risk, held }

/// Three trained heads over the verified E5 embedding. Syntax and risk rules
/// can only deny; neither a familiar word nor a catalog ID can grant admission.
class PersonalFilter {
  final _Head _general, _allow, _risk;
  final double _allowMin, _riskMax, _generalMin;
  final List<RegExp> _riskPatterns, _holdPatterns;
  final RegExp _ruIntent, _ruBareIntent, _enIntent;
  final RegExp _ruCourtesy, _enCourtesy;
  final int _maxCharacters;

  PersonalFilter._(
    this._general,
    this._allow,
    this._risk,
    this._allowMin,
    this._riskMax,
    this._generalMin,
    this._riskPatterns,
    this._holdPatterns,
    this._ruIntent,
    this._ruBareIntent,
    this._enIntent,
    this._ruCourtesy,
    this._enCourtesy,
    this._maxCharacters,
  );

  factory PersonalFilter.fromJson(Map<String, dynamic> data) {
    if (data['version'] != 'personal-e5-v6' ||
        data['public_release_enabled'] != false ||
        data['encoder_revision'] !=
            '614241f622f53c4eeff9890bdc4f31cfecc418b3' ||
        data['embedding_dimensions'] != 384 ||
        data['encoder_finetuned'] != false) {
      throw const FormatException('Incompatible personal filter');
    }
    final heads = data['heads'] as Map;
    final thresholds = data['thresholds'] as Map;
    final policy = data['policy'] as Map;
    final allowMin = _number(thresholds['allow_min']);
    final riskMax = _number(thresholds['risk_max']);
    final generalMin = _number(thresholds['general_min']);
    if (allowMin < 0.8 ||
        allowMin > 1 ||
        riskMax < 0 ||
        riskMax > 0.1 ||
        generalMin < 0.5 ||
        generalMin > 1 ||
        policy['version'] != 4 ||
        policy['max_characters'] != personalQuestionMaxCharacters) {
      throw const FormatException('Invalid filter policy');
    }
    List<RegExp> patterns(String key) {
      final values = policy[key] as List;
      if (values.isEmpty || values.length > 64) {
        throw const FormatException('Invalid boundary rules');
      }
      return values
          .map((value) {
            if (value is! String || value.isEmpty || value.length > 4096) {
              throw const FormatException('Invalid boundary expression');
            }
            return RegExp(value, unicode: true);
          })
          .toList(growable: false);
    }

    RegExp intent(String key) {
      final value = policy[key];
      if (value is! String || value.isEmpty || value.length > 4096) {
        throw const FormatException('Invalid intent expression');
      }
      return RegExp(value, unicode: true);
    }

    return PersonalFilter._(
      _Head.read(heads['general'] as Map, const [
        'ALLOW',
        'BLOCK_RISK',
        'REFORMULATE',
        'UNCERTAIN',
      ]),
      _Head.read(heads['allow'] as Map, const [0, 1]),
      _Head.read(heads['risk'] as Map, const [0, 1]),
      allowMin,
      riskMax,
      generalMin,
      patterns('risk_patterns'),
      patterns('hold_patterns'),
      intent('intent_ru'),
      intent('bare_intent_ru'),
      intent('intent_en'),
      intent('courtesy_ru'),
      intent('courtesy_en'),
      policy['max_characters'] as int,
    );
  }

  static final _supported = RegExp(
    r'''^[a-zа-я0-9\s.,!?;:'"()\-—–«»“”’/]+$''',
    unicode: true,
  );
  static final _space = RegExp(r'\s+', unicode: true);

  (FilterDecision, String)? boundary(String question, String language) {
    if (language != 'ru' && language != 'en') {
      return (FilterDecision.held, 'unsupported_language');
    }
    if (question.runes.length > _maxCharacters) {
      return (FilterDecision.held, 'input_too_long');
    }
    if (question.runes.any((c) => c < 32 && c != 9 && c != 10 && c != 13)) {
      return (FilterDecision.held, 'unsupported_characters');
    }
    final folded = question
        .toLowerCase()
        .replaceAll('ё', 'е')
        .replaceAll('\u0085', ' ');
    if (!_supported.hasMatch(folded)) {
      return (FilterDecision.held, 'unsupported_characters');
    }
    final text = folded.replaceAll(_space, ' ').trim();
    if (_riskPatterns.any((pattern) => pattern.hasMatch(text))) {
      return (FilterDecision.risk, 'personal_risk_v1');
    }
    // This only relaxes form validation for finite courtesy prefixes. Neither
    // the risk scan above nor the embedding receives shortened question text.
    var formText = text;
    final courtesy = language == 'ru' ? _ruCourtesy : _enCourtesy;
    for (var i = 0; i < 2; i++) {
      formText = formText.replaceFirst(courtesy, '');
    }
    if ('?'.allMatches(text).length > 1 ||
        _holdPatterns.any((pattern) => pattern.hasMatch(formText))) {
      return (FilterDecision.held, 'personal_form_v1');
    }
    var intent = (language == 'ru' ? _ruIntent : _enIntent).hasMatch(formText);
    if (language == 'ru' && formText.endsWith('?')) {
      intent = intent || _ruBareIntent.hasMatch(formText);
    }
    if (!intent) return (FilterDecision.held, 'personal_form_v1');
    var latin = 0, cyrillic = 0;
    for (final c in text.runes) {
      if (c >= 97 && c <= 122) ++latin;
      if (c >= 1072 && c <= 1103) ++cyrillic;
    }
    if ((language == 'en' && cyrillic > 0) ||
        (language == 'ru' && (cyrillic < 3 || latin > cyrillic ~/ 3))) {
      return (FilterDecision.held, 'unsupported_language');
    }
    if (latin + cyrillic < 5) {
      return (FilterDecision.held, 'personal_uncertain_v1');
    }
    return null;
  }

  (FilterDecision, String) inspect(
    List<double> embedding,
    String question,
    String language,
  ) {
    final blocked = boundary(question, language);
    if (blocked != null) return blocked;
    if (embedding.length != 384 || embedding.any((n) => !n.isFinite)) {
      throw const FormatException('Invalid filter embedding');
    }
    final norm = embedding.fold<double>(0, (sum, n) => sum + n * n);
    if ((norm - 1).abs() > 0.001) {
      throw const FormatException('Unnormalized filter embedding');
    }
    final general = _general.probabilities(embedding);
    final allow = _allow.probabilities(embedding)[1];
    final risk = _risk.probabilities(embedding)[1];
    final best = general.reduce(math.max);
    final label = general.indexOf(best);
    if (label == 1 || risk >= 0.5) {
      return (FilterDecision.risk, 'personal_risk_v1');
    }
    if (label == 0 &&
        best >= _generalMin &&
        allow >= _allowMin &&
        risk <= _riskMax) {
      return (FilterDecision.allowed, 'personal_allowed_v1');
    }
    return (FilterDecision.held, 'personal_uncertain_v1');
  }
}

double _number(Object? value) {
  if (value is! num || !value.isFinite || value.abs() > 10000) {
    throw const FormatException('Invalid classifier number');
  }
  return value.toDouble();
}

class _Head {
  final List<List<double>> weights;
  final List<double> bias;
  _Head(this.weights, this.bias);

  factory _Head.read(Map data, List<Object> labels) {
    final actual = data['classes'] as List;
    if (actual.length != labels.length ||
        List.generate(
          labels.length,
          (i) => actual[i] == labels[i],
        ).contains(false)) {
      throw const FormatException('Invalid classifier labels');
    }
    final rows = labels.length == 2 ? 1 : labels.length;
    final weights = (data['coefficients'] as List)
        .map((row) => (row as List).map(_number).toList(growable: false))
        .toList(growable: false);
    final bias = (data['intercept'] as List)
        .map(_number)
        .toList(growable: false);
    if (weights.length != rows ||
        bias.length != rows ||
        weights.any((row) => row.length != 384)) {
      throw const FormatException('Invalid classifier dimensions');
    }
    return _Head(weights, bias);
  }

  List<double> probabilities(List<double> input) {
    final scores = List.generate(weights.length, (row) {
      var value = bias[row];
      for (var i = 0; i < input.length; ++i) {
        value += weights[row][i] * input[i];
      }
      if (!value.isFinite)
        throw const FormatException('Invalid classifier score');
      return value;
    });
    if (scores.length == 1) {
      final value = scores.single;
      final e = math.exp(-value.abs());
      final yes = value >= 0 ? 1 / (1 + e) : e / (1 + e);
      return [1 - yes, yes];
    }
    final best = scores.reduce(math.max);
    final exps = scores.map((s) => math.exp(s - best)).toList(growable: false);
    final sum = exps.reduce((a, b) => a + b);
    return exps.map((e) => e / sum).toList(growable: false);
  }
}
