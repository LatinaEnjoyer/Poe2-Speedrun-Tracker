import pytest

from tracker.engine import Engine, NS
from tracker.log import Event


def test_manual_start_pause_resume_and_recovery(run, clock, zone):
    clock.advance(5)
    assert not run.event(zone('The Riverbank', 'G1_1'))
    assert run.elapsed() == 0
    run.resume()
    clock.advance(10.25)
    run.pause()
    clock.advance(100)
    assert not run.event(zone('Vastiri Outskirts', 'G2_1'))
    assert run.run['act'] == 1
    run.resume()
    clock.advance(2.5)
    assert run.event(zone('Vastiri Outskirts', 'G2_1'))
    assert run.act_duration(1) == 12.75 * NS
    assert run.act_duration(2) == 0
    clock.advance(3)
    snapshot = run.snapshot()
    clock.advance(10000)
    restored = Engine(snapshot, clock)
    assert not restored.running
    assert restored.elapsed() == 15.75 * NS
    assert restored.act_duration(2) == 3 * NS
    restored.resume()
    clock.advance(1)
    assert restored.elapsed() == 16.75 * NS


def test_skip_duplicate_and_late_completion(run, clock, zone):
    run.resume()
    clearfell = 'act1_clearfell_entered'
    grelwood = 'act1_the_grelwood_entered'
    clock.advance(10)
    assert run.event(zone('The Grelwood', 'G1_4'))
    assert run.state(run.items[clearfell]) == 'SKIPPED'
    clock.advance(4)
    assert not run.event(zone('The Grelwood', 'G1_4'))
    assert run.split(clearfell)
    assert run.state(run.items[clearfell]) == 'COMPLETED'
    assert run.run['splits'][grelwood]['campaign'] == 10 * NS
    assert run.run['splits'][clearfell]['campaign'] == 14 * NS
    assert run.run['splits'][clearfell]['source'] == 'manual'


def test_boundary_exact_name_return_and_undo(run, clock, zone):
    run.resume()
    assert not run.event(zone('Vastiri Outskirts', 'WrongID'))
    clock.advance(10)
    assert run.event(zone('Vastiri Outskirts', 'G2_1'))
    assert not run.event(zone('The Riverbank', 'G1_1'))
    assert not run.event(zone('Vastiri Outskirts', 'G2_1'))
    assert run.run['act'] == 2
    clock.advance(1)
    assert run.undo()
    assert run.run['act'] == 1
    assert run.act_duration(1) == 11 * NS
    assert not run.event(zone('Vastiri Outskirts', 'G2_1'))
    assert run.split('act1_vastiri_outskirts_entered')
    assert run.act_duration(1) == 11 * NS


def test_cemetery_flow_has_no_separate_tomb_splits(run, zone):
    run.resume()
    assert run.event(zone('Cemetery of the Eternals'))
    assert not run.event(zone('Mausoleum of the Praetor'))
    assert not run.event(zone('Tomb of the Consort'))
    assert not run.split('act1_both_tombs_cleared')
    assert [item['name'] for item in run.choices()] == ['Lachlann killed']


@pytest.mark.parametrize('first, second', [
    ('The Temple of Chaos', "Jiquani's Machinarium"),
    ("Jiquani's Machinarium", 'The Temple of Chaos'),
])
def test_unordered_group_and_optional_floating(run, clock, zone, first, second):
    from tracker.records import group_time
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Sandswept Marsh'))
    group = next(g for g in run.campaign['groups'] if g['id'] == 'chimeral_objectives')
    assert run.event(zone(first))
    assert group_time(run.run, group['members'], 'campaign') is None
    clock.advance(10)
    assert run.event(zone(second))
    assert group_time(run.run, group['members'], 'campaign') == 10 * NS
    assert not run.run['attempts']
    assert not run.event(zone('Ruins of Kingsmarch'))
    assert run.event(zone('Kingsmarch'))
    assert run.event(zone('Arastas'))
    assert 'act4_arastas_entered' in run.run['splits']


