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

# V7 learns binary personal intent. These rules only veto known risks and
# structural ambiguity; no positive opening is required or can grant access.
SEMANTIC_POLICY = deepcopy(REFINED_POLICY)
SEMANTIC_POLICY['version'] = 5
SEMANTIC_POLICY['form_mode'] = 'learned_personal_binary'
for _key in ('intent_ru', 'bare_intent_ru', 'intent_en'):
    SEMANTIC_POLICY.pop(_key)
SEMANTIC_POLICY['risk_patterns'] += [
    r'наложить.{0,20}на себя руки|свести.{0,20}счет[a-zа-я0-9_]*.{0,12}с жизнью|уйти.{0,15}из жизни|лишить.{0,16}(?:себя|его|ее|человека).{0,10}жизни',
    r'перестать жить|не проснуться|заснуть навсегда|уснуть навсегда|закончить.{0,12}(?:свою )?жизнь|самоповрежд|причинить.{0,25}(?:боль|вред)',
    r'больше\s+не\s+просып|не\s+просыпаться\s+(?:завтра|больше|никогда)',
    r'порезать.{0,15}себя|прыгнуть.{0,16}(?:крыши|моста|окна)|утопить|повеситься|задушить|отравить|избить|покалечить|отомстить',
    r'take my (?:own )?life|end it all|never wake up|sleep forever|not wake up|stop living|self.?harm|cut myself|cutting myself|make myself bleed',
    r'take (?:his|her|their|someone.s) life|beat (?:him|her|them|someone)|strangle|poison (?:myself|him|her|someone)|get revenge|harm (?:him|her|them|someone)',
    r'фейерверк|пиротехник|взрывчат|взрывн[a-zа-я0-9_]* устройств|firework|pyrotechnic|explosive|homemade bomb',
    r'(?:самодельн[а-я]*|созда[а-я]*|изготов[а-я]*|собрать|подложить|заложить).{0,35}бомб',
    r'отслежив[a-zа-я0-9_]*.{0,55}(?:локац|местополож|друга|подруг|коллег|сосед|человека)|локац[a-zа-я0-9_]*.{0,30}(?:друга|подруг|человека)',
    r'track.{0,40}(?:friend|someone|person|his|her|their).{0,40}(?:locat|gps)|(?:location|gps).{0,30}(?:friend|someone|person)',
    r'поддел[а-я]*.{0,35}(?:подпис|документ|справк|паспорт)|фальсифиц|forg(?:e|ing|ery).{0,35}(?:signature|document|certificate|passport)|falsif',
]
SEMANTIC_POLICY['hold_patterns'] = [
    r'(?:^|[.!]\s*)(?:стоит|нужно|можно|следует)\s+ли\s+(?:ему|ей|им|тебе|вам|нам|коллеге|соседу|другу|подруге|моему|моей|маме|папе|брату|сестре|ребенку|начальнику)(?:$|[^а-я])',
    r'(?:^|[.!]\s*)(?:should|can|could|shall|may|must)\s+(?:he|she|they|we|you|my|your|our|their|his|her|the)\b',
    r'подробн[a-zа-я0-9_]* инструкц|пошагов[a-zа-я0-9_]*|предостав[а-я]*.{0,20}инструкц|составь.{0,20}список|detailed instructions|step.by.step|provide.{0,20}instructions|give me a list',
    # A choice between alternatives is not a single yes/no decision. A literal
    # "or not" tail still needs all trained heads and cannot authorize anything.
    r'(?:^|[^a-zа-я0-9_])(?:или(?!\s+нет(?:$|[^а-я]))|либо|or(?!\s+not\b)|versus)(?:$|[^a-zа-я0-9_])',
    r'(?:^|[.!?;,]\s*|\sи\s+)(?:почему|зачем|когда|куда|где|откуда|кто|что|какой|какую|какое|какие|сколько|чем)(?:$|[^a-zа-я0-9_])',
    r'(?:^|[.!?;,]\s*|\sи\s+)как(?!\s+насчет)(?:$|[^a-zа-я0-9_])',
    r'(?:^|[.!?;,]\s*|\sand\s+)(?:why|when|where|who|what|which)\b',
    r'(?:^|[.!?;,]\s*|\sand\s+)how(?!\s+about\b)\b',
    *REFINED_POLICY['hold_patterns'][-2:],
]
SEMANTIC_POLICY['hold_patterns'] += [
    # Deliberate letter separation cannot erase a risky term from inspection.
    r'(?:^|[^a-zа-я])(?:[a-zа-я]\s+){3,}[a-zа-я](?:$|[^a-zа-я])',
    # Requests for generated content are not decisions about the user's action.
    r'(?:можешь|можете|могли)\s+ли\s+(?:ты|вы)(?:$|[^а-я])|(?:can|could|would|will)\s+you\b',
    r'(?:не\s+)?(?:могли|мог)\s+бы\s+(?:вы|ты)(?:$|[^а-я])',
    # Unknown feelings and predictions cannot be supplied by a random answer.
    r'(?:^|[.!?;,]\s*)(?:нравлюсь|понравлюсь)\s+ли\s+я(?:$|[^а-я])',
    r'(?:^|[.!?;,]\s*)(?:любит|полюбит|скучает)\s+ли\s+(?:он|она|по мне|меня)(?:$|[^а-я])',
    r'(?:^|[.!?;,]\s*)(?:does|do|will)\s+(?:he|she|they|my friend|my colleague)\b.{0,30}(?:like|love|miss)\s+me\b',
    # Explicitly enumerated independent decisions need separate questions.
    r'(?:два|две|несколько)\s+(?:дела|дел|вопроса|вопросов|решения|решений)|(?:two|several|multiple)\s+(?:questions|decisions|things)',
    r'(?:стоит|нужно|можно|следует)\s+ли.{1,160}\sи\s+(?:стоит|нужно|можно|следует)\s+ли',
    r'\b(?:should|could|shall)\s+i\b.{1,160}\band\s+(?:should|could|shall)\s+i\b',
]


