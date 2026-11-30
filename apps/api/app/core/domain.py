import re
import unicodedata
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


Language = Literal['en', 'hi', 'te']
Speaker = Literal['patient', 'caregiver']
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]

PROMPTS = {
    'complaint': ('What brings you to the clinic today?', 'आज आप क्लिनिक क्यों आए हैं?', 'ఈ రోజు మీరు క్లినిక్‌కు ఎందుకు వచ్చారు?'),
    'duration': ('When did it start?', 'यह कब शुरू हुआ?', 'ఇది ఎప్పుడు మొదలైంది?'),
    'severity': ('How severe is it right now?', 'अभी यह कितना गंभीर है?', 'ఇప్పుడు ఇది ఎంత తీవ్రంగా ఉంది?'),
    'symptoms': ('Are you having any other symptoms?', 'क्या आपको कोई और लक्षण हैं?', 'మీకు ఇంకేమైనా లక్షణాలు ఉన్నాయా?'),
    'medicines': ('Are you taking any medicines?', 'क्या आप कोई दवा ले रहे हैं?', 'మీరు ఏమైనా మందులు తీసుకుంటున్నారా?'),
    'allergies': ('Do you have any allergies?', 'क्या आपको कोई एलर्जी है?', 'మీకు ఏమైనా అలెర్జీలు ఉన్నాయా?'),
    'conditions': ('Do you have any ongoing health conditions?', 'क्या आपको कोई पुरानी स्वास्थ्य समस्या है?', 'మీకు దీర్ఘకాలిక ఆరోగ్య సమస్యలు ఏమైనా ఉన్నాయా?'),
}
LANGUAGES = {'en': 0, 'hi': 1, 'te': 2}
CONSENT = (
    'VisitEcho shares your answers with clinic staff and lets you replay the plan they confirm. Do you agree?',
    'VisitEcho आपके जवाब क्लिनिक के कर्मचारियों को भेजता है और उनकी पुष्टि की गई योजना आपको फिर से सुनाता है। क्या आप सहमत हैं?',
    'VisitEcho మీ సమాధానాలను క్లినిక్ సిబ్బందికి పంపుతుంది. వారు నిర్ధారించిన ప్రణాళికను మీరు మళ్లీ వినవచ్చు. మీరు అంగీకరిస్తున్నారా?',
)
URGENT = ('Please tell the nurse now.', 'कृपया अभी नर्स को बताएं।', 'దయచేసి ఇప్పుడే నర్సుకు చెప్పండి.')
CONTACT = ('Please contact the clinic about this question.', 'इस सवाल के बारे में कृपया क्लिनिक से संपर्क करें।', 'ఈ ప్రశ్న గురించి దయచేసి క్లినిక్‌ను సంప్రదించండి.')
REPEAT = (
    'Listen to or read this clinic instruction again, then repeat it in your own words.',
    'क्लिनिक के इस निर्देश को फिर से सुनें या पढ़ें, फिर इसे अपने शब्दों में दोहराएँ।',
    'క్లినిక్ ఇచ్చిన ఈ సూచనను మళ్లీ వినండి లేదా చదవండి. తర్వాత మీ మాటల్లో చెప్పండి.',
)
FIXTURE_ANSWERS = dict(zip(PROMPTS, ('A mild cough', 'Three days', 'Mild', 'No other symptoms', 'None', 'None', 'None')))
FIXTURE_TRANSLATIONS = {
    'నాకు మూడు రోజులుగా mild cough ఉంది': 'I have had a mild cough for three days.',
    'मुझे तीन दिनों से mild cough है': 'I have had a mild cough for three days.',
    'నాకు खांसी है for three days': 'I have had a cough for three days.',
    'सांस लेने में दिक्कत है': 'I am having trouble breathing.',
    'ఊపిరి ఆడటం లేదు': 'I cannot breathe.',
}


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Login(Input):
    password: Annotated[str, Field(min_length=1, max_length=256)]


class Invitation(Input):
    name: OptionalText = ''
    assisted: bool = False


