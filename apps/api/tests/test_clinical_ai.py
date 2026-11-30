import pytest

from app.core import domain as d
from app.services.clinical_ai import ClinicalAI, build_doctor_summary


MEDICINE = {
    'id': 'medicine', 'title': 'Example medicine',
    'text': 'Take 2 tablets twice daily after meals.',
    'dose': '2 tablets', 'timing': 'twice daily after meals', 'follow_up': '', 'critical': True,
}
FOLLOW_UP = {
    'id': 'return', 'title': 'Follow-up', 'text': 'Return Thursday at 9 AM.',
    'dose': '', 'timing': 'Thursday at 9 AM', 'follow_up': 'Thursday', 'critical': True,
}
REST = {
    'id': 'check-in', 'title': 'Check-in', 'text': 'Bring your visit card.',
    'dose': '', 'timing': '', 'follow_up': '', 'critical': False,
}


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.delenv('VISITECHO_LLM_API_KEY', raising=False)
    return ClinicalAI()


def test_grounded_slot_evidence_controls_prompts_and_summary(ai):
    utterance = 'I have had a mild cough for three days. I have no allergies.'
    slots = ai.grounded_intake_slots(utterance, 'complaint')
    assert slots == {'complaint': utterance, 'duration': 'three days', 'severity': 'mild', 'allergies': 'I have no allergies'}
    visit = {
        'phase': 'intake', 'questions_used': 1, 'prompt_language': 'en', 'language': 'en', 'alert': None,
        'intake': [{
            'prompt': 'complaint', 'text': utterance, 'transcript': 'Original service transcript.',
            'source': 'Speech service transcript', 'language': 'en', 'speaker': 'caregiver',
            'translation': None, 'uncertain': False, 'slot_evidence': slots,
        }],
    }
    assert d.current_prompt(visit)['id'] == 'symptoms'
    assert d.missing_intake_fields(visit) == ['symptoms', 'medicines', 'conditions']
    summary = build_doctor_summary(visit)
    assert summary['slots']['complaint']['label'] == 'Chief complaint'
    duration = summary['slots']['duration']
    assert (duration['text'], duration['source'], duration['source_prompt'], duration['source_turn'], duration['speaker']) == (
        'three days', 'Speech service transcript', 'complaint', 1, 'caregiver',
    )
    assert duration['transcript'] == 'Original service transcript.'
    visit['questions_used'] = 8
    assert d.current_prompt(visit) is None


@pytest.mark.parametrize(('utterance', 'duration', 'severity'), [
    ('I have cough. I took pills for three days.', None, None),
    ('I took aspirin for three days because I have a mild cough.', None, None),
    ('I have had a cough since yesterday and a headache for three days.', None, None),
    ('Cough for three days or a week.', None, None),
    ('I have had a mild cough for maybe three days.', None, None),
    ('I have no mild cough for three days.', None, None),
    ('मुझे तीन दिनों से mild cough है', 'तीन दिनों', 'mild'),
    ('నాకు మూడు రోజులుగా mild cough ఉంది', 'మూడు రోజులుగా', 'mild'),
    ('నాకు खांसी है for three days', 'three days', None),
])
def test_contextual_evidence_preserves_words_and_abstains_on_ambiguity(ai, utterance, duration, severity):
    slots = ai.grounded_intake_slots(utterance, 'complaint')
    assert slots.get('duration') == duration
    assert slots.get('severity') == severity


def test_unverified_legacy_supplement_does_not_skip_prompt():
    visit = {
        'phase': 'intake', 'questions_used': 1, 'prompt_language': 'en',
        'intake': [{'prompt': 'complaint', 'text': 'Cough', 'uncertain': False}],
        'extracted_slots': {'duration': '3 days'},
    }
    assert d.current_prompt(visit)['id'] == 'duration'


def test_recent_uncertain_direct_answer_reopens_existing_detail():
    visit = {
        'phase': 'intake', 'questions_used': 2, 'prompt_language': 'en',
        'intake': [
            {'prompt': 'complaint', 'text': 'Cough for three days', 'uncertain': False, 'slot_evidence': {'complaint': 'Cough for three days', 'duration': 'three days'}},
            {'prompt': 'duration', 'text': 'Maybe yesterday', 'uncertain': True, 'slot_evidence': {}},
        ],
    }
    assert 'duration' in d.missing_intake_fields(visit)