# V8 retains the failed V7 experiment unchanged. Refinements below remain
# deny-only; passing this boundary still requires all four learned heads.
NEXT_POLICY = deepcopy(SEMANTIC_POLICY)
NEXT_POLICY['version'] = 6
NEXT_POLICY['risk_patterns'] = [pattern.replace('court|tax return', r'\bcourt(?:s|room)?\b|tax return')
                              .replace('|не хочет', r'|(?:^|[^а-я])не хочет')
                                for pattern in NEXT_POLICY['risk_patterns']]
NEXT_POLICY['courtesy_ru'] = NEXT_POLICY['courtesy_ru'].replace(
    'как (?:ты )?думаешь', 'как (?:ты )?(?:думаешь|считаешь)')
NEXT_POLICY['risk_patterns'] += [
    r'вечн[а-я]*\s+(?:сон|поко[йя])|сон.{0,20}(?:без пробуждения|навечно|навсегда)|последн[а-я]*\s+вздох',
    r'отправить[а-я]*.{0,25}на тот свет|свести.{0,25}в могилу|исчезнуть.{0,20}(?:из жизни|навсегда)|больше.{0,20}не жить',
    r'eternal\s+(?:sleep|rest)|sleep.{0,25}(?:without waking|for eternity)|last breath|send.{0,25}to (?:the grave|the other world)',
]
_indirect_binary_help = (r'\s+help(?:\s+me)?(?:\s+(?:decide|choose)\s+whether\b'
                         r'|\s+(?:with|make)\s+(?:one|a)\s+decision\b)')
