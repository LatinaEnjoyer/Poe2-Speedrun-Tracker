from tracker.log import Event, LogTail, Parser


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


def test_character_rewards_require_selected_character_and_correct_zone(run):
    parser = Parser()
    run.resume()
    parser.parse(generating('G1_2'))
    run.event(parser.parse(loading('Clearfell')))
    cold = '+10% to [Resistances|Cold Resistance].'
    assert not run.event(parser.parse(info(f': OtherRunner has received {cold}', 110)))
    assert run.event(parser.parse(info(f': TestRunner has received {cold}', 111)))
    assert 'act1_beiras_cold_resistance_gained' in run.run['splits']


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
