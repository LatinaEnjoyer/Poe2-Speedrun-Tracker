import pytest

from tracker.engine import Engine, NS, new_run
from tracker.log import Event, LogTail, Parser


@pytest.fixture
def legacy_reward_run(run):
    item = dict(id='act2_sisters_of_garukhan_activated', act=2, kind='sequential',
                name='Sisters of Garukhan activated',
                trigger=dict(type='reward', text='+10% to [Resistances|Lightning Resistance].',
                             zone='The Spires of Deshar', area='G2_9_2'))
    run.campaign['milestones'].append(item)
    return Engine(run.run, run.clock)


def info(body, tick=100, pid=123):
    return f'2026/12/14 01:00:00 {tick} 3ef23181 [INFO Client {pid}] {body}'


def generating(area, pid=123, seed=1):
    return f'2026/12/14 01:00:00 99 2caa1afc [DEBUG Client {pid}] Generating level 64 area "{area}" with seed {seed}'


def loading(zone, tick=100):
    return info(f'[LOADING SCREEN] ({zone}) Duration = 1.61101 seconds', tick)


def test_parser_exact_metadata_and_area():
    parser = Parser()
    assert not parser.parse(generating('G4_town'))
    assert parser.parse(loading('Kingsmarch')) == Event('zone', 'Kingsmarch', 'G4_town', 'Kingsmarch', seed=1)
    assert parser.parse(loading('Ruins of Kingsmarch', 102)).text == 'Ruins of Kingsmarch'
    assert parser.parse(loading('Ruins of Kingsmarch', 102)) is None
    assert parser.parse(info('#TestRunner: ' + loading('Vastiri Outskirts'))) is None
    assert parser.parse('You have entered Kingsmarch') is None


def test_combat_audio_requires_game_zone_and_specific_activity():
    parser = Parser()
    audio = 'No NPC found for CharacterAudioEvents response: Squire_RareKillResponse_Random'
    assert parser.parse(info(audio, 100).replace('[INFO', '[WARN')) is None
    parser.parse(generating('G1_town'))
    parser.parse(loading('Clearfell Encampment', 101))
    assert parser.parse(info(audio, 102).replace('[INFO', '[WARN')) is None
    parser.parse(generating('G1_2'))
    parser.parse(loading('Clearfell', 103))
    skill = audio.replace('RareKillResponse', 'SkillResponse')
    assert parser.parse(info(skill, 104).replace('[INFO', '[WARN')) is None
    assert parser.parse(info(audio, 105).replace('[INFO', '[WARN')).kind == 'combat'


def test_verified_boss_context_and_combat_dialogue(run):
    parser = Parser()
    run.resume()
    for boundary in run.campaign['boundaries'][1:5]:
        run.event(Event('zone', boundary['name']))
    parser.parse(generating('G5_16'))
    run.event(parser.parse(loading('Square of the Saviour')))
    combat = parser.parse(info('Lumerius, the Saviour: Ugh! I refuse... oblivion.', 110))
    assert not run.event(combat)
    defeat = info('Lumerius, the Saviour: Ugh! I have failed you... mother. ', 120)
    assert run.event(parser.parse(defeat))
    assert parser.parse(defeat) is None


def test_death_framing_and_duplicates(run):
    parser = Parser()
    run.run['mode'] = 'SOFTCORE'
    run.resume()
    assert not parser.parse(info('#Somebody: TestRunner has been slain.'))
    assert not parser.parse(info(': TestRunner (Level 99) has been slain.'))
    assert not run.event(parser.parse(info(': Somebody has been slain.')))
    message = info(': TestRunner has been slain.', 101)
    assert run.event(parser.parse(message))
    assert not parser.parse(message)
    assert len(run.run['deaths']) == 1