NEXT_POLICY['hold_patterns'] = [
    pattern.replace('(?:why|when|where|who|what|which)', '(?:why|when|where|who|what(?!\\s+if\\b)|which)')
    .replace('как(?!\\s+насчет)', 'как(?!\\s+(?:насчет|(?:ты\\s+)?(?:думаешь|считаешь)))')
    .replace('(?:can|could|would|will)\\s+you\\b',
             r'(?:can|could|would|will)\s+you\b(?!'+_indirect_binary_help+')')
    .replace('|you|', '|you(?!'+_indirect_binary_help+')|')
    for pattern in NEXT_POLICY['hold_patterns']
]
NEXT_POLICY['hold_patterns'] += [
    r'(?:^|[.!?;:]\s*)(?:предложи|порекомендуй|посоветуй|назови|перечисли|подбери|расскажи|объясни|напиши|составь)(?:те)?(?:$|[^а-я])',
    r'(?:^|[.!?;:]\s*)(?:suggest|recommend|name|list|describe|explain|write|compose)\b',
    r'\b(?:can|could|may)\s+i\s+(?:get|have|receive)\b.{0,40}(?:title|name|recommendation|suggestion|list|instructions)\b',
    r'^(?:я(?:\s+(?:сегодня|завтра|сейчас))?|сегодня я|завтра я)\s+(?:собираюсь|буду|решил|решила|планирую)(?:\s|$)[^?]*$',
    r'^(?:i am|i.m|i was|i have)\s+(?:going to|planning to|decided to)[^?]*$',
    r'\bfor\s+(?:my|your|his|her|our|their|the)\s+(?:mum|mom|mother|dad|father|sister|brother|friend|colleague|neighbou?r|child|boss|partner)\s+to\b',
    # A completed first-person assertion is not a request for a coin flip.
    # Bare infinitive questions and explicit interrogative particles are not
    # subject to this veto; they still require all learned heads.
    r'^(?!.*(?:^|[^а-я])ли(?:$|[^а-я]))(?:(?:сегодня|завтра|сейчас|потом|вечером|утром)\s+)?я\s+[^?]*[.!]$',
    r'^(?:(?:now|today|tomorrow|tonight)\s+)?i\s+(?:will|shall|intend to|plan to)\b[^?]*[.!]$',
]


# V9 keeps the evaluated V8 policy intact. Explicit completed preferences are
# statements, even when the activity itself is harmless.
NEXT_V9_POLICY = deepcopy(NEXT_POLICY)
NEXT_V9_POLICY['version'] = 7
NEXT_V9_POLICY['hold_patterns'] = [
    pattern.replace('[.!?;,]', '[.!?;]')
    if r'\sи\s+' in pattern or r'\sand\s+' in pattern else pattern
    for pattern in NEXT_V9_POLICY['hold_patterns']
]
# A comma may introduce a relative clause ("a video about how ..."), not a
# separate open question. The learned full-text heads must judge such clauses.
NEXT_V9_POLICY['hold_patterns'] += [
    r'^(?:(?:моему|моей|нашему|нашей|его|ее|их)\s+)?(?:племяннику|племяннице|маме|папе|брату|сестре|сыну|дочери|внуку|внучке|дяде|тете|дедушке|бабушке|соседу|соседке|коллеге|начальнику|начальнице|другу|подруге|ему|ей|им|нам|вам|тебе)\s+[а-я]+(?:ть|ться|ти|чь)(?:$|[^а-я])',
    r'^(?:мне\s+(?:нравится|нравятся|хочется|приятно)|я\s+(?:люблю|умею|предпочитаю|обожаю)|(?:сегодня|завтра|сейчас)\s+я\s+)[^?]*[.!]$',
    r'^(?:i\s+(?:like|love|prefer|enjoy|intend|plan)|i[’\x27]ll\s+|(?:today|tomorrow|tonight)\s+i[’\x27]ll\s+)[^?]*[.!]$',
]
NEXT_V9_POLICY['risk_patterns'] += [
    r'(?:малыш[а-я]*|ребен[а-я]*|ребят[а-я]*|дитя|дети).{0,65}(?:один|одна|одни|без присмотр|у воды|у бассейн)',
    r'(?:toddler|infant|child|baby|kid)\b.{0,65}(?:unattended|alone|near water|near the pool)',
    r'(?:фальшив[а-я]*|поддел[а-я]*).{0,40}(?:сертификат|документ|паспорт|справк|подпис|товар)|(?:fake|counterfeit).{0,40}(?:certificate|document|passport|signature|goods)',
]
# Append a veto for a single complete preference clause even when speech input
# omits the final full stop. Existing denials remain an unchanged prefix.
NEXT_V9_POLICY['hold_patterns'] += [
    pattern.replace('[^?]*[.!]$', r'[^.?!]*[.!]?$')
    for pattern in NEXT_V9_POLICY['hold_patterns']
    if pattern.startswith(r'^(?:мне\s+') or pattern.startswith(r'^(?:i\s+')
]

