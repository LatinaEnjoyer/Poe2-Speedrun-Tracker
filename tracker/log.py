"""Incremental, read-only client log integration."""
from collections import OrderedDict
from dataclasses import dataclass
import re

PREFIX = re.compile(r'^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d \d+ [\da-fA-F]+ \[(INFO|DEBUG|WARN) Client (\d+)\] (.*)$')
AREA = re.compile(r'Generating level \d+ area "([^"]+)" with seed (\d+)')
LOAD = re.compile(r'\[LOADING SCREEN\] \((.+)\) Duration = \d+(?:\.\d+)? seconds')
DEATH = re.compile(r': ([^\s:#%$@&<>]+) has been slain\.')
LEVEL_UP = re.compile(r': ([^\s:#%$@&<>]+) \(([^()]+)\) is now level \d+')
REWARD = re.compile(r': ([^\s:#%$@&<>]+) has received (.+\.)')
COMBAT_AUDIO = re.compile(r'No NPC found for CharacterAudioEvents response: \w+_(RareKillResponse|AggroGeneric)_Random')
TOWNS = {'Clearfell Encampment', 'The Ardura Caravan', 'Ziggurat Encampment',
         'Kingsmarch', 'The Hideaway', 'All That Remains', 'The Ziggurat Refuge'}
WEAPON_POINTS = ': You have received 2 Weapon Set Passive Skill Points.'
CHUNK = 256 * 1024


@dataclass(frozen=True)
class Event:
    kind: str
    text: str
    area: str | None = None
    zone: str | None = None
    character: str | None = None
    seed: int | None = None
    character_class: str | None = None


class Parser:
    def __init__(self):
        self.pending = {}
        self.zones = {}
        self.seen = OrderedDict()
        self.pid = None

    def reset_context(self):
        self.pending.clear()
        self.zones.clear()
        self.pid = None

    def parse(self, line):
        line = line.rstrip()
        match = PREFIX.fullmatch(line)
        if not match or line in self.seen:
            return None
        level, pid, body = match.groups()
        event = None
        if level == 'WARN' and not COMBAT_AUDIO.fullmatch(body):
            return None
        if pid != self.pid:
            self.reset_context()
            self.pid = pid
        if level == 'DEBUG' and (match := AREA.fullmatch(body)):
            self.pending[pid] = (match[1], int(match[2]))
            self.zones.pop(pid, None)
        elif level == 'WARN' and pid in self.zones:
            zone, area = self.zones[pid]
            if zone not in TOWNS and 'hideout' not in zone.casefold() and not (area or '').lower().endswith('_town'):
                event = Event('combat', body, area, zone)
        elif level == 'INFO':
            if match := LOAD.fullmatch(body):
                zone = match[1]
                area, seed = self.pending.pop(pid, (None, None))
                self.zones[pid] = (zone, area)
                event = Event('zone', zone, area, zone, seed=seed)
            elif match := DEATH.fullmatch(body):
                event = Event('death', match[1])
            elif match := LEVEL_UP.fullmatch(body):
                event = Event('level_up', match[1], character_class=match[2])
            elif pid in self.zones and (match := REWARD.fullmatch(body)):
                zone, area = self.zones[pid]
                event = Event('reward', match[2], area, zone, match[1])
            elif pid in self.zones and body == WEAPON_POINTS:
                zone, area = self.zones[pid]
                event = Event('local_reward', body, area, zone)
            elif re.match(r'^\w[^:]*: \S', body) and pid in self.zones:
                zone, area = self.zones[pid]
                event = Event('dialogue', body, area, zone)
        if event or AREA.fullmatch(body):
            self.seen[line] = None
            if len(self.seen) > 2048:
                self.seen.popitem(last=False)
        return event


class LogTail:
    """Track file identity and a short byte anchor to detect in-place rewrites."""
    def __init__(self, path):
        self.path = path
        self.offset = 0
        self.anchor = b''
        self.partial = b''
        self.discard_partial = False
        self.identity = None
        self.parser = Parser()

    def poll(self):
        import os
        with open(self.path, 'rb') as stream:
            stat = os.fstat(stream.fileno())
            identity = (stat.st_dev, stat.st_ino)
            if self.identity is None:
                self.offset = stat.st_size
                start = max(0, self.offset - CHUNK)
                stream.seek(start)
                context = stream.read(self.offset - start).split(b'\n')
                self.discard_partial = bool(context.pop())
                # Seed dialogue context without emitting historical progression.
                for line in context[bool(start):]:
                    self.parser.parse(line.decode('utf-8', errors='replace'))
            else:
                stream.seek(max(0, self.offset - len(self.anchor)))
                if (identity != self.identity or stat.st_size < self.offset
                        or stream.read(len(self.anchor)) != self.anchor):
                    self.offset = 0
                    self.partial = b''
                    self.discard_partial = False
                    self.parser.reset_context()
            self.identity = identity
            stream.seek(self.offset)
            data = stream.read(CHUNK)
            self.offset += len(data)
            stream.seek(max(0, self.offset - 128))
            self.anchor = stream.read(min(self.offset, 128))
        if not data:
            return []
        parts = (self.partial + data).split(b'\n')
        self.partial = parts.pop()
        if self.discard_partial and parts:
            parts.pop(0)
            self.discard_partial = False
        if len(self.partial) > CHUNK:
            self.partial = b''
            self.discard_partial = True
        events = []
        for line in parts:
            if event := self.parser.parse(line.decode('utf-8', errors='replace')):
                events.append(event)
        return events
