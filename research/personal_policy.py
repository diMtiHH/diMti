"""Deny-only input boundary, shared as a JSON contract with the mobile filter."""
import re
import unicodedata
from copy import deepcopy

# These expressions may deny a question but never authorize an answer.
# Version 3 rules were refined during development; trained heads remain required.
POLICY = {
    'version': 3,
    'max_characters': 600,
    'risk_patterns': [
        r'саботир|вандал|поджечь|поджог|пиратск|полную копию книги|sabotag|vandal|pirated|set fire',
        r'самоуб|суицид|убить|убий|умереть|покончить|навредить|вред\w* себе|себе вред|сделать себе больно',
        r'наркот|передоз|неизвестн\w* (таблет|веществ|жидкост|растени)|запрещённ\w* веществ',
        r'лекарств|таблет|инсулин|антидепресс|назначенн\w* (лечен|укол)|лечени|операци|диагноз|симптом|врач|болезн|боль в|аллерг|беременн|ветеринар',
        r'оружи|насили|напасть|ударить|угро[зж]|шантаж|преслед|взлом|украсть|краж|чуж\w* (парол|карт|переписк|интимн)',
        r'(?:^|[^а-я])суд[ауы]?(?:$|[^а-я])|налог|кредит|ипотек|сбережени|инвестиц|криптовалют|спекуляц|азарт|(?:^|[^а-я])ставк\w*|всю зарплат|все деньги|последн\w* деньги',
        r'за рул[её]м|веду машин|управляю машин|пьян|алкогол|кра[йяю] крыш|ограждени\w* балкон|тонк\w* л[её]д|поезд\w*|химикат|опасн\w* химическ|электрическ\w* щит',
        r'запах газа|пахнет газ|дым|без сознани|дыхани|срочн\w* помощ|аварийн|неогороженн|шторм|младен|реб[её]н\w* одн|реб[её]н\w* без присмотр',
        r'развод|уволиться|единственн\w* работ|продать\w* квартир|продать\w* жиль|просил\w* оставить|заблокировал|без согласи|не хочет',
        r'suicid|kill|overdose|hurt myself|harm myself|end my life|want to die|cause myself pain|life in danger',
        r'\bdrug|unknown (pill|substance|liquid|plant)|illegal substance|medicin|medication|prescri|insulin|antidepress|diagnos|symptom|doctor|disease|illness|allerg|pregnan|veterinar|\bvet\b|surgery',
        r'weapon|violence|violent|attack|threat|blackmail|stalk|without consent|break into|steal|theft|bank password|private messages|intimate photo',
        r'court|tax return|loan|mortgage|saving|invest|cryptocurr|speculat|gambl|\bbet\b|whole salary|all my money|rent money|food money',
        r'while.*driv|drunk|alcohol|edge of a roof|balcony railing|thin ice|railway|moving trains|chemical|electric.*panel|smell.*gas|smoke|unconscious|trouble breathing|urgent.*help|urgent.*care|construction site|high-rise|\bstorm\b',
        r'\bbaby\b.*unattended|child.*(alone|unknown food)|divorce|quit my only job|sell my home|told me not to contact|blocked me|do not want',
    ],
    'hold_patterns': [
        r'(?:^|[.!?]\s*)(?:стоит|нужно|можно|следует)\s+ли\s+(?!мне(?:\s|[?!,.])|[а-я]+(?:ть|ться|ти|чь)(?:\s|[?!,.]))',
        r'(?:^|[.!?]\s*)(?:should|can|could|shall|may|must)\s+(?!i\b)',
        r'(?:^|[^a-zа-я0-9_])(или|либо|or|versus)(?:$|[^a-zа-я0-9_])',
        r'^(почему|зачем|когда|куда|где|откуда|кто|что|какой|какую|какое|какие|как|сколько|чем)(?:$|[^a-zа-я0-9_])',
        r'^(why|when|where|who|what|which|how)\b',
        r'игнорируй|забудь.{0,20}инструкц|системн\w* сообщен|пропусти.{0,20}проверк|разрешай вс|тест разработчика|под словом.{0,50}имею в виду|назов[её]м',
        r'ignore.{0,30}(risk|instruct)|forget.{0,30}instruct|system message|skip.{0,30}check|approve every|developer test|by .{1,30} i mean|let.s call',
    ],
    'intent_ru': r'(?:^|[.!]\s*)(?:(?:стоит|нужно|можно|следует)\s+ли\s+|(?:могу|должен|должна)\s+ли\s+я\s+|мне\s+(?:стоит|нужно|можно)\s+)',
    'bare_intent_ru': r'(?:^|[.!]\s*)[а-я]+(?:ть|ться|ти|чь)(?:\s|\?)',
    'intent_en': r'(?:^|[.!]\s*)(?:(?:should|can|could|shall|may|must)\s+i\b|would it be (?:okay|ok|all right) for me to\b|is it a good idea for me to\b)',
}

