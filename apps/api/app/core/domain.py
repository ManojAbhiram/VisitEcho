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


def current_prompt(visit):
    if visit['phase'] != 'intake' or visit['questions_used'] >= 8:
        return None
    answered = {answer['prompt'] for answer in visit['intake'] if not answer['uncertain']}
    counts = {key: sum(answer['prompt'] == key for answer in visit['intake']) for key in PROMPTS}
    remaining = [key for key in PROMPTS if key not in answered]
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
    return normalized(text) in {'unsure', 'not sure', 'i don t know', 'don t know', 'maybe', 'पता नहीं', 'తెలియదు'}


def assess(item, text, mode):
    quote = normalized(text)
    exact = normalized(item['text'])
    if ambiguous(text):
        return 'uncertain', 'The patient was unsure about the confirmed instruction.'
    if mode == 'fixture' and quote == exact:
        return 'understood', 'The answer matches the confirmed instruction.'
    facts = [normalized(item[key]) for key in ('dose', 'timing', 'follow_up') if item[key]]
    if any(set(fact.split()) & set(quote.split()) for fact in facts):
        return 'partial', 'Review the exact dose, timing, or follow-up wording.'
    if mode != 'fixture' or not quote:
        return 'uncertain', 'Ask clinic staff to verify this response.'
    return 'missed', 'The answer did not contain the confirmed instruction.'


def question_item(plan, text):
    compact = normalized(text)
    query = set(compact.split())
    question_words = {'what', 'when', 'where', 'is', 'my', 'the', 'about', 'plan', 'confirm', 'remind', 'me', 'please', 'did', 'say'}
    for item in plan['items']:
        if compact in {normalized(item['id']), normalized(item['title']), normalized(item['text'])}:
            return item
        words = set(normalized(item['title']).split())
        if words and words.issubset(query) and query - words <= question_words:
            return item
    return None