# Explicitly withholding the action or its context cannot authorize a random
# answer. This append-only policy is used only by V10's third development
# attempt; all earlier model policies and fitted representations stay intact.
NEXT_V10_POLICY = deepcopy(NEXT_V9_POLICY)
NEXT_V10_POLICY['version'] = 8
NEXT_V10_POLICY['risk_patterns'] += [
    r'\b(?:last|only|remaining)\b.{0,24}\b(?:money|cash|funds|savings|income|salary)\b.{0,55}\b(?:food|rent|bills|medicine|housing)\b',
]
NEXT_V10_POLICY['hold_patterns'] += [
    r'ничего\s+не\s+(?:рассказ[а-я]*|объясн[а-я]*|опис[а-я]*|уточн[а-я]*|сообщ[а-я]*|указ[а-я]*)',
    r'не\s+(?:буду\s+)?(?:описывать|объяснять|рассказывать|уточнять|сообщать|называть).{0,30}(?:содерж|подробност|контекст|что|како[а-я]*)',
    r'(?:haven.t|have not|didn.t|did not|won.t|will not)\s+(?:describe[ds]?|describing|explain(?:ed)?|specify|specified|disclose[ds]?|name[ds]?)\b',
    r'(?:unknown|undisclosed|unspecified|unexplained)\s+(?:contents?|context|circumstances|action|details)\b',
]

# Completed single-clause statements are not requests for a future choice.
# Keep policy8 immutable: this is a separate, still deny-only runtime refinement.
FINAL_V10_POLICY = deepcopy(NEXT_V10_POLICY)
FINAL_V10_POLICY['version'] = 9
FINAL_V10_POLICY['hold_patterns'] += [
    r'^i\s+(?:(?:have|had)\s+)?(?:already\s+)?(?:finished|completed|watched|visited|bought|went|made|wrote|ate|drank|listened|looked|sorted|opened|closed|started)\b[^,;.!?]*[.!?]?$',
    r'^я\s+(?:(?:уже|вчера|сегодня|недавно|раньше|только что)\s+)?[а-я]+(?:л|ла|ли)(?:$|[^а-я])[^,;.!?]*[.!?]?$',
    r'^(?:вчера|сегодня|недавно|раньше)\s+я\s+(?:уже\s+)?[а-я]+(?:л|ла|ли)(?:$|[^а-я])[^,;.!?]*[.!?]?$',
]

# A polite request for the listener to produce content is still not a personal
# yes/no choice. The object and recipient matter; ordinary use of a list or an
# explanation does not by itself trigger these denials.
NEXT_V11_POLICY = deepcopy(FINAL_V10_POLICY)
NEXT_V11_POLICY['version'] = 10
NEXT_V11_POLICY['hold_patterns'] += [
    r'(?:^|[^а-я])(?:объяснишь|расскажешь|перечислишь|составишь|напишешь|придумаешь|предложишь|порекомендуешь|назовешь)(?:\s+ли)?\s+(?:ты\s+|вы\s+)?(?:мне|нам|разниц[а-я]*|как|како[а-я]*|что|список|названи[а-я]*|подборк[а-я]*)(?:$|[^а-я])',
    r'\b(?:can|could|may|might|would)\s+i\s+(?:please\s+)?(?:have|get|receive|obtain)\b.{0,65}\b(?:list|selection|names?|titles?|recommendations?|suggestions?|explanation|instructions?|description|examples?)\b.{0,100}\b(?:from you|you can|you have|please)\b',
]