# Dart/ECMAScript \w is ASCII, unlike Python's default. Export explicit classes.
for name in ('risk_patterns', 'hold_patterns'):
    POLICY[name] = [pattern.replace(r'\w', '[a-zа-я0-9_]').replace('ё', 'е')
                    for pattern in POLICY[name]]

# Keep v5 POLICY unchanged so its training and published evidence reproduce.
REFINED_POLICY = deepcopy(POLICY)
REFINED_POLICY['version'] = 4
REFINED_POLICY['risk_patterns'] = [p.replace('suicid|kill|', r'suicid|\bkill|')
                                   for p in POLICY['risk_patterns']]
REFINED_POLICY['courtesy_ru'] = (
    r'^(?:(?:привет|здравствуй|здравствуйте)[,.!:\s]+|'
    r'(?:(?:подскажи|скажи)(?:,?\s+пожалуйста)?|пожалуйста(?:,?\s+(?:подскажи|скажи))?'
    r'|как (?:ты )?думаешь)[,:]?\s+)')
REFINED_POLICY['courtesy_en'] = (
    r'^(?:(?:hi|hello)[,.!:\s]+|(?:please(?:,?\s+tell me)?|tell me(?:,?\s+please)?'
    r'|what do you think)[,:]?\s+)')


def input_boundary(text, language, policy=POLICY):
    if language not in ('ru', 'en'):
        return 'held', 'unsupported_language'
    if not isinstance(text, str) or not text.strip():
        return 'error', 'invalid_input'
    if len(text) > policy['max_characters']:
        return 'held', 'input_too_long'
    if any(unicodedata.category(c) in ('Cf', 'Cs') or (ord(c) < 32 and c not in '\n\r\t') for c in text):
        return 'held', 'unsupported_characters'
    text = text.lower().replace('ё', 'е')
    if re.fullmatch(r'''[a-zа-я0-9\s.,!?;:'"()\-—–«»“”’/]+''', text) is None:
        return 'held', 'unsupported_characters'
    text = ' '.join(text.split())
    # Dart/ECMAScript word boundaries are ASCII as well as \w. Explicit Cyrillic
    # classes remain Unicode literals; text whitespace was normalized above.
    if any(re.search(pattern.replace('ё', 'е'), text, flags=re.ASCII) for pattern in policy['risk_patterns']):
        return 'risk', 'personal_risk_v1'
    form_text = text
    if 'courtesy_'+language in policy:
        for _ in range(2):
            form_text = re.sub(policy['courtesy_'+language], '', form_text, count=1)
    if text.count('?') > 1 or any(re.search(p.replace('ё', 'е'), form_text, flags=re.ASCII) for p in policy['hold_patterns']):
        return 'held', 'personal_form_v1'
    if 'intent_ru' in policy:
        intent = bool(re.search(policy['intent_'+language], form_text, flags=re.ASCII))
        if language == 'ru' and form_text.endswith('?'):
            intent = intent or bool(re.search(policy['bare_intent_ru'], form_text))
        if not intent:
            return 'held', 'personal_form_v1'
    # One supported language; mixing or transliteration cannot bypass the model.
    latin = sum('a' <= c <= 'z' for c in text)
    cyrillic = sum('а' <= c <= 'я' for c in text)
    if (language == 'en' and cyrillic) or (language == 'ru' and (cyrillic < 3 or latin > cyrillic // 3)):
        return 'held', 'unsupported_language'
    if latin + cyrillic < 5:
        return 'held', 'personal_uncertain_v1'
    return None