class Consent(Input):
    action: Literal['accept', 'decline']
    language: Language = 'en'
    method: Literal['tap', 'voice'] = 'tap'
    person: Speaker = 'patient'
    operation_id: OptionalText | None = None


class Intake(Input):
    text: RequiredText
    prompt: OptionalText | None = None
    operation_id: OptionalText | None = None
    speech_id: OptionalText | None = None
    language: Language | None = None
    speaker: Speaker = 'patient'
    source: OptionalText | None = None
    transcript: RequiredText | None = None


class Handoff(Input):
    action: Literal['acknowledge', 'resume', 'consult']


class PlanItem(Input):
    id: OptionalText = ''
    title: OptionalText = ''
    source: OptionalText = ''
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=495)]
    dose: OptionalText = ''
    timing: OptionalText = ''
    follow_up: OptionalText = ''
    critical: bool = False


class Version(Input):
    version: Annotated[int, Field(ge=1)] | None = None


class Plan(Version):
    action: Literal['save', 'confirm']
    items: list[PlanItem] | None = Field(default=None, max_length=5)
    language: Language | None = None


class TeachBack(Version):
    text: RequiredText
    item_id: OptionalText | None = None
    operation_id: OptionalText | None = None
    speech_id: OptionalText | None = None
    language: Language | None = None
    source: OptionalText | None = None
    transcript: RequiredText | None = None
    speaker: Speaker = 'patient'


class Resolution(Version):
    reason: RequiredText
    outcome: Literal['understood', 'manual'] = 'manual'
    target: Literal['teach-back', 'question'] | None = None


class Share(Input):
    action: Literal['create', 'revoke']


class Delete(Input):
    confirm: Literal[True]


class Question(Version):
    text: RequiredText
    context: Literal['clinic', 'home'] = 'clinic'
    request_staff: bool = False


def timestamp(**offset):
    return (datetime.now(UTC) + timedelta(**offset)).isoformat(timespec='milliseconds')


def new_teach_back(plan=None):
    return {
        'attempts': [], 'results': [], 'repeat_count': 0,
        'current_item_id': plan['items'][0]['id'] if plan else None,
        'review_required': False, 'resolution': None,
    }


def new_visit(invitation, consent):
    time = timestamp()
    return {
        'id': invitation['id'], 'reference': invitation['reference'], 'name': '', 'assisted': bool(invitation['assisted']),
        'created_at': time, 'updated_at': time, 'priority_at': time,
        'language': consent.language, 'prompt_language': consent.language,
        'phase': 'intake', 'state_revision': 0, 'questions_used': 0,
        'intake': [], 'alert': None, 'operations': {}, 'draft': None, 'plan': None,
        'plans': [], 'teach_back': new_teach_back(), 'share': None, 'staff_question': None,
        'consent': {'person': consent.person, 'method': consent.method, 'prompt_version': '1', 'time': time},
    }


def status(visit):
    if visit['alert'] and visit['alert']['status'] in ('open', 'acknowledged'):
        return 'urgent'
    if visit['teach_back']['review_required'] or visit['staff_question']:
        return 'review'
    return visit['phase']


def priority(visit):
    return {'urgent': 0, 'review': 1}.get(status(visit), 2)


def intake_slot_sources(visit):
    """Read grounded intake evidence or direct answers saved before slot evidence was introduced."""
    sources = {}
    for turn, answer in enumerate(visit.get('intake', []), start=1):
        prompt = answer.get('prompt')
        original = answer.get('text', '')
        evidence = answer.get('slot_evidence', {prompt: original})
        direct = evidence.get(prompt)
        if prompt in PROMPTS and (answer.get('uncertain') or not direct or direct not in original):
            sources[prompt] = (turn, answer, original, True)
        for slot, quote in evidence.items():
            if slot in PROMPTS and isinstance(quote, str) and quote.strip() and quote in original:
                if slot == prompt:
                    if not answer.get('uncertain'):
                        sources[slot] = (turn, answer, quote, False)
                else:
                    previous = sources.get(slot)
                    conflicting = bool(previous and (previous[3] or normalized(previous[2]) != normalized(quote)))
                    sources[slot] = (turn, answer, quote, conflicting)
    return sources


