from tracker.log import Event
from copy import deepcopy

import pytest

from tracker.engine import Engine, NS, new_run
from tracker.records import Records, checkpoint
from tracker.storage import Repository, StorageError


def test_records_include_eligible_dead_splits_exclude_failed_and_filter_modes(run, clock, zone):
    run.resume()
    clock.advance(40)
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Valley of the Titans'))
    run.trial('sekhemas', 'ACTIVE')
    clock.advance(1)
    run.trial('sekhemas', 'FAILED')
    run.trial('sekhemas', 'ACTIVE')
    clock.advance(5)
    run.trial('sekhemas', 'SUCCESS')
    run.event(zone('Deshar'))
    run.death()
    result = run.snapshot()
    completed = deepcopy(result)
    completed.update(id='completed', status='COMPLETED', elapsed=100 * NS)
    completed['acts']['1']['end'] = 60 * NS
    softcore = deepcopy(completed)
    softcore.update(id='softcore', mode='SOFTCORE', elapsed=20 * NS)
    runs = [result, completed, softcore]
    records = Records(runs, 'HARDCORE', individual=True)
    assert records.campaign.run['id'] == 'completed'
    assert records.act(1).run['id'] == result['id']
    assert records.act(2) is None
    assert records.segment('act2_relic_route').time == 6 * NS
    assert records.trial('sekhemas').time == 5 * NS
    assert records.milestone('act2_deshar_entered', 'relative').time == 6 * NS
    assert records.milestone('act2_deshar_entered', 'campaign').time == 46 * NS
    assert Records(runs, 'HARDCORE').act(1).time == 60 * NS
    assert Records(runs, 'HARDCORE', 'completed').campaign is None
    assert Records(runs[1:], 'HARDCORE', individual=True).act(1).time == 60 * NS
    assert Records(runs, 'SOFTCORE').campaign.run['id'] == 'softcore'
    now = Engine(new_run(run.campaign, 'Another', '', '', 'HARDCORE'), clock)
    now.resume()
    clock.advance(35)
    now.event(zone('Vastiri Outskirts'))
    assert checkpoint(now, records) == -5 * NS


def test_atomic_replace_failure_preserves_existing_file(tmp_path, monkeypatch):
    from pathlib import Path
    repo = Repository(tmp_path)
    repo.write('settings', {'autoscroll': True})

    def fail(_self, _dest):
        raise OSError('simulated replacement failure')

    monkeypatch.setattr(Path, 'replace', fail)
    with pytest.raises(StorageError):
        repo.write('settings', {'autoscroll': False})
    assert repo.read('settings', {}) == {'autoscroll': True}
    assert [path.name for path in tmp_path.iterdir()] == ['settings.json']


def test_missing_corrupted_and_protected_saves(tmp_path):
    repo = Repository(tmp_path)
    assert repo.read('runs', {}) == {}
    path = tmp_path / 'runs.json'
    path.write_text('{bad json', encoding='utf-8')
    with pytest.raises(StorageError):
        repo.read('runs', {})
    with pytest.raises(StorageError):
        repo.write('runs', {})
    assert path.read_text(encoding='utf-8') == '{bad json'


def test_active_and_terminal_history_round_trip(tmp_path, run, clock, zone):
    repo = Repository(tmp_path)
    run.run['mode'] = 'SOFTCORE'
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Keth'))
    run.death()
    clock.advance(5)
    active = run.snapshot()
    terminal = [dict(deepcopy(active), id=status, status=status)
                for status in ('COMPLETED', 'DEAD', 'ABANDONED')]
    repo.write('runs', {'active': active, 'history': terminal})
    data = repo.read('runs', {})
    restored = Engine(data['active'], clock)
    assert not restored.running
    assert restored.elapsed() == 5 * NS
    assert restored.run['character_class'] == 'Warrior'
    assert restored.run['league'] == 'Test League'
    assert restored.run['created']
    assert restored.run['segments']['act2_relic_route']['start'] == 0
    assert set(restored.run['deaths'][0]) == {'campaign', 'act', 'relative', 'zone', 'milestone'}
    assert data['history'] == terminal


def test_simple_and_detailed_share_act_and_campaign_records(campaign, clock, zone):
    def complete(simple, seconds, mode='HARDCORE'):
        run = Engine(new_run(campaign, 'Runner', 'Warrior', '', mode, simple=simple), clock)
        run.resume()
        if simple:
            assert not run.event(zone('The Grelwood', 'G1_4'))
            assert not run.start_segment('act2_relic_route')
            assert not run.trial('sekhemas', 'ACTIVE')
        else:
            assert run.event(zone('The Grelwood', 'G1_4'))
        for boundary in campaign['boundaries'][1:-1]:
            clock.advance(seconds)
            assert run.event(zone(boundary['name']))
        clock.advance(seconds)
        trigger = campaign['boundaries'][-1]['trigger']
        assert run.event(Event('dialogue', trigger['text'], trigger['area'], trigger['zone']))
        return run.snapshot()

    detailed = complete(False, 10)
    simple = complete(True, 8)
    softcore = complete(True, 1, 'SOFTCORE')
    assert simple['status'] == 'COMPLETED'
    assert len(simple['splits']) == 6 and len(simple['acts']) == 6
    assert not simple['segments'] and not simple['attempts']
    assert not simple['definition']['groups']
    records = Records([detailed, simple, softcore], 'HARDCORE')
    assert records.campaign.run is simple
    assert records.act(2, force=True).run is simple
    assert records.milestone('act1_the_grelwood_entered', 'campaign').run is detailed
    assert Records([detailed, simple, softcore], 'SOFTCORE').campaign.run is softcore
    current = Engine(new_run(campaign, 'Again', 'Warrior', '', 'HARDCORE'), clock)
    current.resume()
    clock.advance(9)
    current.event(zone('Vastiri Outskirts'))
    assert checkpoint(current, records) == NS
