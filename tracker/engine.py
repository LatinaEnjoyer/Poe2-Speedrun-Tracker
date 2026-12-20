"""Monotonic run clock and campaign progression, independent of Qt."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
from time import monotonic_ns
from uuid import uuid4

NS = 1_000_000_000


def load_campaign(path=None):
    if path is None:
        path = Path(__file__).resolve().parents[1] / 'config' / 'campaign_definition.json'
    return json.loads(Path(path).read_text(encoding='utf-8'))


def new_run(campaign, character, character_class, league, mode, *, simple=False, zone_only=False):
    definition = deepcopy(campaign)
    if simple:
        definition['milestones'] = [item for item in definition['milestones'] if item['kind'] == 'boundary']
        for key in ('segments', 'groups'):
            definition[key] = []
        definition['trials'] = []
    run = dict(id=uuid4().hex, created=datetime.now().astimezone().isoformat(timespec='seconds'),
                character=character, character_class=character_class, league=league, mode=mode, simple=simple,
                definition=definition, status='IN_PROGRESS', elapsed=0, started=False,
                act=1, acts={'1': {'start': 0}}, splits={}, segments={}, attempts=[], deaths=[],
                order=[], blocked=[], zone=None)
    if zone_only:
        run['zone_entries'] = []
        run['zone_based'] = True
    return run


def upgrade_active_triggers(run, campaign):
    """Apply compatible trigger additions without changing saved progression."""
    definition = run['definition']
    if run['status'] != 'IN_PROGRESS':
        return
    if 'zone_entries' in run and not run.get('zone_based'):
        last_act = run['acts'].get('6', {})
        if 'end' in last_act:
            boundary = next(item['id'] for item in definition['milestones']
                            if item['act'] == 6 and item['kind'] == 'boundary')
            last_act.pop('end')
            run['splits'].pop(boundary)
            run['order'].remove(boundary)
        run['definition'] = definition = deepcopy(campaign)
        run['zone_based'] = True
    old_finish = 'act6_the_ziggurat_refuge_entered'
    if campaign['version'] >= 13 and any(item['id'] == old_finish for item in definition['milestones']):
        finish = campaign['milestones'][-1]
        obsolete = {old_finish, finish['id']}
        definition['boundaries'][-1] = deepcopy(campaign['boundaries'][-1])
        definition['milestones'] = [item for item in definition['milestones'] if item['id'] not in obsolete]
        definition['milestones'].append(deepcopy(finish))
        for key in obsolete:
            run['splits'].pop(key, None)
        run['order'] = [key for key in run['order'] if key not in obsolete]
        run['blocked'] = [key for key in run['blocked'] if key not in obsolete]
    if 'zone_entries' in run:
        definition['zone_exclusions'] = list(campaign.get('zone_exclusions', ()))
    if definition['version'] < 14 <= campaign['version']:
        dream_ids = {'act6_asala_defeated', 'act6_doryani_defeated', 'act6_tavakai_defeated'}
        dreams = {item['id']: item['trigger'] for item in campaign['milestones'] if item['id'] in dream_ids}
        for item in definition['milestones']:
            if item['id'] in dreams:
                item['trigger'] = deepcopy(dreams[item['id']])
    latest_sekhemas = next((t for t in campaign['trials'] if t['id'] == 'sekhemas'), None)
    if latest_sekhemas and (start := latest_sekhemas.get('triggers', {}).get('ACTIVE')):
        for trial in definition['trials']:
            if trial['id'] == 'sekhemas':
                trial.setdefault('triggers', {}).setdefault('ACTIVE', deepcopy(start))
    if definition['version'] not in (1, 2) or campaign['version'] < 3:
        return
    upgraded = {item['id']: item for item in campaign['milestones']}
    for item in definition['milestones']:
        replacement = upgraded.get(item['id'])
        if not replacement or (item['name'], item['act']) != (replacement['name'], replacement['act']):
            continue
        trigger = item['trigger']
        new_trigger = replacement['trigger']
        if new_trigger['type'] != 'dialogue':
            continue
        if trigger['type'] == 'manual':
            item['trigger'] = deepcopy(new_trigger)
        elif all(trigger.get(key) == new_trigger.get(key) for key in ('type', 'text', 'zone', 'area')):
            additions = new_trigger.get('aliases', [])
            if additions:
                trigger['aliases'] = list(dict.fromkeys([*trigger.get('aliases', []), *additions]))
    definition['version'] = 3


def matches(trigger, event):
    if trigger['type'] == 'any':
        return any(matches(option, event) for option in trigger['options'])
    if trigger['type'] == 'zone':
        return (event.kind == 'zone' and trigger['name'] == event.text
                and (not event.area or not trigger['areas'] or event.area in trigger['areas']))
    if trigger['type'] == 'trial_instance':
        return (event.kind == 'zone' and event.text == trigger['name']
                and event.area in trigger['areas'] and event.seed is not None)
    if trigger['type'] in ('dialogue', 'reward', 'local_reward'):
        return (event.kind == trigger['type'] and event.zone == trigger['zone']
                and (event.text == trigger['text'] or event.text in trigger.get('aliases', ()))
                and (not event.area or not trigger.get('area') or event.area == trigger['area']))
    return False


def can_continue_softcore(run):
    return bool(run and run['mode'] == 'HARDCORE' and run['status'] == 'DEAD' and run['deaths'])


class Engine:
    def __init__(self, run, clock=monotonic_ns):
        self.run = run
        self.clock = clock
        self.anchor = None
        self.zone = run['zone']
        self.campaign = run['definition']
        self.items = {m['id']: m for m in self.campaign['milestones']}

    @property
    def active(self):
        return self.run['status'] == 'IN_PROGRESS'

    @property
    def running(self):
        return self.anchor is not None

    def elapsed(self):
        return self.run['elapsed'] + (self.clock() - self.anchor if self.running else 0)

    def act_elapsed(self, act, at=None):
        record = self.run['acts'].get(str(act))
        if record is None:
            return None
        if at is None:
            at = self.elapsed()
        return max(0, at - record['start'])

    def act_duration(self, act):
        record = self.run['acts'].get(str(act))
        if not record:
            return None
        return record.get('end', self.elapsed()) - record['start']

    def snapshot(self):
        return dict(self.run, elapsed=self.elapsed(), zone=self.zone)

    def resume(self):
        if not self.active or self.running:
            return False
        self.run['started'] = True
        self.anchor = self.clock()
        return True

    def pause(self):
        if not self.running:
            return False
        self.run['elapsed'] = self.elapsed()
        self.anchor = None
        return True

    def finish(self, status, at=None):
        if not self.active:
            return False
        if at is None:
            at = self.elapsed()
        self.run['elapsed'] = at
        self.anchor = None
        self.run['status'] = status
        for attempt in self.run['attempts']:
            if attempt['status'] == 'ACTIVE':
                attempt.update(status='ABANDONED', end=at, closed_by_run=True)
        return True

    def death(self):
        if not self.active:
            return False
        at = self.elapsed()
        act = self.run['act']
        self.run['deaths'].append(dict(campaign=at, act=act, relative=self.act_elapsed(act, at),
                                       zone=self.zone, milestone=next(iter(reversed(self.run['order'])), None)))
        if self.run['mode'] == 'HARDCORE':
            self.finish('DEAD', at)
        return True

    def continue_softcore(self):
        if not can_continue_softcore(self.run):
            return False
        self.run.update(mode='SOFTCORE', status='IN_PROGRESS', started=True, started_in_hardcore=True)
        return True

    def state(self, item):
        if item['id'] in self.run['splits']:
            return 'COMPLETED'
        if item['kind'] not in ('sequential', 'boundary'):
            return 'PENDING'
        if item['act'] < self.run['act']:
            return 'SKIPPED'
        following = list(self.items).index(item['id']) + 1
        for other in list(self.items.values())[following:]:
            if other['act'] != item['act']:
                break
            if other['kind'] in ('sequential', 'boundary') and other['id'] in self.run['splits']:
                return 'SKIPPED'
        return 'PENDING'

    def choices(self):
        items = list(self.items.values())
        act = self.run['act']
        latest = max((index for index, item in enumerate(items)
                      if item['act'] == act and item['kind'] == 'sequential'
                      and item['id'] in self.run['splits']), default=-1)
        for item in items[latest + 1:]:
            if item['act'] != act or self.state(item) != 'PENDING':
                continue
            if item['kind'] == 'combined':
                continue
            if group := item.get('group'):
                groups = {group}
                if act in (4, 6):
                    available = [s for s in self.campaign['segments'] if s['act'] == act
                                 and not self.segment_result(s)[1]]
                    current = next((s for s in available if s['start'].get('name') == self.zone), None)
                    groups = {current['id']} if current else {s['id'] for s in available}
                return [m for m in items if m.get('group') in groups
                        and m['kind'] != 'combined' and self.state(m) == 'PENDING']
            return [item]
        return []

    def split(self, key, source='manual', at=None):
        item = self.items.get(key)
        if (not self.active or not self.run['started'] or item is None
                or key in self.run['splits'] or item['act'] > self.run['act']):
            return False
        if item['kind'] == 'combined' and not all(k in self.run['splits'] for k in item['requires']):
            return False
        if item['kind'] == 'boundary' and self.run['act'] != item['act']:
            return False
        if source == 'automatic' and (not self.running or key in self.run['blocked']):
            return False
        at = self.elapsed() if at is None else at
        self.run['splits'][key] = dict(campaign=at, relative=self.act_elapsed(item['act'], at), source=source)
        self.run['order'].append(key)
        if key in self.run['blocked']:
            self.run['blocked'].remove(key)
        if item['kind'] == 'boundary':
            self.run['acts'][str(item['act'])]['end'] = at
            if item['act'] == 6:
                self.finish('COMPLETED', at)
            else:
                self.run['act'] += 1
                self.run['acts'][str(self.run['act'])] = {'start': at}
        for combined in self.items.values():
            if key in combined.get('requires', ()):
                self.split(combined['id'], source, at)
        return True

    def undo(self, key=None):
        if self.run['status'] not in ('IN_PROGRESS', 'COMPLETED'):
            return False
        if key is None:
            if not self.run['order']:
                return False
            key = self.run['order'][-1]
        item = self.items[key]
        changed = [key]
        if item['kind'] == 'combined' and len(self.run['order']) >= 2:
            prerequisite = self.run['order'][-2]
            if prerequisite in item['requires']:
                changed.append(prerequisite)
        if item['kind'] == 'boundary':
            if self.run['status'] == 'COMPLETED':
                self.run['status'] = 'IN_PROGRESS'
                for attempt in self.run['attempts']:
                    if attempt.pop('closed_by_run', False):
                        attempt.pop('end')
                        attempt['status'] = 'ACTIVE'
            else:
                self.run['acts'].pop(str(self.run['act']))
            self.run['act'] = item['act']
            self.run['acts'][str(item['act'])].pop('end')
        for removed in changed:
            self.run['order'].remove(removed)
            del self.run['splits'][removed]
            self.run['blocked'].append(removed)
            for attempt in self.run['attempts']:
                if attempt.get('split') == removed:
                    attempt.pop('split')
                    newer_active = any(a['trial'] == attempt['trial'] and a['status'] == 'ACTIVE'
                                       for a in self.run['attempts'])
                    if newer_active:
                        attempt['status'] = 'ABANDONED'
                    else:
                        attempt.pop('end')
                        attempt['status'] = 'ACTIVE'
        return True

    def undo_zone_split(self):
        entries = self.run['zone_entries']
        last_zone = entries[-1] if entries else None
        boundary = next((key for key in reversed(self.run['order'])
                         if self.items[key]['kind'] == 'boundary'), None)
        boundary_time = self.run['splits'][boundary]['campaign'] if boundary else None
        if boundary_time is not None and (not last_zone or self.run['status'] == 'COMPLETED'
                                          or boundary_time > last_zone['campaign']
                                          or last_zone.get('boundary') == boundary):
            changed = self.undo(boundary)
            if changed and last_zone and last_zone.get('boundary') == boundary:
                entries.pop()
            return changed
        if last_zone:
            entries.pop()
            return True
        return False

    def is_new_zone(self, name):
        return (name not in self.campaign.get('zone_exclusions', ())
                and all(entry['name'] != name for entry in self.run['zone_entries']))

    def record_zone(self, name, at, boundary=None):
        if not self.is_new_zone(name):
            return False
        entry = dict(name=name, campaign=at, act=self.run['act'])
        if boundary:
            entry['boundary'] = boundary
        self.run['zone_entries'].append(entry)
        return True

    def start_segment(self, key):
        definition = next((s for s in self.campaign['segments'] if s['id'] == key), None)
        if (not self.active or not self.run['started'] or not definition
                or definition['act'] > self.run['act'] or key in self.run['segments']
                or all(child in self.run['splits'] for child in definition['requires'])):
            return False
        at = self.elapsed()
        self.run['segments'][key] = dict(start=at, order=len(self.run['segments']) + 1)
        for child in definition['members']:
            item = self.items[child]
            if item['name'] == definition['name'] + ' entered':
                self.split(child, at=at)
                break
        return True

    def segment_result(self, definition):
        started = self.run['segments'].get(definition['id'])
        if not started:
            return None, False
        splits = self.run['splits']
        conditions = definition['requires']
        if all(key in splits for key in conditions):
            return max(0, max(splits[key]['campaign'] for key in conditions) - started['start']), True
        return self.elapsed() - started['start'], False

    def trial_start_locked(self, key):
        if key != 'sekhemas':
            return False
        definition = next((t for t in self.campaign['trials'] if t['id'] == key), None)
        return (bool(definition and definition.get('milestone') in self.run['splits'])
                or any(a['trial'] == key and a['status'] == 'SUCCESS' for a in self.run['attempts']))

    def trial(self, key, action, source='manual', instance_seed=None):
        if not self.active or not self.run['started']:
            return False
        definition = next((t for t in self.campaign['trials'] if t['id'] == key), None)
        if definition is None or definition['act'] > self.run['act']:
            return False
        attempts = self.run['attempts']
        active = next((a for a in attempts if a['trial'] == key and a['status'] == 'ACTIVE'), None)
        at = self.elapsed()
        if action == 'ACTIVE':
            if self.trial_start_locked(key):
                return False
            if instance_seed is not None:
                if any(a['trial'] == key and a.get('instance_seed') == instance_seed for a in attempts):
                    return False
                if active and 'instance_seed' not in active:
                    active['instance_seed'] = instance_seed
                    return True
                if active:
                    active.update(status='ABANDONED', end=at)
            elif active:
                return False
            attempt = dict(trial=key, start=at, status='ACTIVE')
            if instance_seed is not None:
                attempt['instance_seed'] = instance_seed
            attempts.append(attempt)
            return True
        if active is None and action == 'SUCCESS' and source == 'automatic':
            if milestone := definition.get('milestone'):
                return self.split(milestone, source, at)
        if active and action in ('SUCCESS', 'FAILED', 'ABANDONED'):
            active.update(status=action, end=at)
            if action == 'SUCCESS' and (milestone := definition.get('milestone')):
                if self.split(milestone, source, at):
                    active['split'] = milestone
            return True
        return False

    def event(self, event):
        if event.kind == 'combat':
            return False
        if event.kind == 'level_up':
            if self.active and self.run['started'] and not self.run['character']:
                self.run.update(character=event.text, character_class=event.character_class)
                return True
            return False
        if event.kind == 'zone':
            self.zone = event.text
        if event.kind == 'death':
            if self.run['character'].casefold() == event.text.casefold():
                return self.death()
            return False
        if not self.running:
            return False
        if event.kind == 'reward' and (not event.character or
                                       event.character.casefold() != self.run['character'].casefold()):
            return False
        at = self.elapsed()
        act = self.run['act']
        changed = False
        boundary = None
        for segment in self.campaign['segments']:
            if (segment['act'] <= act and segment['id'] not in self.run['segments']
                    and not all(key in self.run['splits'] for key in segment['requires'])
                    and matches(segment['start'], event)):
                self.run['segments'][segment['id']] = dict(start=at, order=len(self.run['segments']) + 1)
                changed = True
        for item in self.items.values():
            if item['kind'] == 'boundary':
                if item['act'] != act:
                    continue
                trigger = self.campaign['boundaries'][act]['trigger']
            else:
                if item['act'] > act:
                    continue
                trigger = item['trigger']
            if matches(trigger, event) and self.split(item['id'], 'automatic', at):
                changed = True
                if item['kind'] == 'boundary':
                    boundary = item['id']
        if event.kind == 'zone' and 'zone_entries' in self.run:
            changed = self.record_zone(event.text, at, boundary) or changed
        for trial in self.campaign['trials']:
            for action, trigger in trial.get('triggers', {}).items():
                if not matches(trigger, event):
                    continue
                seed = event.seed if trigger['type'] == 'trial_instance' else None
                if self.trial(trial['id'], action, 'automatic', instance_seed=seed):
                    changed = True
        return changed

    def paused_milestone(self, event):
        """Find a visible split matched by the log without recording progress."""
        if event.kind in ('combat', 'death', 'level_up'):
            return None
        if event.kind == 'reward' and (not event.character or
                                       event.character.casefold() != self.run['character'].casefold()):
            return None
        if 'zone_entries' in self.run:
            if event.kind == 'zone' and self.is_new_zone(event.text):
                return f'{event.text} entered'
            return None
        act = self.run['act']
        for item in self.items.values():
            key = item['id']
            if item['act'] > act or key in self.run['splits'] or key in self.run['blocked']:
                continue
            trigger = item['trigger']
            if item['kind'] == 'boundary':
                if item['act'] != act:
                    continue
                trigger = self.campaign['boundaries'][act]['trigger']
            if matches(trigger, event):
                return item['name']
        for trial in self.campaign['trials']:
            key = trial.get('milestone')
            success = trial.get('triggers', {}).get('SUCCESS')
            if (key and key not in self.run['splits'] and key not in self.run['blocked']
                    and trial['act'] <= act and success and matches(success, event)):
                return self.items[key]['name']
        return None