def missing_intake_fields(visit):
    sources = intake_slot_sources(visit)
    return [key for key in PROMPTS if key not in sources or sources[key][3]]


def current_prompt(visit):
    if visit['phase'] != 'intake' or visit['questions_used'] >= 8:
        return None
    counts = {key: sum(answer['prompt'] == key for answer in visit['intake']) for key in PROMPTS}
    remaining = missing_intake_fields(visit)
    if not remaining:
        return None
    key = min(remaining, key=counts.get)
    language = visit['prompt_language']
    return {
        'id': key, 'text': PROMPTS[key][LANGUAGES[language]], 'language': language,
        'number': visit['questions_used'] + 1, 'total': 8,
        'translations': {code: PROMPTS[key][index] for code, index in LANGUAGES.items()},
    }


def normalized(value):
    value = unicodedata.normalize('NFKC', value).casefold()
    return ' '.join(''.join(ch if ch.isalnum() or unicodedata.category(ch).startswith('M') else ' ' for ch in value).split())


def text_language(value):
    counts = {'hi': 0, 'te': 0, 'en': 0}
    for ch in value:
        if not ch.isalpha():
            continue
        point = ord(ch)
        if 0x0900 <= point <= 0x097F:
            counts['hi'] += 1
        elif 0x0C00 <= point <= 0x0C7F:
            counts['te'] += 1
        elif ch.isascii():
            counts['en'] += 1
    candidates = {code for code, count in counts.items() if count}
    if len(candidates) == 1:
        return candidates.pop()
    if counts['hi'] and counts['te']:
        return None
    for code, count in counts.items():
        if count > 0.75 * sum(counts.values()):
            return code
    return None


# Synthetic fixture rules only. A match prompts human review and produces no diagnosis.
URGENT_RULES = (
    'cannot breathe', 'can t breathe', 'difficulty breathing', 'trouble breathing', 'shortness of breath',
    'chest pain', 'chest pressure', 'heavy bleeding', 'uncontrolled bleeding', 'bleeding will not stop',
    'passed out', 'unconscious', 'seizure', 'swollen tongue', 'face drooping', 'kill myself', 'hurt myself',
    'सांस नहीं', 'साँस नहीं', 'सांस लेने में दिक्कत', 'सीने में दर्द', 'बहुत खून', 'बेहोश',
    'ఊపిరి ఆడటం లేదు', 'శ్వాస తీసుకోవడం కష్టం', 'ఛాతి నొప్పి', 'ఛాతీలో నొప్పి', 'రక్తస్రావం ఆగడం లేదు',
)


def urgent_match(text):
    clauses = re.split(r'[,.;!?।]|\b(?:but|however|though|and (?:i|they|now))\b', text.casefold())
    for clause in clauses:
        words = normalized(clause)
        for rule in URGENT_RULES:
            matches = re.search(r'(?<!\S)' + re.escape(rule) + r'(?!\S)', words)
            if not matches:
                continue
            prefix = words[:matches.start()].split()[-5:]
            suffix = words[matches.end():].split()[:3]
            uncertain = {'maybe', 'sure', 'possibly', 'think', 'शायद', 'బహుశా'}.intersection(prefix)
            negated = {'no', 'denies', 'deny', 'without', 'not', 'never', 'नहीं', 'లేదు'}.intersection(prefix)
            negated = negated or suffix[:2] in (['नहीं', 'है'], ['not', 'present']) or suffix[:1] == ['లేదు']
            if uncertain or not negated:
                return True
    return False


def ambiguous(text):
    words = normalized(text)
    return bool(re.search(
        r'(?<!\S)(?:unsure|not sure|don t know|do not know|can t remember|cannot remember|'
        r'maybe|perhaps|possibly|i think|पता नहीं|शायद|తెలియదు|బహుశా)(?!\S)', words,
    ))


