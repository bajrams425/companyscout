"""Controller recovery tests use synthetic DB/API fixtures, never live services."""
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
from datetime import datetime, timezone
import zipfile

import pytest


@pytest.fixture(scope='module')
def runner():
    path = Path('/scripts/national-benchmark-runner.py')
    if not path.exists():
        path = Path(__file__).resolve().parents[3] / 'scripts/national-benchmark-runner.py'
    spec = importlib.util.spec_from_file_location('national_runner_under_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def restoration():
    return {'status': 'PASS', 'table_parity': True, 'same_exported_snapshot': True,
            'baseline_manifest_matches_preservation_before': True, 'clone_empty_before_restore': True,
            'clone_target_container': 'companyscout-national-20261120-db-1'}


def isolation():
    return {'project': 'companyscout-national-20261120', 'port': 3105, 'all_mail_flags': False,
            'mailbox_secrets_mounted': False, 'original_volume_read_only': True, 'provider_traps': True}


def resource():
    return {'safe': True, 'host_available_mib': 512, 'guest_available_bytes': 2 * 1024**3,
            'host_commit_percent': 87.9}


def budget():
    return {'max_website_attempts': 60000, 'max_company_http_requests': 1800000,
            'max_discovery_parquet_bytes': 16 * 1024**3, 'max_cached_source_bytes': 4 * 1024**3,
            'max_generated_export_bytes': 8 * 1024**3, 'max_captured_source_bytes': 2 * 1024**3,
            'max_child_temporary_bytes': 300 * 1024**2, 'elapsed_time_limit_seconds': None}


def usage(**extra):
    return {'website_attempts': 0, 'company_http_requests': 0, 'discovery_parquet_bytes': 0,
            'cached_source_bytes': 0, 'generated_export_bytes': 0, 'captured_source_bytes': 0, **extra}


@pytest.mark.parametrize('metric', ['website_attempts', 'company_http_requests', 'discovery_parquet_bytes',
                                  'cached_source_bytes', 'generated_export_bytes', 'captured_source_bytes'])
def test_global_execution_caps_fail_closed_without_changing_results(runner, metric):
    limits = budget()
    runner.validate_execution_budget(limits, usage(**{metric: limits['max_' + metric]}))
    with pytest.raises(runner.SafetyStop, match='exceeded'):
        runner.validate_execution_budget(limits, usage(**{metric: limits['max_' + metric] + 1}))


def test_actual_authorized_two_hour_deadline_blocks_research_but_allows_offline_exports(runner):
    limits = {**budget(), 'elapsed_time_limit_seconds': 7200,
              'live_research_started_at': '2026-11-20T15:18:35.881864+00:00',
              'live_research_deadline_at': '2026-11-20T17:18:35.881864+00:00'}
    deadline = datetime.fromisoformat(limits['live_research_deadline_at'])
    with pytest.raises(runner.SafetyStop, match='expired'):
        runner.validate_execution_budget(limits, usage(), moment=deadline)
    runner.validate_execution_budget(limits, usage(), research=False, moment=deadline)


def test_partial_remaining_global_attempt_and_request_budget_clips_batch(runner):
    limits = budget()
    assert runner.bounded_increment(100, limits, usage(website_attempts=59997)) == 3
    assert runner.bounded_increment(100, limits, usage(company_http_requests=1799940)) == 2
    with pytest.raises(runner.SafetyStop, match='No global'):
        runner.bounded_increment(5, limits, usage(website_attempts=60000))


def test_discovery_and_cache_reservations_remain_bounded(runner):
    limits = budget()
    with pytest.raises(runner.SafetyStop, match='range-byte'):
        runner.bounded_increment(5, limits, usage(discovery_parquet_bytes=limits['max_discovery_parquet_bytes']), new_discovery=True)
    with pytest.raises(runner.SafetyStop, match='cache headroom'):
        runner.bounded_increment(5, limits, usage(cached_source_bytes=limits['max_cached_source_bytes']), new_discovery=True)


def test_run_usage_counts_initial_discovery_once_cache_hits_separately_and_inflight_ceiling(runner):
    result = runner.usage_from_runs([
        {'counters': {'websites_attempted': 3, 'requests': 9, 'uncertain_request_ceiling': 2,
                      'inflight': {'request_limit': 30}}, 'dataset': {'metrics': {'bytes_downloaded': 100}}},
        {'counters': {'websites_attempted': 2, 'requests': 5},
         'dataset': {'metrics': {'bytes_downloaded': 100, 'cache_hit': True}}}])
    assert result['website_attempts'] == 5
    assert result['company_http_requests'] == 46
    assert result['discovery_parquet_bytes'] == 100


def xlsx():
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as archive:
        archive.writestr('[Content_Types].xml', '<Types/>')
        archive.writestr('xl/workbook.xml', '<workbook/>')
    return output.getvalue()


def test_restore_requires_actual_passing_parity_and_dedicated_target(runner):
    runner.validate_restore(restoration(), isolation())
    for key in restoration():
        invalid = restoration()
        invalid[key] = False
        with pytest.raises(runner.SafetyStop):
            runner.validate_restore(invalid, isolation())
    for key in isolation():
        invalid = isolation()
        invalid.pop(key)
        with pytest.raises(runner.SafetyStop):
            runner.validate_restore(restoration(), invalid)


@pytest.mark.parametrize('changed', [
    {'host_available_mib': 511.9}, {'guest_available_bytes': 2 * 1024**3 - 1},
    {'host_commit_percent': 88}, {'host_commit_percent': 100},
    {'host_available_mib': None}, {'host_commit_percent': 'unavailable'},
])
def test_startup_floor_is_stricter_than_sustained_floor(runner, changed):
    runner.validate_startup_resources(resource())
    with pytest.raises(runner.SafetyStop):
        runner.validate_startup_resources({**resource(), **changed})


def test_reserve_activation_restores_exact_order_without_mutating_base_plan(runner):
    plan = {'selected': [{'id': 'initial'}]}
    frame = {'reserves': [{'id': 'r1', 'state': 'B'}, {'id': 'r2', 'state': 'A'}]}
    state = {'activated_reserves': ['r2', 'r1'], 'runs': {'r2|overture': {'area_id': 'r2'}}}
    result = runner.restore_areas(plan, state, frame)
    assert [a['id'] for a in result] == ['initial', 'r2', 'r1']
    assert result[1]['stratum'] == 'unclassified_additional_municipality'
    assert plan == {'selected': [{'id': 'initial'}]}


@pytest.mark.parametrize('activated', [['missing'], ['r1', 'r1'], ['initial'], 'r1'])
def test_reserve_checkpoint_refuses_unknown_or_duplicate_areas(runner, activated):
    with pytest.raises(runner.SafetyStop):
        runner.restore_areas({'selected': [{'id': 'initial'}]}, {'activated_reserves': activated},
                             {'reserves': [{'id': 'r1'}]})


def test_checkpoint_run_cannot_disappear_from_frozen_population(runner):
    with pytest.raises(runner.SafetyStop):
        runner.restore_areas({'selected': [{'id': 'initial'}]},
                             {'runs': {'lost|overture': {'area_id': 'lost'}}}, {'reserves': []})


def test_resume_keeps_round_cursor_and_pending_generation(runner):
    state = {'round_stage': 'A', 'round_completed_areas': ['first|overture'],
             'round_active': {'key': 'second|overture', 'generation': 2}, 'round_attempted_batch': True}
    runner.prepare_round(state, 'A')
    assert state['round_completed_areas'] == ['first|overture']
    assert state['round_active']['generation'] == 2
    with pytest.raises(runner.SafetyStop):
        runner.prepare_round(state, 'B')


def test_next_stage_resets_only_finished_round_state(runner):
    state = {'round_stage': 'A', 'round_completed_areas': ['first|overture'],
             'round_active': None, 'active_run': None, 'round_attempted_batch': True}
    runner.prepare_round(state, 'B')
    assert state['round_stage'] == 'B'
    assert state['round_completed_areas'] == []
    assert state['round_attempted_batch'] is False


def test_export_download_is_atomic_and_rejects_truncated_zip(runner, tmp_path):
    destination = tmp_path / 'actual.xlsx'
    def interrupted():
        yield xlsx()[:15]
        raise OSError('synthetic interrupted download')
    with pytest.raises(OSError):
        runner.store_download(destination, interrupted())
    assert not destination.exists()
    with pytest.raises(runner.SafetyStop):
        runner.store_download(destination, [b'PK partial download'])
    assert not destination.exists()
    runner.store_download(destination, [xlsx()])
    assert destination.read_bytes() == xlsx()
    runner.validate_workbook(destination)


@pytest.mark.parametrize('recover_title', [False, True])
def test_completed_inflight_or_title_recovered_batch_is_not_recreated_or_continued(
        runner, monkeypatch, tmp_path, recover_title):
    """A crash after API completion and before checkpoint/export cannot spend another batch."""
    area = {'id': 'second', 'name': 'Synthetic town', 'state': 'Test state', 'stratum': 'smaller_municipality'}
    plan = {'selection_sha256': '0123456789abcdef', 'selected': [area], 'profiles': [{'id': 'profile'}],
            'legal_forms': ['GmbH']}
    (tmp_path / 'backup').mkdir()
    runner.save(tmp_path / 'backup/restore-verification.json', restoration())
    runner.save(tmp_path / 'context.json', isolation())
    runner.save(tmp_path / 'resource-current.json', resource())
    runner.save(tmp_path / 'execution-budget.json', budget())
    runner.save(tmp_path / 'geography-selection.json', plan)
    runner.save(tmp_path / 'municipality-frame.json', {'reserves': []})
    state = {'selection_sha256': plan['selection_sha256'], 'runs': {}, 'completed_stages': [], 'events': []}
    if not recover_title:
        state.update(round_stage='A', round_completed_areas=[], round_attempted_batch=True,
                     round_active={'key': 'second|overture', 'generation': 1}, active_run='existing')
        state['runs']['second|overture'] = {'id': 'existing', 'area_id': 'second'}
    runner.save(tmp_path / 'benchmark-checkpoint.json', state)
    run = SimpleNamespace(id='existing', generation=1,
                          title='National2026:0123456789:second:overture')
    class FakeDB:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def scalar(self, statement): return SimpleNamespace(username='admin')
        def scalars(self, statement): return [run]
        def get(self, model, key): return run if model is runner.Run else None
        def commit(self): pass
    calls = []
    class Response:
        status_code = 200
        def __init__(self, payload): self.payload = payload
        def json(self): return self.payload
    class Stream:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def raise_for_status(self): pass
        def iter_bytes(self, size): return iter([xlsx()])
    class Client:
        def __init__(self, **kwargs): pass
        def get(self, path):
            calls.append(('GET', path))
            if path == '/api/outreach/status':
                return Response({'paused': True, 'emergency_stop': True, 'mailbox_disconnected': True})
            assert path == '/api/runs/existing'
            return Response({'id': 'existing', 'status': 'completed', 'progress': {'can_continue': True}})
        def post(self, path, json):
            calls.append(('POST', path))
            assert path == '/api/runs/existing/export', 'Research mutation repeated during recovery'
            return Response({'status': 'ready', 'url': '/api/exports/synthetic'})
        def stream(self, method, path): return Stream()
        def close(self): pass
    config = SimpleNamespace(data_dir=Path('/data'), app_origin='http://localhost:3105',
        overture_release='2026-11-18.0', outreach_enable_prospects=False,
        outreach_outbound_delivery_enabled=False, outreach_automatic_delivery_enabled=False,
        outreach_mailbox_access_enabled=False, outreach_secrets_dir=tmp_path / 'no-secrets', outreach_admin_users='admin')
    monkeypatch.setattr(runner, 'settings', config)
    monkeypatch.setattr(runner, 'DB', FakeDB)
    monkeypatch.setattr(runner, 'global_usage', lambda *args: usage())
    monkeypatch.setattr(runner, 'new_session', lambda *args: ('not-a-real-token', SimpleNamespace(id='session', csrf='fixture')))
    monkeypatch.setattr(runner.httpx, 'Client', Client)
    monkeypatch.setattr(runner, 'measured', lambda ids: {'unique_identity_supported_investigations': 100})
    runner.execute(SimpleNamespace(audit=str(tmp_path), stage='A'))
    result = json.loads((tmp_path / 'benchmark-checkpoint.json').read_text(encoding='utf-8'))
    assert result['completed_stages'] == ['A']
    assert result['runs']['second|overture']['id'] == 'existing'
    assert result['round_active'] is None
    assert (tmp_path / 'workbooks/existing-generation-1.xlsx').exists()
    assert not any(path.endswith('/continue') or path == '/api/runs' for method, path in calls)
