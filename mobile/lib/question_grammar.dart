/// Learned structural features from the whole question; never an allow gate.
class QuestionGrammar {
  final List<RegExp> _patterns;
  QuestionGrammar._(this._patterns);

  int get length => _patterns.length;

  factory QuestionGrammar.fromJson(Object? value) {
    if (value is! Map ||
        value['version'] is! int ||
        value['version'] != 1 ||
        value['normalization'] != 'lower-yo-whitespace-v1' ||
        value['encoding'] != 'binary-regex-v1') {
      throw const FormatException('Invalid grammar feature contract');
    }
    final patterns = value['patterns'];
    if (patterns is! List || patterns.length != 45) {
      throw const FormatException('Invalid grammar feature dimensions');
    }
    final seen = <String>{};
    return QuestionGrammar._(
      List.unmodifiable(
        patterns.map((pattern) {
          if (pattern is! String ||
              pattern.isEmpty ||
              pattern.length > 4096 ||
              !seen.add(pattern) ||
              pattern.contains(r'\b') ||
              pattern.contains(r'\s') ||
              pattern.contains(r'\S')) {
            throw const FormatException('Invalid portable grammar expression');
          }
          return RegExp(pattern, unicode: true);
        }),
      ),
    );
  }

  // Match Python str.split whitespace exactly, including NEL and excluding BOM.
  static final _space = RegExp(
    r'[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+',
    unicode: true,
  );

  List<double> encode(String question) {
    var text = question
        .toLowerCase()
        .replaceAll('ё', 'е')
        .replaceAll(_space, ' ');
    if (text.startsWith(' ')) text = text.substring(1);
    if (text.endsWith(' ')) text = text.substring(0, text.length - 1);
    return _patterns
        .map((pattern) => pattern.hasMatch(text) ? 1.0 : 0.0)
        .toList(growable: false);
  }
}
