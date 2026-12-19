"""Reference selection and checkpoint comparisons."""
from dataclasses import dataclass

from .engine import Engine


@dataclass(frozen=True)
class Record:
    time: int
    run: dict


class Records:
    def __init__(self, runs, mode, exclude=None, individual=False):
        self.trial_runs = [r for r in runs if r['mode'] == mode and r['id'] != exclude
                           and r['status'] != 'IN_PROGRESS']
        self.runs = [r for r in self.trial_runs if 'zone_entries' not in r or r.get('zone_based')]
        self.zone_runs = [r for r in self.trial_runs if 'zone_entries' in r]
        self.individual = individual
        self.zone_campaign = self.best(self.zone_runs, lambda r: r['elapsed'] if r['status'] == 'COMPLETED' else None)
        self.campaign = self.best(self.runs, lambda r: r['elapsed'] if r['status'] == 'COMPLETED' else None)
        self.detailed_runs = [run for run in self.runs if not run.get('simple') and 'zone_entries' not in run]
        self.detailed_campaign = self.campaign
        if self.campaign and (self.campaign.run.get('simple') or 'zone_entries' in self.campaign.run):
            self.detailed_campaign = self.best(
                self.detailed_runs, lambda r: r['elapsed'] if r['status'] == 'COMPLETED' else None)

    @staticmethod
    def best(runs, getter):
        records = [Record(value, run) for run in runs if (value := getter(run)) is not None]
        return min(records, key=lambda record: (record.time, record.run['id']), default=None)

    def comparison_runs(self, force=False):
        if force or self.individual:
            return self.runs
        return [self.campaign.run] if self.campaign else []

    def act(self, number, force=False):
        def duration(run):
            act = run['acts'].get(str(number), {})
            if 'end' in act:
                return act['end'] - act['start']
            return None
        return self.best(self.comparison_runs(force), duration)

    def milestone(self, key, reference):
        return self.best(self.detail_comparison_runs(), lambda r: r['splits'].get(key, {}).get(reference))

    def group(self, keys, reference):
        return self.best(self.detail_comparison_runs(), lambda r: group_time(r, keys, reference))

    def zone(self, name, reference):
        def time(run):
            entry = next((entry for entry in run['zone_entries'] if entry['name'] == name), None)
            return zone_entry_time(run, entry, reference) if entry is not None else None

        candidates = self.zone_runs
        if not self.individual:
            candidates = [self.zone_campaign.run] if self.zone_campaign else []
        return self.best(candidates, time)

    def detail_comparison_runs(self):
        if self.individual:
            return self.detailed_runs
        return [self.detailed_campaign.run] if self.detailed_campaign else []

    def segment(self, key):
        def duration(run):
            definition = next((s for s in run['definition']['segments'] if s['id'] == key), None)
            if definition:
                elapsed, complete = Engine(run).segment_result(definition)
                if complete:
                    return elapsed
            return None
        return self.best(self.runs, duration)

    def trial(self, key):
        return self.best(self.trial_runs, lambda r: min(
            (a['end'] - a['start'] for a in r['attempts'] if a['trial'] == key and a['status'] == 'SUCCESS'),
            default=None))


def group_time(run, keys, reference):
    splits = run['splits']
    if all(key in splits for key in keys):
        return max(splits[key][reference] for key in keys)
    return None


def zone_entry_act(run, entry):
    if str(entry.get('act')) in run['acts']:
        return entry['act']
    return max(int(act) for act, times in run['acts'].items() if times['start'] <= entry['campaign'])


def zone_entry_time(run, entry, reference):
    at = entry['campaign']
    return at if reference == 'campaign' else at - run['acts'][str(zone_entry_act(run, entry))]['start']


def checkpoint(engine, records, act=None):
    run = engine.run
    campaign = records.campaign
    if 'zone_entries' in run:
        reference = 'campaign' if act is None else 'relative'
        for entry in reversed(run['zone_entries']):
            if act is None or act == zone_entry_act(run, entry):
                if target := records.zone(entry['name'], reference):
                    return zone_entry_time(run, entry, reference) - target.time
        return None
    if run.get('simple') or (act is None and campaign and
                             (campaign.run.get('simple') or 'zone_entries' in campaign.run)):
        if act is not None:
            current = run['acts'].get(str(act), {})
            target = records.act(act)
            if target and 'end' in current:
                return current['end'] - current['start'] - target.time
        elif campaign:
            for number in range(engine.run['act'], 0, -1):
                current = run['acts'].get(str(number), {})
                target = campaign.run['acts'].get(str(number), {})
                if 'end' in current and 'end' in target:
                    return current['end'] - target['end']
        return None
    reference = 'campaign' if act is None else 'relative'
    for key in reversed(run['order']):
        item = engine.items[key]
        if act is not None and item['act'] != act:
            continue
        group = next((g for g in engine.campaign['groups'] if g['id'] == item.get('group')), None)
        if group:
            value = group_time(run, group['members'], reference)
            record = records.group(group['members'], reference)
        else:
            value = run['splits'][key][reference]
            record = records.milestone(key, reference)
        if value is not None and record:
            return value - record.time
    return None