def test_segment_survives_pause_reentry_and_restore(run, clock, zone):
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Keth'))
    clock.advance(10)
    run.pause()
    clock.advance(300)
    restored = Engine(run.snapshot(), clock)
    restored.resume()
    assert not restored.event(zone('Keth'))
    assert not restored.event(zone('Mastodon Badlands'))
    assert not restored.event(zone('Valley of the Titans'))
    clock.advance(7)
    assert restored.event(zone('Deshar'))
    route = next(s for s in restored.campaign['segments'] if s['id'] == 'act2_relic_route')
    assert restored.segment_result(route) == (17 * NS, True)
    assert restored.undo()
    assert restored.segment_result(route) == (17 * NS, False)


def test_full_campaign_ignores_islands_and_allows_flexible_dreams(run, clock, zone):
    run.resume()
    for name in ('Vastiri Outskirts', 'Sandswept Marsh', 'Kingsmarch'):
        clock.advance(90)
        run.event(zone(name))
    for island in ('Shrike Island', 'Isle of Kin', 'Volcanic Warrens', 'Eye of Hinekora'):
        clock.advance(10)
        assert not run.event(zone(island))
    assert not run.run['segments']
    assert run.act_duration(4) == 40 * NS
    assert [item['name'] for item in run.choices()] == ['Arastas entered']
    assert run.event(zone('Arastas'))
    weapon = run.items['act4_tavakai_takes_the_weapon']['trigger']
    assert not run.event(Event('dialogue', weapon['text'], zone='Arastas'))
    assert run.event(Event('dialogue', weapon['text'], zone='The Excavation'))
    run.event(zone('Oriath Harbour'))
    run.event(zone('All That Remains'))
    run.event(zone("Tavakai's Dream"))
    run.event(zone("Doryani's Dream"))
    clock.advance(8)
    doryani = run.items['act6_doryani_defeated']['trigger']
    early = ('Doryani, the Prodigium: Time... is fleeting... a slow decay of the flesh... '
             'and mind... but now... we are free!')
    assert not run.event(Event('dialogue', early, 'G6_3', "Doryani's Dream"))
    assert not run.event(Event('dialogue', doryani['text'], zone='The Black Chambers'))
    assert run.event(Event('dialogue', doryani['text'], zone="Doryani's Dream"))
    clock.advance(12)
    assert not run.event(Event('dialogue', doryani['aliases'][0], 'G6_3', "Doryani's Dream"))
    segment = next(s for s in run.campaign['segments'] if s['id'] == 'doryanis_dream')
    assert run.segment_result(segment) == (8 * NS, True)
    run.event(zone("Asala's Dream"))
    asala = run.items['act6_asala_defeated']['trigger']
    assert run.event(Event('dialogue', asala['aliases'][0], 'G6_2', "Asala's Dream"))
    tavakai = run.items['act6_tavakai_defeated']['trigger']
    assert not run.event(Event('dialogue', tavakai['aliases'][0], 'G6_1', 'Corrupted Expanse'))
    assert run.event(Event('dialogue', tavakai['aliases'][0], 'G6_4', "Tavakai's Dream"))
    run.event(zone("Oriana's Dream"))
    assert run.event(zone('Nexus of Nightmare'))
    trigger = run.items['act6_the_beast_killed']['trigger']
    assert not run.event(Event('dialogue', trigger['text'], zone='Domain of the Beast'))
    assert run.running
    assert not run.event(zone('The Ziggurat Refuge'))
    clock.advance(2)
    assert run.event(Event('dialogue', trigger['text'], trigger['area'], trigger['zone']))
    assert run.run['status'] == 'COMPLETED'
    assert not run.running
    assert run.run['acts']['6']['end'] == run.elapsed()


@pytest.mark.parametrize('mode', ['HARDCORE', 'SOFTCORE'])
def test_death_modes_and_manual_fallback(run, clock, zone, mode):
    run.run['mode'] = mode
    run.resume()
    run.event(zone('The Riverbank'))
    clock.advance(12)
    assert not run.event(Event('death', 'AnotherRunner'))
    if mode == 'HARDCORE':
        run.pause()
        clock.advance(50)
    assert run.event(Event('death', 'TestRunner'))
    assert run.run['deaths'][0] == dict(campaign=12 * NS, act=1, relative=12 * NS,
                                        zone='The Riverbank', milestone=None)
    if mode == 'HARDCORE':
        assert run.run['status'] == 'DEAD'
        assert not run.resume()
        assert not run.death()
    else:
        clock.advance(3)
        assert run.death()
        assert len(run.run['deaths']) == 2
        assert run.elapsed() == 15 * NS
        assert run.running