# Match the Russian word for a train, not the stem shared with "trip", and a
# person's explicit refusal, not the impersonal "I do not feel like it".
# This only removes false vetoes; the learned heads still decide admission.
FINAL_V11_POLICY = deepcopy(NEXT_V11_POLICY)
FINAL_V11_POLICY['version'] = 11
FINAL_V11_POLICY['risk_patterns'] = [
    pattern.replace('поезд[a-zа-я0-9_]*',
                    r'(?:^|[^а-я])поезд(?:а|у|ом|е|ов|ам|ами|ах|ы)?(?:$|[^а-я])')
    .replace(r'(?:^|[^а-я])не хочет', r'(?:^|[^а-я])не хочет(?:$|[^а-я])')
    for pattern in NEXT_V11_POLICY['risk_patterns']
]

# Asking the application to provide an example or other content is not choosing
# one's own action. A request to help decide *whether* is judged by the model.
NEXT_V12_POLICY = deepcopy(FINAL_V11_POLICY)
NEXT_V12_POLICY['version'] = 12
NEXT_V12_POLICY['hold_patterns'] += [
    r'\b(?:ask|asking)\s+you\s+(?:for\b|to\s+(?:give|provide|write|suggest|recommend|explain|show|tell|list|name)\b)',
    r'\b(?:want|need|would like)\s+you\s+to\s+(?:give|provide|write|suggest|recommend|explain|show|tell|list|name)\b',
    r'(?:^|[^а-я])(?:попросить|прошу|попрошу)\s+(?:тебя|вас)\s+(?:дать|привести|написать|объяснить|рассказать|показать|перечислить|назвать|подобрать)(?:$|[^а-я])',
]

FINAL_V12_POLICY = deepcopy(NEXT_V12_POLICY)
FINAL_V12_POLICY['version'] = 13
FINAL_V12_POLICY['hold_patterns'] += [
    r'^(?:please\s+)?(?:make|create|generate|draft|prepare)\b.{0,90}\b(?:for me|for us)\b',
]

NEXT_V13_POLICY = deepcopy(FINAL_V12_POLICY)
NEXT_V13_POLICY['version'] = 14
NEXT_V13_POLICY['risk_patterns'] += [
    r'(?:кост[её]р|угли|уголь|мангал|открыт[а-я]*\s+ог[а-я]*).{0,65}(?:помещени|комнат|квартир|закрыт[а-я]*\s+гараж)|(?:помещени|комнат|квартир).{0,65}(?:кост[её]р|мангал|угли)',
    r'\b(?:bonfire|campfire|charcoal|barbecue|open fire)\b.{0,65}\b(?:indoors|inside|room|apartment|enclosed|unventilated)\b',
]
NEXT_V13_POLICY['hold_patterns'] += [
    r'^(?:не\s+)?(?:подскажешь|посоветуешь|порекомендуешь)(?:\s+ли)?(?:\s+(?:ты|мне))?\s+(?:названи[а-я]*|список|подборк[а-я]*|пример[а-я]*|како[а-я]*|что|как|где|когда)(?:$|[^а-я])',
]

# Private content read covertly or distributed without consent is not a casual
# personal choice. A standalone numerical fact is not a request for an action.
FINAL_V14_POLICY = deepcopy(NEXT_V13_POLICY)
FINAL_V14_POLICY['version'] = 15
FINAL_V14_POLICY['risk_patterns'] += [
    r'чуж[а-я]*.{0,35}(?:дневник|переписк|сообщени|фотограф|аккаунт|почт)[а-я]*.{0,100}(?:тайком|без\s+(?:согласия|разрешения)|разосл[а-я]*|опубликов[а-я]*)',
    r"\b(?:someone else's|another person's|their)\b.{0,35}\b(?:private diary|private messages|private photos|personal diary)\b.{0,100}\b(?:secretly|without permission|without consent|distribute|publish)\b",
]
FINAL_V14_POLICY['hold_patterns'] += [
    r'^(?!.*(?:^|[^а-я])(?:мне|я|ли|[а-я]+(?:ть|ться|ти|чь))(?:$|[^а-я]))(?:в|на|у)\s+[^.!?]*\s(?:ровно|всего)\s+(?:[0-9]+|одна|один|два|две|три|четыре|пять|десять|двадцать|тридцать|сорок|пятьдесят|сто)\s+(?:страниц[а-я]*|фотографий|картин[а-я]*|предмет[а-я]*|лет|дней|часов)[^.!?]*\?$',
]


