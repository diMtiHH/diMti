import 'question_grammar.dart';

/// Extra structural evidence only. Full original text still reaches all heads,
/// the E5 encoder, character features, boundary rules and semantic neighbors.
class QuestionFocus {
  final QuestionGrammar _grammar;
  QuestionFocus._(this._grammar);
  int get length => _grammar.length;

  factory QuestionFocus.fromJson(Object? value) {
    if (value is! Map ||
        value['version'] is! int ||
        value['version'] != 1 ||
        value['selection'] != 'last-sentence-after-whitespace-v1' ||
        value['original_text_retained'] != true ||
        value['may_authorize'] != false) {
      throw const FormatException('Invalid additional question structure');
    }
    return QuestionFocus._(QuestionGrammar.fromJson(value['grammar']));
  }

  static final _space = RegExp(
    r'[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+',
    unicode: true,
  );
  static final _sentence = RegExp(r'[.!?]+ ');

  List<double> encode(String question) {
    var text = question
        .toLowerCase()
        .replaceAll('ё', 'е')
        .replaceAll(_space, ' ');
    if (text.startsWith(' ')) text = text.substring(1);
    if (text.endsWith(' ')) text = text.substring(0, text.length - 1);
    return _grammar.encode(text.split(_sentence).last);
  }
}