def test_trial_attempts_independent_and_checkpointed(run, clock, zone):
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    assert run.trial('sekhemas', 'ACTIVE')
    clock.advance(8)
    assert run.trial('sekhemas', 'FAILED')
    assert run.trial('sekhemas', 'ACTIVE')
    clock.advance(2)
    run.pause()
    restored = Engine(run.snapshot(), clock)
    clock.advance(80)
    restored.resume()
    clock.advance(3)
    assert restored.trial('sekhemas', 'SUCCESS')
    assert restored.run['attempts'][-1]['end'] - restored.run['attempts'][-1]['start'] == 5 * NS
    assert 'act2_first_ascendancy_claimed_in_sekhemas' in restored.run['splits']
    assert restored.elapsed() == 13 * NS
    assert restored.undo()
    assert restored.run['attempts'][-1]['status'] == 'ACTIVE'


def test_undo_campaign_finish_restores_paused_run_and_trial(run, zone):
    run.resume()
    for boundary in run.campaign['boundaries'][1:-1]:
        assert run.event(zone(boundary['name']))
    assert run.trial('chaos', 'ACTIVE')
    trigger = run.campaign['boundaries'][-1]['trigger']
    assert run.event(Event('dialogue', trigger['text'], trigger['area'], trigger['zone']))
    assert run.run['status'] == 'COMPLETED'
    assert run.undo()
    assert run.active and not run.running
    assert run.run['act'] == 6
    assert run.run['attempts'][-1]['status'] == 'ACTIVE'
    assert 'end' not in run.run['acts']['6']


def test_chaos_actual_start_and_success_dialogue(run, clock, zone):
    run.resume()
    for boundary in run.campaign['boundaries'][1:3]:
        assert run.event(zone(boundary['name']))
    assert not run.event(zone('The Trial of Chaos', 'G3_10'))
    assert run.run['attempts'] == []
    trial = next(t for t in run.campaign['trials'] if t['id'] == 'chaos')
    start = trial['triggers']['ACTIVE']['text']
    finish = trial['triggers']['SUCCESS']['text']
    assert run.event(Event('dialogue', start, 'G3_10', 'The Trial of Chaos'))
    clock.advance(31)
    assert run.event(Event('dialogue', finish, 'G3_10', 'The Trial of Chaos'))
    attempt = run.run['attempts'][-1]
    assert attempt['status'] == 'SUCCESS' and attempt['end'] - attempt['start'] == 31 * NS


def test_upgrade_active_run_preserves_completed_splits(run, campaign):
    from tracker.engine import upgrade_active_triggers
    run.resume()
    assert run.split('act1_bloated_miller_killed')
    saved = run.run['definition']
    saved['version'] = 1
    run.items['act1_bloated_miller_killed']['trigger'] = {'type': 'manual'}
    upgrade_active_triggers(run.run, campaign)
    assert saved['version'] == 3
    assert run.items['act1_bloated_miller_killed']['trigger']['type'] == 'dialogue'
    assert run.run['splits']['act1_bloated_miller_killed']['source'] == 'manual'


def test_replacement_campaign_checkpoints_match_observable_events(run, zone):
    run.resume()
    assert 'act1_the_rust_king_killed' not in run.items
    assert 'act1_executioner_killed' not in run.items
    run.event(zone('Ogham Village', 'G1_13_2'))
    assert 'act1_the_manor_ramparts_entered' not in run.run['splits']
    assert run.event(zone('The Manor Ramparts', 'G1_14'))
    assert 'act1_the_manor_ramparts_entered' in run.run['splits']
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Sandswept Marsh'))
    from tracker.log import Event
    dialogue = 'Alva: Vaal ingenuity never ceases to amaze me...'
    assert 'act3_ketzuli_killed' not in run.items
    assert not run.event(Event('dialogue', dialogue, 'G3_town', 'Ziggurat Encampment'))
    assert run.event(Event('dialogue', dialogue, 'G3_12', 'Temple of Kopec'))
    assert 'act3_alva_examines_the_mechanism' in run.run['splits']