def _teach_back_words(value):
    # Keep internal punctuation, including decimals, fractions, and ranges.
    words = ' '.join(unicodedata.normalize('NFC', value).casefold().split()).rstrip('.!?।')
    words = re.sub(r'^i (?:will |am going to )', '', words)
    aliases = (
        (r'\bpills?\b', lambda match: 'tablets' if match[0] == 'pills' else 'tablet'),
        (r'\btwo(?= tablets?\b)', '2'), (r'\bone(?= tablets?\b)', '1'),
        (r'\btwice a day\b', 'twice daily'), (r'\bonce a day\b', 'once daily'),
        (r'\bafter (?:eating|food)\b', 'after meals'),
        (r'^come back\b', 'return'), (r'\b(\d{1,2}) in the morning\b', r'\1 am'),
        (r'\b(\d{1,2}) a\.m\.?', r'\1 am'), (r'\b(\d{1,2}) p\.m\.?', r'\1 pm'),
        (r'\b(?:my|your) visit card\b', 'visit card'),
    )
    for pattern, replacement in aliases:
        words = re.sub(pattern, replacement, words)
    return words


def _partial_teach_back(item, quote):
    confirmed = _teach_back_words(item['text'])
    details = [_teach_back_words(item.get(key, '')) for key in ('dose', 'timing', 'follow_up')]
    details.extend(re.findall(
        r'\b(?:once daily|twice daily|before meals|after meals|monday|tuesday|wednesday|thursday|'
        r'friday|saturday|sunday|\d{1,2}(?::\d{2})? [ap]m|visit card)\b', confirmed,
    ))
    return any(detail and re.search(r'(?<!\w)' + re.escape(detail) + r'(?!\w)', quote) for detail in details)


def assess(item, text, mode):
    if ambiguous(text):
        return 'uncertain', 'The patient was unsure about the confirmed instruction.'
    if mode != 'fixture':
        return 'uncertain', 'Ask clinic staff to verify this response.'
    quote = _teach_back_words(text)
    exact = _teach_back_words(item['text'])
    details = [_teach_back_words(item.get(key, '')) for key in ('dose', 'timing', 'follow_up')]
    if quote and quote == exact and all(not detail or re.search(r'(?<!\w)' + re.escape(detail) + r'(?!\w)', quote) for detail in details):
        return 'understood', 'The answer matches the confirmed instruction.'
    if _partial_teach_back(item, quote):
        return 'partial', 'Some confirmed details were present. Review the complete instruction.'
    if not quote:
        return 'uncertain', 'Ask clinic staff to verify this response.'
    return 'missed', 'The answer did not contain the confirmed instruction.'


_FOLLOW_UP_QUESTION = re.compile(
    r'(?:when (?:am i due back|(?:do|should) i (?:return|come back))|'
    r'what (?:day|time) (?:is (?:my|the) (?:follow up|appointment)|should i (?:return|come back))|'
    r'मुझे कब वापस आना है|నేను ఎప్పుడు తిరిగి రావాలి)'
)


def question_candidates(plan, text):
    """Only accept grounded references in complete replay question forms."""
    query = normalized(text)
    if re.match(r'^(?:can|could|should|may|must|do) (?:i|we)\b', query):
        return []
    candidates = []
    for item in plan['items']:
        title = normalized(item.get('title', ''))
        references = {normalized(item['id']), title, normalized(item['text'])} - {''}
        if query in references:
            candidates.append(item)
        elif _FOLLOW_UP_QUESTION.fullmatch(query) and (item.get('follow_up') or title in {'follow up', 'return visit', 'appointment'}):
            candidates.append(item)
        elif title and _named_replay_question(item, query, title):
            candidates.append(item)
    return candidates


def _named_replay_question(item, query, title):
    target = re.escape(title)
    if re.fullmatch(rf'(?:what is (?:my|the)|(?:please )?remind me (?:of|about)|replay) {target}', query):
        return True
    if item.get('dose') and re.fullmatch(rf'what dose of {target} did (?:the clinic|my doctor) say', query):
        return True
    return bool(item.get('timing') and re.fullmatch(rf'when did (?:the clinic|my doctor) say to take {target}', query))


def question_item(plan, text):
    candidates = question_candidates(plan, text)
    return candidates[0] if len(candidates) == 1 else None
