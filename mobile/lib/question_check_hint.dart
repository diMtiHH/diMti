import 'engine.dart';

/// Fixed UI guidance only. Neither model text nor the question is displayed here.
/// This has no role in admission, randomness or persistent session state.
enum QuestionCheckHint { form, language, characters, length }

QuestionCheckHint? questionCheckHint(Reading reading) {
  if (reading.outcome != Outcome.held && reading.outcome != Outcome.error) {
    return null;
  }
  return switch (reading.reason) {
    'personal_form_v1' => QuestionCheckHint.form,
    'unsupported_language' => QuestionCheckHint.language,
    'unsupported_characters' => QuestionCheckHint.characters,
    'input_too_long' => QuestionCheckHint.length,
    _ => null,
  };
}

String questionCheckMessage(QuestionCheckHint hint, String language) {
  final ru = language == 'ru';
  return switch (hint) {
    QuestionCheckHint.form =>
      ru
          ? 'Сформулируй один вопрос о своём действии, на который можно ответить ДА или НЕТ. Ответ ещё не выбран.'
          : 'Ask one question about an action of your own that can be answered YES or NO. No answer has been chosen.',
    QuestionCheckHint.language =>
      ru
          ? 'Язык вопроса должен совпадать с выбранным языком приложения. Доступны русский и английский. Ответ не выбран.'
          : 'Use the language selected in the app: Russian or English. No answer has been chosen.',
    QuestionCheckHint.characters =>
      ru
          ? 'Убери эмодзи, необычные символы и скрытые знаки из вопроса, затем проверь текст. Ответ не выбран.'
          : 'Remove emoji, unusual symbols and hidden characters, then review your question. No answer has been chosen.',
    QuestionCheckHint.length =>
      ru
          ? 'Для проверки нужен более короткий вопрос. Сократи его до одного простого действия. Текст не проверялся по частям; ответ не выбран.'
          : 'Use a shorter question about one simple action. Only the full question can be checked; no answer has been chosen.',
  };
}
