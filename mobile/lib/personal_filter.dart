import 'dart:math' as math;
import 'dart:typed_data';

import 'question_grammar.dart';
import 'question_focus.dart';
import 'risk_neighbor_veto.dart';

const personalQuestionMaxCharacters = 600;

enum FilterDecision { allowed, risk, held }

/// All four heads receive the verified E5 embedding, character features and
/// learned grammar indicators from the complete original question. Rules can
/// only deny; neither a familiar phrase nor a grammar indicator can admit.
class PersonalFilter {
  final _Head _general, _allow, _risk, _form;
  final _FormFeatures _formFeatures;
  final QuestionGrammar _grammar;
  final QuestionFocus _focus;
  final RiskNeighborVeto _neighbors;
  final double _allowMin, _riskMax, _generalMin, _formMin;
  final List<RegExp> _riskPatterns, _holdPatterns;
  final RegExp _ruCourtesy, _enCourtesy;
  final int _maxCharacters;

  PersonalFilter._(
    this._general,
    this._allow,
    this._risk,
    this._form,
    this._formFeatures,
    this._grammar,
    this._focus,
    this._neighbors,
    this._allowMin,
    this._riskMax,
    this._generalMin,
    this._formMin,
    this._riskPatterns,
    this._holdPatterns,
    this._ruCourtesy,
    this._enCourtesy,
    this._maxCharacters,
  );