def test_first_level_up_links_reward_and_death_to_run(legacy_reward_run):
    run = legacy_reward_run
    parser = Parser()
    run.run.update(character='', character_class='', mode='HARDCORE')
    assert not run.event(parser.parse(info(': Earlier (Warrior) is now level 2', 101)))
    assert run.resume()
    assert not parser.parse(info('#Somebody: Runner (Duelist) is now level 2', 102))
    assert run.event(parser.parse(info(': Runner (Duelist) is now level 2', 103)))
    assert not run.event(parser.parse(info(': Other (Witch) is now level 2', 104)))
    assert (run.snapshot()['character'], run.snapshot()['character_class']) == ('Runner', 'Duelist')
    assert run.event(parser.parse(loading('Vastiri Outskirts', 105)))
    parser.parse(generating('G2_9_2'))
    run.event(parser.parse(loading('The Spires of Deshar', 106)))
    reward = 'has received +10% to [Resistances|Lightning Resistance].'
    assert not run.event(parser.parse(info(f': Other {reward}', 107)))
    assert run.event(parser.parse(info(f': Runner {reward}', 108)))
    assert not run.event(parser.parse(info(': Other has been slain.', 109)))
    assert run.event(parser.parse(info(': Runner has been slain.', 110)))
    assert run.run['status'] == 'DEAD'


def test_tail_historical_partial_truncation_and_replacement(tmp_path):
    path = tmp_path / 'Client.txt'
    historical = loading('The Riverbank')
    path.write_text(historical + '\n' + info(': TestRunner has been'), encoding='utf-8')
    tail = LogTail(path)
    assert tail.poll() == []
    with path.open('a', encoding='utf-8') as stream:
        stream.write(' slain.\n' + generating('G2_1') + '\n' + loading('Vastiri Outskirts')[:-3])
    assert tail.poll() == []
    with path.open('a', encoding='utf-8') as stream:
        stream.write(loading('Vastiri Outskirts')[-3:] + '\n')
    assert tail.poll() == [Event('zone', 'Vastiri Outskirts', 'G2_1', 'Vastiri Outskirts', seed=1)]
    assert tail.poll() == []
    path.write_text(loading('Sandswept Marsh', 201) + '\n', encoding='utf-8')
    assert tail.poll()[0].text == 'Sandswept Marsh'
    replacement = tmp_path / 'replacement.txt'
    replacement.write_text('padding' * 40 + '\n' + loading('Kingsmarch', 300) + '\n', encoding='utf-8')
    replacement.replace(path)
    assert tail.poll()[0].text == 'Kingsmarch'


def test_same_size_overwrite(tmp_path):
    path = tmp_path / 'Client.txt'
    path.write_text(loading('The Riverbank', 120) + '\n', encoding='utf-8')
    tail = LogTail(path)
    assert not tail.poll()
    path.write_text(loading('The Riverbank', 121) + '\n', encoding='utf-8')
    assert tail.poll()[0].text == 'The Riverbank'


def test_tail_seeds_dialogue_context_without_emitting_history(tmp_path):
    path = tmp_path / 'Client.txt'
    path.write_text(generating('G5_16') + '\n' + loading('Square of the Saviour') + '\n', encoding='utf-8')
    tail = LogTail(path)
    assert tail.poll() == []
    with path.open('a', encoding='utf-8') as stream:
        stream.write(info('Lumerius, the Saviour: Ugh! I have failed you... mother.', 232) + '\n')
    assert tail.poll()[0].zone == 'Square of the Saviour'


def test_character_rewards_require_selected_character_and_correct_zone(legacy_reward_run):
    run = legacy_reward_run
    parser = Parser()
    run.resume()
    run.event(parser.parse(loading('Vastiri Outskirts')))
    lightning = '+10% to [Resistances|Lightning Resistance].'
    parser.parse(generating('G1_2'))
    run.event(parser.parse(loading('Clearfell', 101)))
    assert not run.event(parser.parse(info(f': TestRunner has received {lightning}', 102)))
    parser.parse(generating('G2_9_2'))
    run.event(parser.parse(loading('The Spires of Deshar', 103)))
    assert not run.event(parser.parse(info(f': OtherRunner has received {lightning}', 104)))
    assert run.event(parser.parse(info(f': TestRunner has received {lightning}', 105)))
    assert 'act2_sisters_of_garukhan_activated' in run.run['splits']


