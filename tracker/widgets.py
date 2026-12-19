"""Desktop page components and shared run detail trees."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFrame, QHeaderView, QLabel,
                               QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from .engine import Engine, NS
from .records import group_time, zone_entry_act, zone_entry_time
from .theme import GOLD, GREEN, MUTED, RED, mono

ROLE = Qt.ItemDataRole.UserRole


def time_text(value, hours=False, signed=False):
    if value is None:
        return '—'
    total = abs(value) // NS
    hour, rest = divmod(total, 3600)
    minute, second = divmod(rest, 60)
    prefix = ('−' if value < 0 else '+') if signed and total else ''
    return f'{prefix}{hour:02}:{minute:02}:{second:02}' if hours or hour else f'{prefix}{minute:02}:{second:02}'


def label(text='', style=None, muted=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    if style:
        widget.setObjectName(style)
    if muted:
        widget.setProperty('muted', True)
    return widget


def button(text, call):
    widget = QPushButton(text)
    widget.clicked.connect(call)
    return widget


def combo(items):
    widget = QComboBox()
    widget.addItems(items)
    return widget


def property_style(widget, name, value):
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def card(title):
    frame = QFrame()
    frame.setObjectName('card')
    layout = QVBoxLayout(frame)
    layout.addWidget(label(title, muted=True))
    value = label('00:00:00')
    value.setFont(mono(31))
    layout.addWidget(value)
    detail = label('—')
    layout.addWidget(detail)
    return frame, value, detail


def tree(headers):
    result = QTreeWidget()
    result.setHeaderLabels(headers)
    result.setUniformRowHeights(True)
    result.setAnimated(False)
    result.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    result.header().setStretchLastSection(False)
    result.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    for i in range(1, len(headers)):
        result.header().setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
    if headers[-3:] == ['Time', 'PB', 'Delta']:
        for i in range(1, 4):
            result.header().setSectionResizeMode(i, QHeaderView.ResizeMode.Fixed)
            result.setColumnWidth(i, 78 if i < 3 else 88)
    return result


def line(parent, title, value=None, reference=None, identifier=None, kind=None):
    delta = value - reference if value is not None and reference is not None else None
    row = QTreeWidgetItem(parent, [title, time_text(value), time_text(reference), time_text(delta, signed=True)])
    if identifier:
        row.setData(0, ROLE, (kind, identifier))
    for column in range(1, 4):
        row.setFont(column, mono())
        row.setTextAlignment(column, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    row.setForeground(3, QColor(GREEN if delta is not None and delta < 0 else
                                RED if delta is not None and delta > 0 else MUTED))
    return row


def add_zone_entries(parent, run, act, records, reference, expected):
    previous = 0
    last = None
    visited = set()
    for entry in run['zone_entries']:
        visited.add(entry['name'])
        at = entry['campaign']
        if zone_entry_act(run, entry) == act:
            pb = records.zone(entry['name'], reference)
            last = line(parent, f"{entry['name']} entered", zone_entry_time(run, entry, reference),
                        pb.time if pb else None)
            last.setText(2, time_text(at - previous))
            last.setForeground(0, QColor(GREEN))
        previous = at
    for name in expected:
        if name not in visited:
            row = line(parent, f'{name} entered')
            row.setForeground(0, QColor(MUTED))
    return last


def add_trial_attempts(row, engine, key, comparison=None):
    attempts = [attempt for attempt in engine.run['attempts'] if attempt['trial'] == key]
    for index, attempt in enumerate(attempts, 1):
        duration = attempt.get('end', engine.elapsed()) - attempt['start']
        line(row, f"Attempt {index}  ·  {attempt['status'].title()}", duration,
             comparison if attempt['status'] == 'SUCCESS' else None)
    if attempts:
        row.setText(1, time_text(attempts[-1].get('end', engine.elapsed()) - attempts[-1]['start']))


def add_progress(parent, engine, act, records, reference, history=False, next_key=None):
    run = engine.run
    definitions = engine.campaign
    rows = {}
    groups = {g['id']: ('group', g) for g in definitions['groups'] if g['act'] == act}
    if 'zone_entries' in run:
        groups.clear()
    groups.update({s['id']: ('segment', s) for s in definitions['segments'] if s['act'] == act})
    groups.update({t['id']: ('trial', t) for t in definitions['trials'] if t['act'] == act})

    def group_row(key):
        if key in rows:
            return rows[key]
        kind, data = groups[key]
        title = data['name']
        if kind == 'segment':
            value, done = engine.segment_result(data)
            pb = records.segment(key)
            state = '✓ ' if done else '• ' if value is not None else ''
            if history and key in run['segments']:
                title += f"  ·  Entry {run['segments'][key]['order']}"
        elif kind == 'trial':
            attempts = [a for a in run['attempts'] if a['trial'] == key]
            last = attempts[-1] if attempts else None
            value = last.get('end', engine.elapsed()) - last['start'] if last else None
            done = last is not None and last['status'] == 'SUCCESS'
            pb = records.trial(key)
            state = '✓ ' if done else ''
        else:
            value = group_time(run, data['members'], reference)
            pb = records.group(data['members'], reference)
            done = value is not None
            state = '✓ ' if done else ''
        comparison = pb.time if pb else None
        row = rows[key] = line(parent, state + title, value, comparison if done else None, key, kind)
        if comparison is not None and not done:
            row.setText(2, time_text(comparison))
        if done:
            row.setForeground(0, QColor(GREEN))
        if kind == 'trial':
            add_trial_attempts(row, engine, key, comparison)
        return row

    milestones = () if 'zone_entries' in run else engine.items.values()
    for item in milestones:
        if item['act'] != act:
            continue
        key = item['id']
        group = item.get('group')
        branch = group_row(group) if group in groups else parent
        if item['kind'] == 'combined' and group in groups and groups[group][1]['name'] == item['name']:
            continue
        split = run['splits'].get(key)
        state = engine.state(item)
        title = {'COMPLETED': '✓  ', 'PENDING': '', 'SKIPPED': '↷  '}[state] + item['name']
        if split and split['source'] == 'manual':
            title += '  ·  Manual'
        elif split and history:
            title += '  ·  Auto'
        elif history:
            title += f'  ·  {state.title()}'
        unordered = group in groups and groups[group][0] == 'group'
        pb = None if unordered else records.milestone(key, reference)
        row = rows[key] = line(branch, title, split[reference] if split else None,
                               pb.time if pb else None, key, 'milestone')
        if key == next_key:
            row.setForeground(0, QColor(GOLD))
            if branch != parent:
                branch.setForeground(0, QColor(GOLD))
        else:
            row.setForeground(0, QColor(GREEN if split else MUTED))
    for key in groups:
        group_row(key)
    return rows