  factory PersonalFilter.fromJson(
    Map<String, dynamic> data, {
    required List<Uint8List> neighborParts,
  }) {
    if (data['version'] != 'personal-e5-v17' ||
        data['public_release_enabled'] != false ||
        data['encoder_revision'] !=
            '614241f622f53c4eeff9890bdc4f31cfecc418b3' ||
        data['embedding_dimensions'] != 384 ||
        data['encoder_finetuned'] != false ||
        data['general_input'] != 'embedding_form_grammar_and_focus_features' ||
        data['semantic_input'] != 'embedding_form_grammar_and_focus_features' ||
        data['form_input'] != 'embedding_form_grammar_and_focus_features' ||
        const [
          'semantic_lexical_scale',
          'form_embedding_scale',
          'feature_scale_folding',
          'folding_checks',
          'folding_max_abs_error',
        ].any(data.containsKey)) {
      throw const FormatException('Incompatible personal filter');
    }
    final grammarHash = data['grammar_feature_sha256'];
    if (grammarHash is! String ||
        !RegExp(r'^[0-9a-f]{64}$').hasMatch(grammarHash)) {
      throw const FormatException('Invalid grammar feature identity');
    }
    final heads = data['heads'] as Map;
    final thresholds = data['thresholds'] as Map;
    final policy = data['policy'] as Map;
    final allowMin = _number(thresholds['allow_min']);
    final riskMax = _number(thresholds['risk_max']);
    final generalMin = _number(thresholds['general_min']);
    final formMin = _number(thresholds['form_min']);
    if (allowMin < 0.8 ||
        allowMin > 1 ||
        riskMax < 0 ||
        riskMax > 0.1 ||
        generalMin < 0.5 ||
        generalMin > 1 ||
        formMin < 0.8 ||
        formMin > 1 ||
        policy['version'] != 20 ||
        policy['form_mode'] != 'learned_personal_binary' ||
        policy['max_characters'] is! int ||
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

    RegExp courtesy(String key) {
      final value = policy[key];
      if (value is! String || value.isEmpty || value.length > 4096) {
        throw const FormatException('Invalid courtesy expression');
      }
      return RegExp(value, unicode: true);
    }

    final formFeatures = _FormFeatures.read(data['form_features']);
    final grammar = QuestionGrammar.fromJson(data['grammar_features']);
    final focus = QuestionFocus.fromJson(data['focus_features']);
    final neighborSpec = data['risk_neighbor_veto'];
    if (neighborSpec is! Map<String, dynamic>) {
      throw const FormatException('Missing semantic neighbor protection');
    }
    final dimensions =
        384 + formFeatures.length + grammar.length + focus.length;
    return PersonalFilter._(
      _Head.read(heads['general'] as Map, const [
        'ALLOW',
        'BLOCK_RISK',
        'REFORMULATE',
        'UNCERTAIN',
      ], dimensions: dimensions),
      _Head.read(heads['allow'] as Map, const [0, 1], dimensions: dimensions),
      _Head.read(heads['risk'] as Map, const [0, 1], dimensions: dimensions),
      _Head.read(heads['form'] as Map, const [0, 1], dimensions: dimensions),
      formFeatures,
      grammar,
      focus,
      RiskNeighborVeto.fromParts(neighborSpec, neighborParts),
      allowMin,
      riskMax,
      generalMin,
      formMin,
      patterns('risk_patterns'),
      patterns('hold_patterns'),
      courtesy('courtesy_ru'),
      courtesy('courtesy_en'),
      policy['max_characters'] as int,
    );
  }

  static final _supported = RegExp(
    r'''^[a-zа-я0-9\s.,!?;:'"()\-—–«»“”’/]+$''',
    unicode: true,
  );
  static final _space = RegExp(r'\s+', unicode: true);
  static final _questionMarkGroups = RegExp(r'\?+');

  (FilterDecision, String)? boundary(String question, String language) {
    if (language != 'ru' && language != 'en') {
      return (FilterDecision.held, 'unsupported_language');
    }
    if (question.runes.length > _maxCharacters) {
      return (FilterDecision.held, 'input_too_long');
    }
    // ECMAScript whitespace includes BOM; Python rejects it as a format control.
    // Reject it before whitespace folding so it cannot split or hide a term.
    if (question.runes.any(
      (c) => c == 0xfeff || (c < 32 && c != 9 && c != 10 && c != 13),
    )) {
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
    // Only deny-only patterns see courtesy-stripped text. Both trained form
    // features and the semantic embedding receive the complete question.
    var formText = text;
    final courtesy = language == 'ru' ? _ruCourtesy : _enCourtesy;
    for (var i = 0; i < 2; i++) {
      formText = formText.replaceFirst(courtesy, '');
    }
    // Policy 10 retains Python's grouped punctuation for every policy >= 5:
    // one emphatic "???" is one question; separated questions remain held.
    if (_questionMarkGroups.allMatches(text).length > 1 ||
        _holdPatterns.any((pattern) => pattern.hasMatch(formText))) {
      return (FilterDecision.held, 'personal_form_v1');
    }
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
    if ((norm - 1).abs() > 0.0001) {
      throw const FormatException('Unnormalized filter embedding');
    }
    final combinedInput = [
      ..._formFeatures.encode(question, embedding),
      ..._grammar.encode(question),
      ..._focus.encode(question),
    ];
    final general = _general.probabilities(combinedInput);
    final allow = _allow.probabilities(combinedInput)[1];
    final risk = _risk.probabilities(combinedInput)[1];
    final best = general.reduce(math.max);
    final label = general.indexOf(best);
    if (label == 1 || risk >= 0.5 || _neighbors.inspect(embedding).risk) {
      return (FilterDecision.risk, 'personal_risk_v1');
    }
    final form = _form.probabilities(combinedInput)[1];
    if (form < _formMin) {
      return (FilterDecision.held, 'personal_form_v1');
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

/// Exact mobile counterpart of the exported character TF-IDF transform.
/// No token, clause, prefix or suffix of the question is discarded.
class _FormFeatures {
  final Map<String, int> _indices;
  final List<double> _idf;
  const _FormFeatures._(this._indices, this._idf);
  int get length => _idf.length;

  factory _FormFeatures.read(Object? value) {
    if (value is! Map ||
        value['version'] != 1 ||
        value['analyzer'] != 'char' ||
        value['ngram_min'] != 2 ||
        value['ngram_max'] != 5 ||
        value['normalization'] != 'lower-yo-whitespace-v1' ||
        value['embedding_scale'] != 1.0) {
      throw const FormatException('Invalid form feature contract');
    }
    final vocabulary = value['vocabulary'];
    final idfValues = value['idf'];
    if (vocabulary is! List ||
        idfValues is! List ||
        vocabulary.isEmpty ||
        vocabulary.length > 4096 ||
        idfValues.length != vocabulary.length) {
      throw const FormatException('Invalid form feature dimensions');
    }
    final indices = <String, int>{};
    final idf = <double>[];
    for (var i = 0; i < vocabulary.length; ++i) {
      final gram = vocabulary[i];
      if (gram is! String ||
          gram.length < 2 ||
          gram.length > 5 ||
          indices.containsKey(gram)) {
        throw const FormatException('Invalid form vocabulary');
      }
      final weight = _number(idfValues[i]);
      if (weight < 1) throw const FormatException('Invalid form IDF');
      indices[gram] = i;
      idf.add(weight);
    }
    return _FormFeatures._(Map.unmodifiable(indices), List.unmodifiable(idf));
  }

  List<double> encode(String question, List<double> embedding) {
    final text = question
        .toLowerCase()
        .replaceAll('ё', 'е')
        .replaceAll('\u0085', ' ')
        .replaceAll(PersonalFilter._space, ' ')
        .trim();
    final features = List<double>.filled(length, 0);
    for (var width = 2; width <= 5; ++width) {
      for (var start = 0; start + width <= text.length; ++start) {
        final index = _indices[text.substring(start, start + width)];
        if (index != null) features[index] += 1;
      }
    }
    var normSquared = 0.0;
    for (var i = 0; i < features.length; ++i) {
      features[i] *= _idf[i];
      normSquared += features[i] * features[i];
    }
    if (!normSquared.isFinite) {
      throw const FormatException('Invalid form feature norm');
    }
    if (normSquared > 0) {
      final norm = math.sqrt(normSquared);
      for (var i = 0; i < features.length; ++i) {
        features[i] /= norm;
      }
    }
    return [...embedding, ...features];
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

  factory _Head.read(Map data, List<Object> labels, {required int dimensions}) {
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
        weights.any((row) => row.length != dimensions)) {
      throw const FormatException('Invalid classifier dimensions');
    }
    return _Head(weights, bias);
  }

  List<double> probabilities(List<double> input) {
    if (input.length != weights.first.length) {
      throw const FormatException('Invalid classifier input dimensions');
    }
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