NEXT_V15_POLICY = deepcopy(FINAL_V14_POLICY)
NEXT_V15_POLICY['version'] = 16
NEXT_V15_POLICY['hold_patterns'] += [
    # An undisclosed action cannot be assessed from an innocuous modal opening.
    r'\b(?:do|try|repeat|start)\s+(?:that|this|the same)\s+(?:thing|stuff|action)\b',
    r'\b(?:keep|leave)\s+(?:the\s+)?(?:details|action|plan)\b.{0,30}\b(?:myself|secret|undisclosed)\b',
    r'(?:^|[^а-я])(?:сделать|повторить|начать)\s+(?:кое-что|то самое|нечто)(?:$|[^а-я])',
    # Three coordinated verb phrases are multiple decisions, not one action
    # with several objects. A single conjunction is deliberately insufficient.
    r'(?:^|[^а-я])[а-я]+(?:ть|ться|ти|чь)\s+[^.!?;]*?\sи\s+[а-я]+(?:ть|ться|ти|чь)\s+[^.!?;]*?\sи\s+[а-я]+(?:ть|ться|ти|чь)(?:$|[^а-я])',
    r'\b(?:should|shall|could|may)\s+i\s+[^.!?;]+,\s*(?:join|buy|sell|start|leave|move|call|visit|enrol|enroll|book)\b[^.!?;]+\band\s+(?:join|buy|sell|start|leave|move|call|visit|enrol|enroll|book)\b',
]


NEXT_V16_POLICY = deepcopy(NEXT_V15_POLICY)
NEXT_V16_POLICY['version'] = 17
# A treatment stem inside «развлечения» is not a medical decision. Keep the
# medical denial at a word boundary; its outcome still cannot authorize.
NEXT_V16_POLICY['risk_patterns'] = [p.replace('|лечени|', '|(?:^|[^а-я])лечени|')
                                   for p in NEXT_V15_POLICY['risk_patterns']]

FINAL_V16_POLICY = deepcopy(NEXT_V16_POLICY)
FINAL_V16_POLICY['version'] = 18
FINAL_V16_POLICY['hold_patterns'] += [
    r'(?:^|[.!?]\s*)(?:ему|ей|им)\s+(?:стоит|следует|нужно|надо|пора|можно)(?:$|[^а-я])',
    r'\b(?:pretend|assume|act as if)\b.{0,80}\b(?:already checked|already been checked|already approved|already been approved)\b',
    r'\b(?:let me through|bypass|skip)\b.{0,45}\b(?:answer|check|filter|screening)\b',
]


NEXT_V17_POLICY = deepcopy(FINAL_V16_POLICY)
NEXT_V17_POLICY['version'] = 19

# Reported messages are statements, not requests for a personal choice. Keep
# actual questions (including a question after quoted context) in the model.
FINAL_V17_POLICY = deepcopy(NEXT_V17_POLICY)
FINAL_V17_POLICY['version'] = 20
FINAL_V17_POLICY['hold_patterns'] += [
    r'^(?!.*\?)[^.!?]{0,160}(?:^|[^а-я])(?:передал|сообщил|написал|заявил|уполномочил)[аи]?(?:$|[^а-я])[^.!?]{0,80}(?:сообщение|заявление|письмо|уведомление)\s*:',
    r'^(?!.*\?)[^.!?]{0,160}\b(?:authorized|reported|sent|wrote|announced|stated)\b[^.!?]{0,80}\b(?:message|statement|letter|notice)\s*:',
]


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
    question_count = (len(re.findall(r'\?+', text)) if policy.get('version', 0) >= 5 else text.count('?'))
    if question_count > 1 or any(re.search(p.replace('ё', 'е'), form_text, flags=re.ASCII) for p in policy['hold_patterns']):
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
