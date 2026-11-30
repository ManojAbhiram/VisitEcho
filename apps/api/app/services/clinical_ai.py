import json
import os
import re
import httpx

from ..core import domain as d


_DURATION_RE = re.compile(
    r'\b(\d+|one|two|three|four|five|six|seven|ten|few|several|a couple of)\s+'
    r'(day|days|week|weeks|month|months|hour|hours|दिन|दिनों|రోజు|రోజులు|రోజులుగా|వారం)\b',
    re.IGNORECASE,
)
_SEVERITY_WORDS = {
    'mild': 'Mild',
    'moderate': 'Moderate',
    'severe': 'Severe',
    'bad': 'Severe',
    'worse': 'Severe',
    'light': 'Mild',
    'हल्का': 'Mild',
    'तेज': 'Severe',
    'గట్టిగా': 'Severe',
    'కొంచెం': 'Mild',
}


class ClinicalAI:
    """Clinical NLP service with optional LLM backing and deterministic local fallback."""

    def __init__(self, api_key='', provider='', model=''):
        self.api_key = api_key or os.getenv('VISITECHO_LLM_API_KEY', '')
        self.provider = provider or os.getenv('VISITECHO_LLM_PROVIDER', 'gemini')
        self.model = model or os.getenv('VISITECHO_LLM_MODEL', 'gemini-2.5-flash')

    def _call_llm_json(self, system_prompt: str, user_prompt: str) -> dict | None:
        if not self.api_key or self.provider != 'gemini':
            return None
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent'
        try:
            resp = httpx.post(
                url,
                params={'key': self.api_key},
                json={
                    'contents': [{'role': 'user', 'parts': [{'text': f'{system_prompt}\n\n{user_prompt}'}]}],
                    'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.1},
                },
                timeout=4.0,
            )
            resp.raise_for_status()
            body = resp.json()
            text = body['candidates'][0]['content']['parts'][0]['text']
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else None
        except (httpx.HTTPError, KeyError, IndexError, ValueError, TypeError):
            return None

    def extract_intake_slots(self, text: str, current_prompt_id: str, existing_intake: list[dict]) -> dict[str, str]:
        """Extract one or more clinical intake slots from a single patient utterance."""
        slots: dict[str, str] = {}
        if not text or not text.strip():
            return slots

        # Optional LLM extraction
        llm = self._call_llm_json(
            'Extract only explicitly stated clinical intake slots as JSON keys from: '
            'complaint, duration, severity, symptoms, medicines, allergies, conditions. '
            'Keep values concise and faithful to the patient words. Omit unstated keys.',
            f'Current question: {current_prompt_id}\nPatient utterance: {text}',
        )
        if llm:
            for key in d.PROMPTS:
                val = llm.get(key)
                if isinstance(val, str) and val.strip():
                    slots[key] = val.strip()
            if slots:
                return slots

        # Deterministic local slot extraction
        slots[current_prompt_id] = text.strip()
        lowered = text.casefold()
        if current_prompt_id == 'complaint':
            dur_match = _DURATION_RE.search(text)
            if dur_match and not any(a.get('prompt') == 'duration' for a in existing_intake):
                slots['duration'] = dur_match.group(0).strip()
            for word, label in _SEVERITY_WORDS.items():
                if re.search(rf'\b{re.escape(word)}\b', lowered) and not any(a.get('prompt') == 'severity' for a in existing_intake):
                    slots['severity'] = label
                    break
        return slots

    def evaluate_teach_back(self, item: dict, quote: str, mode: str, language: str = 'en') -> tuple[str, str, str | None]:
        status, reason = d.assess(item, quote, mode)
        return status, reason, item['text'] if status != 'understood' else None

    def answer_plan_question(self, plan: dict, query_text: str, language: str = 'en') -> tuple[str, dict | None]:
        item = d.question_item(plan, query_text)
        if item:
            return item['text'], item
        return d.CONTACT[d.LANGUAGES.get(language, 0)], None


def build_doctor_summary(visit: dict) -> dict:
    """Build a structured clinician summary from patient-reported intake and alerts."""
    slots = {}
    uncertain_fields = []
    for entry in visit.get('intake', []):
        prompt_id = entry.get('prompt', 'note')
        slots[prompt_id] = {
            'label': prompt_id.replace('_', ' ').title(),
            'text': entry.get('text', ''),
            'transcript': entry.get('transcript'),
            'translation': entry.get('translation'),
            'language': entry.get('language', visit.get('language', 'en')),
            'uncertain': bool(entry.get('uncertain')),
            'speaker': entry.get('speaker', 'patient'),
        }
        if entry.get('uncertain'):
            uncertain_fields.append(prompt_id)

    for slot_key, slot_val in (visit.get('extracted_slots') or {}).items():
        if slot_key not in slots and slot_val:
            slots[slot_key] = {
                'label': slot_key.replace('_', ' ').title(),
                'text': slot_val,
                'transcript': None,
                'translation': None,
                'language': visit.get('language', 'en'),
                'uncertain': True,
                'speaker': None,
            }

    return {
        'disclaimer': 'Patient-reported information, not a diagnosis.',
        'urgent': bool(visit.get('alert') and visit['alert'].get('status') != 'resolved'),
        'alert_reason': visit['alert'].get('reason') if visit.get('alert') else None,
        'slots': slots,
        'uncertain_fields': uncertain_fields,
    }