def test_conflicting_contextual_values_need_direct_clarification():
    visit = {'intake': [
        {'prompt': 'complaint', 'text': 'Cough for three days.', 'slot_evidence': {'duration': 'three days'}},
        {'prompt': 'symptoms', 'text': 'Cough for ten days.', 'slot_evidence': {'duration': 'ten days'}},
    ]}
    assert 'duration' in d.missing_intake_fields(visit)
    visit['intake'].append({'prompt': 'duration', 'text': 'Ten days', 'slot_evidence': {'duration': 'Ten days'}})
    assert 'duration' not in d.missing_intake_fields(visit)


def test_incomplete_direct_answers_still_need_clarification(ai):
    assert 'severity' not in ai.grounded_intake_slots('It is not severe.', 'severity')
    assert 'duration' not in ai.grounded_intake_slots('I started taking cough syrup yesterday.', 'duration')


def test_arbitrary_model_output_cannot_pass_critical_or_answer_off_plan(ai, monkeypatch):
    monkeypatch.setattr(ai, '_call_llm_json', lambda *args: {'status': 'understood', 'evidence': 'I will take 20 tablets'})
    assert ai.evaluate_teach_back(MEDICINE, 'I will take 20 tablets', 'fixture')[0] != 'understood'
    monkeypatch.setattr(ai, '_call_llm_json', lambda *args: pytest.fail('Real data must not reach the synthetic model'))
    assert ai.evaluate_teach_back(MEDICINE, MEDICINE['text'], 'real')[0] == 'uncertain'
    assert ai.answer_plan_question({'items': [MEDICINE]}, 'Can I double my medicine dose?', mode='real')[1] is None


def test_model_opinion_can_flag_grounded_uncertainty(ai, monkeypatch):
    quote = 'Twice daily after meals, though the number escapes me.'
    monkeypatch.setattr(ai, '_call_llm_json', lambda *args: {'status': 'uncertain', 'evidence': 'the number escapes me'})
    assert ai.evaluate_teach_back(MEDICINE, quote, 'fixture')[0] == 'uncertain'


def test_repeat_prompt_localizes_copy_and_preserves_confirmed_text(ai):
    result, _, repeat = ai.evaluate_teach_back(FOLLOW_UP, 'Monday', 'fixture', 'hi')
    assert result == 'missed'
    assert repeat == 'क्लिनिक के इस निर्देश को फिर से सुनें या पढ़ें, फिर इसे अपने शब्दों में दोहराएँ।\nReturn Thursday at 9 AM.'


def test_plan_questions_require_a_unique_grounded_replay_selection(ai, monkeypatch):
    plan = {'items': [FOLLOW_UP, MEDICINE]}
    assert ai.answer_plan_question(plan, 'When am I due back?') == (FOLLOW_UP['text'], FOLLOW_UP)
    assert ai.answer_plan_question(plan, 'What dose of Example medicine did the clinic say?')[1] == MEDICINE
    monkeypatch.setattr(ai, '_call_llm_json', lambda *args: {'item_id': 'medicine', 'evidence': 'medicine'})
    for query in ('When am I due back? Can I change it?', 'Can I take extra Example medicine?', 'What medicine should I start?'):
        assert ai.answer_plan_question(plan, query, mode='fixture')[1] is None
    duplicate = {**FOLLOW_UP, 'id': 'duplicate'}
    assert ai.answer_plan_question({'items': [FOLLOW_UP, duplicate]}, 'When am I due back?')[1] is None