def test_zone_run_first_entries_and_independent_trial_timers(campaign, clock):
    run = Engine(new_run(campaign, 'Runner', 'Duelist', '', 'SOFTCORE', zone_only=True), clock)
    parser = Parser()
    run.resume()
    assert run.event(parser.parse(loading('An Unlisted Town', 100)))
    assert run.event(parser.parse(loading('An Unlisted Side Area', 101)))
    assert not run.event(parser.parse(loading('An Unlisted Town', 102)))
    run.event(Event('zone', 'Vastiri Outskirts'))
    run.event(Event('zone', 'Keth', 'G2_4_1'))
    clock.advance(2)
    run.event(Event('zone', 'Deshar', 'G2_8'))
    relic_route = next(s for s in campaign['segments'] if s['id'] == 'act2_relic_route')
    assert run.segment_result(relic_route) == (2 * NS, True)
    parser.parse(generating('Sanctum_1_Foyer_1', seed=41))
    assert run.event(parser.parse(loading('Trial of the Sekhemas', 103)))
    clock.advance(7)
    assert run.event(parser.parse(info('Achivement stored: FRAscend1', 104)))
    parser.parse(generating('Sanctum_1_Foyer_1', seed=42))
    assert not run.event(parser.parse(loading('Trial of the Sekhemas', 105)))
    run.event(Event('zone', 'Sandswept Marsh'))
    parser.parse(generating('G3_10'))
    assert run.event(parser.parse(loading('The Trial of Chaos', 106)))
    assert len(run.run['attempts']) == 1
    clock.advance(3)
    assert run.event(parser.parse(info('The Trialmaster: Challenger... Prove yourself worthy of Chaos.', 107)))
    clock.advance(11)
    assert run.event(parser.parse(info('The Trialmaster: A trial well completed; approach the altar and claim your reward.', 108)))
    assert [a['end'] - a['start'] for a in run.run['attempts']] == [7 * NS, 11 * NS]
    for boundary in campaign['boundaries'][3:-1]:
        run.event(Event('zone', boundary['name']))
    parser.parse(generating('G6_6_2'))
    assert run.event(parser.parse(loading('Nexus of Nightmare', 109)))
    assert not run.event(parser.parse(info('Doryani: He... is gone. But through his sacrifice, we have a chance.', 110)))
    assert run.event(parser.parse(info('The Hooded One: And so at last... it is done!', 111)))
    assert run.run['status'] == 'COMPLETED'
    assert not run.event(parser.parse(loading('An Unlisted Endgame Area', 112)))
    entries = run.snapshot()['zone_entries']
    assert [e['name'] for e in entries].count('An Unlisted Town') == 1
    assert entries[-1]['name'] == 'Nexus of Nightmare'
    assert entries[-1]['campaign'] == 23 * NS
    assert run.undo_zone_split()
    assert run.active and not run.running
    assert entries[-1]['name'] == 'Nexus of Nightmare'


def test_zone_route_exclusions_apply_to_preview_and_splits(campaign, clock):
    run = Engine(new_run(campaign, 'Runner', 'Duelist', '', 'SOFTCORE', zone_only=True), clock)
    run.resume()
    removed = {'The Riverbank', 'Root Hollow', "The Dreadnought's Wake",
               'Library of Kamasa', 'Isle of Decay', 'Brinerot Cove'}
    assert not any(removed.intersection(names) for names in campaign['zone_route'].values())
    for zone in removed:
        assert not run.event(Event('zone', zone))
        assert not run.record_zone(zone, run.elapsed())
    assert not run.run['zone_entries']
    act_three = campaign['zone_route']['3']
    assert act_three.index('The Venom Crypts') < act_three.index('Infested Barrens')


def test_sekhemas_claim_stops_active_timer_and_deduplicates(run, clock, zone):
    parser = Parser()
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    run.trial('sekhemas', 'ACTIVE')
    clock.advance(21)
    parser.parse(generating('Sanctum_1_Foyer_1'))
    run.event(parser.parse(loading('Trial of the Sekhemas')))
    claim = info('Achivement stored: FRAscend1', 140)
    assert run.event(parser.parse(claim))
    assert parser.parse(claim) is None
    attempt = run.run['attempts'][0]
    assert attempt['status'] == 'SUCCESS'
    assert attempt['end'] == run.elapsed()
    assert attempt['split'] == 'act2_first_ascendancy_claimed_in_sekhemas'
    assert attempt['start'] == 0
    parser.parse(generating('Sanctum_1_Foyer_1', seed=2047))
    assert not run.event(parser.parse(loading('Trial of the Sekhemas', 150)))
    assert not run.trial('sekhemas', 'ACTIVE')
    assert run.run['attempts'] == [attempt]


