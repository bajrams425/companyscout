"""Contact-blind national audit selection on synthetic fixtures only."""
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import random

import pytest


@pytest.fixture(scope='module')
def audit():
    path = Path('/scripts/national-manual-audit.py')
    if not path.exists():
        path = Path(__file__).resolve().parents[3] / 'scripts/national-manual-audit.py'
    spec = importlib.util.spec_from_file_location('national_manual_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def company(number, state='A', outcome='qualified', profiles=None, **extra):
    return {'run_id': 'run-' + state, 'snapshot_id': 'snapshot-' + str(number),
            'company_id': 'company-' + str(number), 'state': state, 'outcome': outcome,
            'page_count': 1, 'profiles': profiles or ['IT consulting'], **extra}


def test_contact_blind_selection_is_reproducible_across_all_states(audit):
    states = ['State' + str(i) for i in range(16)]
    rows = [company(i * 100 + j, state, outcome)
            for i, state in enumerate(states) for j, outcome in enumerate(['qualified'] * 3 + ['needs_review'] * 3)]
    first = audit.select_cases(rows, states, ['IT consulting'], 'frozen seed')
    random.Random(123).shuffle(rows)
    for row in rows:
        row.update(email='complete@example.org', people=['Imaginary Person'], generated_suggestions=True)
    second = audit.select_cases(rows, list(reversed(states)), ['IT consulting'], 'frozen seed')
    assert len(first['selected']) == len(second['selected']) == 32
    assert [r['company_id'] for r in first['selected']] == [r['company_id'] for r in second['selected']]
    assert not first['unavailable_state_outcome_slots']


def test_missing_source_and_state_outcome_slots_remain_unavailable(audit):
    rows = [company(1), company(2, outcome='needs_review', page_count=0),
            company(3, state='B', outcome='excluded'), company(4, state='B', page_count=None)]
    result = audit.select_cases(rows, ['A', 'B'], ['IT consulting'], 'seed')
    assert len(result['selected']) == 1
    assert len(result['unavailable_state_outcome_slots']) == 3


def test_profile_supplement_uses_only_observed_profiles_without_email_filters(audit):
    rows = [company(1, profiles=['IT consulting']), company(2, outcome='needs_review', profiles=['IT consulting']),
            company(3, profiles=['Marketing services', 'Business consulting'])]
    result = audit.select_cases(rows, ['A'], ['IT consulting', 'Marketing services', 'Business consulting', 'Industrial'], 'seed')
    assert {profile for r in result['selected'] for profile in r['profiles']} >= {'IT consulting', 'Marketing services', 'Business consulting'}
    assert result['unavailable_profiles'] == ['Industrial']
    assert result['profile_supplement_count'] <= 1
    assert len({r['company_id'] for r in result['selected']}) == len(result['selected'])


def test_same_company_id_is_not_selected_twice_across_states(audit):
    rows = [company(1), company(1, state='B'), company(2, state='B', outcome='needs_review')]
    result = audit.select_cases(rows, ['A', 'B'], [], 'seed')
    assert len(result['selected']) == 2
    assert any(slot['state'] == 'B' and slot['outcome'] == 'qualified' for slot in result['unavailable_state_outcome_slots'])


def test_capture_link_uses_source_ids_and_candidate_uuid_generation(audit):
    rows = [company(1, candidate_ids=['merged-secondary'])]
    candidates = [{'id': 'uuid-with-hyphens', 'run_id': 'run-A', 'source_id': 'primary', 'source_ids': ['merged-secondary']}]
    captures = [{'run_id': 'run-A', 'module': 'app.crawler', 'candidate_generation_token': 'uuid-with-hyphens-2', 'path': 'correct'},
                {'run_id': 'other', 'module': 'app.crawler', 'candidate_generation_token': 'uuid-with-hyphens-2', 'path': 'wrong'},
                {'run_id': 'run-A', 'module': 'app.discovery', 'candidate_generation_token': 'discovery', 'path': 'discovery'}]
    assert [r['path'] for r in audit.link_captures(rows, candidates, captures)[0]['source_captures']] == ['correct']


def test_targeted_diagnostic_is_separate_bounded_unique_and_value_blind(audit):
    frame = [company(i) for i in range(40)]
    people = []
    for i in range(40):
        people.append({'run_id': 'run-A', 'snapshot_id': 'snapshot-' + str(i), 'company_id': 'company-' + str(i),
                       'person_id': 'p-' + str(i), 'is_relevant_decision_maker': True,
                       'email_classification': 'publicly_attributed_work_email' if i < 25 else 'generated_unverified',
                       'name': 'Not selection input', 'individual_email': 'never-shown@example.org'})
    people.append(dict(people[0], email_classification='generated_unverified'))
    result = audit.targeted_cases(people, frame, 'diagnostic seed')
    assert result['counts']['publicly_attributed_work_email']['selected_people'] == 20
    assert result['counts']['generated_unverified']['selected_people'] == 10
    assert len(result['selected']) == 30
    assert len({(r['company_id'], r['person_id']) for r in result['selected']}) == 30
    assert all('name' not in row and 'individual_email' not in row for row in result['selected'])
    reversed_result = audit.targeted_cases(list(reversed(people)), frame, 'diagnostic seed')
    assert result == reversed_result


def test_targeted_missing_claims_are_not_invented_and_unrelated_snapshots_are_excluded(audit):
    person = {'run_id': 'elsewhere', 'snapshot_id': 'snapshot-1', 'company_id': 'company-1', 'person_id': 'p1',
              'is_relevant_decision_maker': True, 'email_classification': 'publicly_attributed_work_email'}
    result = audit.targeted_cases([person], [company(1)], 'seed')
    assert result['selected'] == []
    assert result['counts']['generated_unverified']['selected_people'] == 0


def test_saved_capture_is_hash_verified_and_bounded(audit, tmp_path):
    folder = tmp_path / 'source-captures/run'
    folder.mkdir(parents=True)
    raw = json.dumps({'pages': [{'url': 'https://example.org/team', 'html': '<p>Published text</p>'}]}).encode()
    path = folder / 'candidate-1.json.gz'
    with gzip.open(path, 'wb') as stream: stream.write(raw)
    record = {'path': 'source-captures/run/candidate-1.json.gz', 'raw_bytes': len(raw),
              'raw_sha256': hashlib.sha256(raw).hexdigest()}
    assert audit.safe_capture(tmp_path, record)['pages'][0]['url'] == 'https://example.org/team'
    with pytest.raises(ValueError, match='hash'):
        audit.safe_capture(tmp_path, {**record, 'raw_sha256': 'incorrect'})
    with pytest.raises(ValueError, match='size'):
        audit.safe_capture(tmp_path, {**record, 'raw_bytes': len(raw) - 1})
    with pytest.raises(ValueError, match='Unsafe'):
        audit.safe_capture(tmp_path, {**record, 'path': '../outside.gz'})


def test_freezing_refuses_silent_redraw_or_overwrite(audit, tmp_path):
    path = tmp_path / 'frozen.json'
    audit.freeze(path, {'selected': ['first']})
    before = path.read_bytes()
    with pytest.raises(ValueError, match='already exists'):
        audit.freeze(path, {'selected': ['replacement']})
    assert path.read_bytes() == before