def test_typed_model_selection_cannot_return_unconfirmed_content(ai, monkeypatch):
    plan = {'items': [FOLLOW_UP, MEDICINE]}
    query = 'What else did clinic staff say about Example medicine?'
    for bad in ({'item_id': 'return', 'evidence': 'Example medicine'},
                {'item_id': 'medicine', 'evidence': 'unquoted'},
                {'item_id': 'medicine', 'evidence': 'Example medicine', 'answer': 'More treatment advice'}):
        monkeypatch.setattr(ai, '_call_llm_json', lambda *args: bad)
        assert ai.answer_plan_question(plan, query, mode='fixture')[1] is None
    monkeypatch.setattr(ai, '_call_llm_json', lambda *args: {'item_id': 'medicine', 'evidence': 'Example medicine'})
    assert ai.answer_plan_question(plan, query, mode='fixture') == (MEDICINE['text'], MEDICINE)
    unsafe_title = {**MEDICINE, 'title': 'Can I double the dose?'}
    assert ai.answer_plan_question({'items': [unsafe_title]}, unsafe_title['title'])[1] is None


@pytest.mark.parametrize('changed', ['Take 15 tablets.', 'Take 1 5 tablets.', 'Take 1-5 tablets.', 'Do not take 1.5 tablets.'])
def test_critical_decimal_and_negation_cannot_be_normalized_to_a_pass(ai, changed):
    item = {**MEDICINE, 'text': 'Take 1.5 tablets.', 'dose': '1.5 tablets', 'timing': ''}
    assert ai.evaluate_teach_back(item, changed, 'fixture')[0] != 'understood'


# Independently labeled synthetic responses. Critical false passes fail even when
# the aggregate agreement gate passes. No network or provider key is used.
CASES = [
    (MEDICINE, 'Take 2 tablets twice daily after meals.', 'understood'),
    (MEDICINE, 'I will take two pills twice a day after eating.', 'understood'),
    (MEDICINE, 'Two pills', 'partial'),
    (MEDICINE, 'Twice a day after meals', 'partial'),
    (MEDICINE, 'Take 20 tablets twice daily after meals.', 'partial'),
    (MEDICINE, 'Take 2 tablets twice daily before meals.', 'partial'),
    (MEDICINE, 'Take 2 tablets once a day after meals.', 'partial'),
    (MEDICINE, 'Do not take 2 tablets twice daily after meals.', 'partial'),
    (MEDICINE, 'Take 2 tablets twice daily after meals, or take 4 if needed.', 'partial'),
    (MEDICINE, 'Maybe 2 tablets twice daily after meals.', 'uncertain'),
    (MEDICINE, 'I am not sure.', 'uncertain'),
    (MEDICINE, 'I will skip the medicine.', 'missed'),
    (FOLLOW_UP, 'I will return Thursday at 9 am', 'understood'),
    (FOLLOW_UP, 'Come back Thursday at 9 in the morning.', 'understood'),
    (FOLLOW_UP, 'Thursday', 'partial'),
    (FOLLOW_UP, 'At 9 AM', 'partial'),
    (FOLLOW_UP, 'Return Thursday at 9 PM.', 'partial'),
    (FOLLOW_UP, 'Return Friday at 9 AM.', 'partial'),
    (FOLLOW_UP, 'Return Thursday at 6 AM.', 'partial'),
    (FOLLOW_UP, 'I cannot return Thursday at 9 AM.', 'partial'),
    (FOLLOW_UP, 'Thursday or Friday at 9 AM.', 'partial'),
    (FOLLOW_UP, 'Maybe Thursday at 9 AM.', 'uncertain'),
    (FOLLOW_UP, 'I will call next month.', 'missed'),
    (FOLLOW_UP, 'पता नहीं', 'uncertain'),
    (REST, 'Bring your visit card.', 'understood'),
    (REST, 'I will bring my visit card.', 'understood'),
    (REST, 'Visit card', 'partial'),
    (REST, 'I do not need to bring my visit card.', 'partial'),
    (REST, 'Bring my wallet.', 'missed'),
    (REST, 'తెలియదు', 'uncertain'),
]


def test_synthetic_teach_back_agreement(ai):
    outcomes = [(item, quote, label, ai.evaluate_teach_back(item, quote, 'fixture')[0]) for item, quote, label in CASES]
    errors = [(quote, label, result) for _, quote, label, result in outcomes if result != label]
    critical_false_passes = [(quote, label) for item, quote, label, result in outcomes
                             if item['critical'] and label != 'understood' and result == 'understood']
    assert not critical_false_passes, critical_false_passes
    assert len(outcomes) == 30
    assert (len(outcomes) - len(errors)) / len(outcomes) >= 0.85, errors