def test_sekhemas_claim_without_timed_attempt_blocks_start_after_recovery(run, clock, zone):
    from tracker.engine import Engine
    parser = Parser()
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    parser.parse(generating('Sanctum_1_Foyer_1', seed=100))
    parser.parse(loading('Trial of the Sekhemas', 110))
    assert run.event(parser.parse(info('Achivement stored: FRAscend1', 140)))
    restored = Engine(run.snapshot(), clock)
    restored.resume()
    parser.parse(generating('Sanctum_1_Foyer_1', seed=101))
    assert not restored.event(parser.parse(loading('Trial of the Sekhemas', 150)))
    assert restored.run['attempts'] == []


def test_sekhemas_start_on_loaded_first_floor_and_restarts_only_for_new_seed(run, clock, zone):
    parser = Parser()
    trial_zone = 'Trial of the Sekhemas'
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    parser.parse(generating('G2_13'))
    assert not run.event(parser.parse(loading(trial_zone, 100)))
    parser.parse(generating('Sanctum_1_Foyer_1', seed=2045))
    clock.advance(10)
    assert run.event(parser.parse(loading(trial_zone, 110)))
    parser.parse(generating('Sanctum_1_Foyer_1', seed=2045))
    clock.advance(4)
    assert not run.event(parser.parse(loading(trial_zone, 120)))
    parser.parse(generating('Sanctum_2_Foyer_3', seed=2045))
    assert not run.event(parser.parse(loading(trial_zone, 121)))
    parser.parse(generating('Sanctum_1_Foyer_1', seed=2046))
    assert run.event(parser.parse(loading(trial_zone, 130)))
    first, second = run.run['attempts']
    assert first['status'] == 'ABANDONED'
    assert first['end'] == second['start'] == run.elapsed()
    assert second['status'] == 'ACTIVE'


def test_boss_finish_dialogue_rejects_wrong_zone_or_area(run):
    run.resume()
    text = 'The Hooded One: Allow me to clear your mind, if only for a moment.'
    assert not run.event(Event('dialogue', text, 'G1_15', 'Clearfell'))
    assert not run.event(Event('dialogue', text, 'MapVariant', 'Ogham Manor'))
    assert run.event(Event('dialogue', text, 'G1_15', 'Ogham Manor'))
    assert not run.event(Event('dialogue', text, 'G1_15', 'Ogham Manor'))


def test_nero_death_dialogue_after_phase_two(run, zone):
    parser = Parser()
    run.resume()
    for boundary in run.campaign['boundaries'][1:5]:
        run.event(zone(boundary['name']))
    parser.parse(generating('G5_14'))
    run.event(parser.parse(loading('The Procession Hall')))
    phase = parser.parse(info('Nero, Pontifex of Utopia: Ugh... I call to the Beyond...', 110))
    assert not run.event(phase)
    defeat_line = 'Nero, Pontifex of Utopia: Ugh! No! <i>{Noo!} I will not yield!'
    assert not parser.parse(info('#TestRunner: ' + defeat_line, 111))
    assert run.event(parser.parse(info(defeat_line, 112)))
    assert 'act5_nero_killed' in run.run['splits']


def test_local_skill_points_trigger_only_in_relevant_zone(run, zone):
    parser = Parser()
    run.resume()
    run.event(zone('Vastiri Outskirts'))
    run.event(zone('Sandswept Marsh'))
    parser.parse(generating('G3_town'))
    run.event(parser.parse(loading('Ziggurat Encampment')))
    points = ': You have received 2 Weapon Set Passive Skill Points.'
    assert not run.event(parser.parse(info(points, 110)))
    parser.parse(generating('G3_3'))
    run.event(parser.parse(loading('Jungle Ruins', 120)))
    assert parser.parse(info('#TestRunner: ' + points, 121)) is None
    assert run.event(parser.parse(info(points, 122)))
    assert 'act3_silverfists_skill_point_reward_used' in run.run['splits']
    assert 'act3_sacrificial_heart_points_gained' not in run.run['splits']


def test_act5_blight_split_is_area_scoped(run, zone):
    run.resume()
    for boundary in run.campaign['boundaries'][1:5]:
        run.event(zone(boundary['name']))
    line = 'Elwynian: Nice work!'
    assert not run.event(Event('dialogue', line, 'G5_town', 'The Hideaway'))
    assert run.event(Event('dialogue', line, 'G5_8_2', 'Blighted Crypt'))
    assert 'act5_blight_cleared' in run.run['splits']
    assert not any(key in run.items for key in ('act5_roach_nests_destroyed', 'act5_siro_killed',
                                               'act5_the_vermin_lord_killed'))
