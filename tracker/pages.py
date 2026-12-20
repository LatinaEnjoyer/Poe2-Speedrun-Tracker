"""Live dashboard, compact run history, record book, and settings."""
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QFileDialog, QFormLayout, QFrame, QHBoxLayout,
                               QLineEdit, QMenu, QScrollArea, QSizePolicy, QSplitter, QToolButton, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from .engine import Engine
from .records import Records, checkpoint, zone_entry_act
from .theme import GREEN, RED, MUTED, mono, tone
from .widgets import (ROLE, add_progress, add_zone_entries, button, card, combo, label, line, property_style,
                      time_text, tree)

MODES = ['Hardcore', 'Softcore']
REFERENCES = ['Act-relative', 'Campaign-relative']
COMPARISONS = ['Best Campaign Run', 'Individual Personal Bests']
MILESTONE_TYPES = ['Objectives based', 'Zone based']
ZONE_COLUMNS = ['Zone', 'Time', 'Since Previous Zone', 'Delta']


class Live(QWidget):
    def __init__(self, window, *, simple=False):
        super().__init__()
        self.window = window
        self.simple = simple
        self.inspect = None
        self.follow = True
        self.rows = {}
        self.record_key = None
        self.next_key = None
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(label('Simple Run' if simple else 'Live Run', 'heading'))
        header.addStretch()
        self.new = button('New Run', lambda: window.new(simple=simple))
        self.toggle = button('Start', window.toggle)
        self.toggle.setObjectName('primary')
        self.split = button('Manual Act Split' if simple else 'Manual Split', window.split)
        self.more = QToolButton()
        self.more.setText('Actions')
        self.more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu = QMenu(self.more)
        self.more.setMenu(self.menu)
        for widget in (self.new, self.toggle, self.split, self.more):
            header.addWidget(widget)
        layout.addLayout(header)
        self.metadata = label('Create a run to start tracking.', muted=True)
        layout.addWidget(self.metadata)
        self.timer_warning = label('', 'timerWarning')
        self.timer_warning.setWordWrap(True)
        layout.addWidget(self.timer_warning)
        self.timer_warning.hide()
        timers = QHBoxLayout()
        self.timer_labels = []
        for title in ('Campaign Time', 'Current Act'):
            frame, number, detail = card(title)
            self.timer_labels.append((number, detail))
            timers.addWidget(frame, 1)
        layout.addLayout(timers)
        self.death_banner = QFrame()
        self.death_banner.setObjectName('deathBanner')
        banner_layout = QHBoxLayout(self.death_banner)
        message = QVBoxLayout()
        message.setSpacing(2)
        self.death_title = label('', 'deathTitle')
        self.death_detail = label()
        message.addWidget(self.death_title)
        message.addWidget(self.death_detail)
        banner_layout.addLayout(message, 1)
        self.continue_softcore = button('Continue as Softcore', lambda: window.continue_softcore())
        banner_layout.addWidget(self.continue_softcore)
        layout.addWidget(self.death_banner)
        self.death_banner.hide()
        acts = QHBoxLayout()
        self.acts = []
        for number in range(1, 7):
            act = QToolButton()
            act.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            act.setMinimumHeight(57)
            act.setFont(mono())
            if not simple:
                act.clicked.connect(lambda checked=False, a=number: self.show_act(a))
            self.acts.append(act)
            acts.addWidget(act)
        layout.addLayout(acts)
        if not simple:
            options = QHBoxLayout()
            self.count = label('Act 1', 'section')
            self.back = button('Return to current act', self.return_to_act)
            self.scroll = button('Go to current split', self.return_to_split)
            self.reference = combo(REFERENCES)
            self.reference.currentTextChanged.connect(window.set_reference)
            options.addWidget(self.count)
            options.addStretch()
            for widget in (self.back, self.scroll, self.reference):
                options.addWidget(widget)
            layout.addLayout(options)
        self.progress = tree(['Act' if simple else 'Milestone', 'Time', 'PB', 'Delta'])
        self.progress.viewport().installEventFilter(self)
        self.progress.verticalScrollBar().sliderPressed.connect(self.stop_follow)
        self.progress.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.progress.customContextMenuRequested.connect(self.context_menu)
        self.progress.itemDoubleClicked.connect(self.double_click)
        layout.addWidget(self.progress, 1)
        if not simple:
            self.apply_settings()

    def apply_settings(self):
        self.reference.blockSignals(True)
        self.reference.setCurrentText(self.window.settings['reference'])
        self.reference.blockSignals(False)

    def stop_follow(self):
        self.follow = False

    def eventFilter(self, watched, event):
        if watched == self.progress.viewport() and event.type() == QEvent.Type.Wheel:
            self.stop_follow()
        return super().eventFilter(watched, event)

    def show_act(self, number):
        engine = self.window.engine
        self.inspect = None if engine and number == engine.run['act'] else number
        self.refresh()

    def return_to_act(self):
        self.inspect = None
        self.return_to_split()

    def return_to_split(self):
        self.follow = True
        self.refresh(force_scroll=True)

    def refresh(self, force_scroll=False):
        engine = self.page_engine()
        warning = self.window.timer_warning_title() if engine else ''
        self.timer_warning.setVisible(bool(warning))
        if warning:
            self.timer_warning.setText(f'{warning}  ·  {self.window.timer_warning[1]}')
        zone_based = bool(engine and 'zone_entries' in engine.run)
        self.refresh_death_banner(engine)
        active = bool(engine and engine.active)
        self.new.setEnabled(self.window.writable)
        self.toggle.setEnabled(active)
        self.split.setEnabled(active and engine.run['started'])
        act = self.inspect or (engine.run['act'] if engine else 1)
        if not self.simple:
            self.back.setVisible(self.inspect is not None)
        self.toggle.setText('Pause' if active and engine.running else
                            'Resume' if active and engine.run['started'] else 'Start')
        self.menu.clear()
        if active or (engine and engine.run['status'] == 'COMPLETED'):
            self.menu.addAction('Undo Last Split', self.window.undo)
        if active:
            self.menu.addAction('Register Death…', self.window.death)
            self.menu.addAction('Abandon Run…', self.window.abandon)
            if zone_based and engine.run['started']:
                self.menu.addAction('Manual Act Split', self.window.manual_act_split)
            for trial in engine.campaign['trials']:
                if trial['act'] <= engine.run['act'] and engine.run['started']:
                    self.trial_menu(self.menu.addMenu(trial['name']), engine, trial['id'])
        if engine:
            run = engine.run
            state = (('Running' if engine.running else 'Paused' if run['started'] else 'Ready')
                     if active else run['status'].title())
            mode = run['mode'].title()
            character = run['character'] or 'Waiting for character level-up'
            if run['character_class']:
                character += f"  ·  {run['character_class']}"
            if zone_based:
                character += '  ·  Zone based'
            self.metadata.setText(f"{character}  ·  {mode}  ·  {state}")
        else:
            other_active = self.window.engine and self.window.engine.active
            self.metadata.setText('A run is active on the other tab.' if other_active else
                                  'Create a run to start tracking.')
            for _, detail in self.timer_labels:
                detail.setText('—')
                tone(detail, MUTED)
        if self.simple:
            self.progress.clear()
            records = self.window.live_records() if engine else None
            if engine:
                self.update_deltas(engine, records)
            for number in range(1, 7):
                entry = engine.run['acts'].get(str(number), {}) if engine else {}
                done = 'end' in entry
                record = records.act(number, force=True) if records else None
                line(self.progress, f'Act {number}', entry['end'] - entry['start'] if done else None,
                     record.time if record else None)
            self.tick()
            return
        selected = self.progress.currentItem()
        selected_key = selected.data(0, ROLE) if selected else None
        vertical = self.progress.verticalScrollBar().value()
        view_key = (engine.run['id'] if engine else None, act)
        same_view = view_key == self.record_key
        expanded = {key for key, row in self.rows.items() if row.isExpanded()} if same_view else set()
        self.record_key = view_key
        old_next = self.next_key if same_view else None
        self.progress.clear()
        self.progress.setHeaderLabels(ZONE_COLUMNS if zone_based else ['Milestone', 'Time', 'PB', 'Delta'])
        self.progress.setColumnWidth(2, 145 if zone_based else 78)
        self.rows = {}
        choices = engine.choices() if engine and active and not zone_based and act == engine.run['act'] else []
        self.next_key = choices[0]['id'] if choices else None
        last_zone = None
        if engine:
            records = self.window.live_records()
            reference = 'campaign' if self.reference.currentIndex() else 'relative'
            if zone_based:
                expected = self.window.campaign['zone_route'][str(act)]
                last_zone = add_zone_entries(self.progress, engine.run, act, records, reference, expected)
                self.next_key = (len(engine.run['zone_entries']), act)
                count = sum(zone_entry_act(engine.run, entry) == act for entry in engine.run['zone_entries'])
                self.count.setText(f'Act {act}   ·   {count} zones')
            self.rows = add_progress(self.progress, engine, act, records, reference, next_key=self.next_key)
            if not zone_based:
                count = sum(i['act'] == act and i['id'] in engine.run['splits'] for i in engine.items.values())
                total = sum(i['act'] == act for i in engine.items.values())
                self.count.setText(f'Act {act}   ·   {count}/{total}')
            self.update_deltas(engine, records)
            for key in expanded:
                if key in self.rows:
                    self.rows[key].setExpanded(True)
            if selected_key and same_view and selected_key[1] in self.rows:
                self.progress.setCurrentItem(self.rows[selected_key[1]])
            should_scroll = force_scroll or (self.follow and self.window.settings['autoscroll']
                                            and self.next_key != old_next and self.inspect is None)
            row = last_zone if zone_based else self.rows.get(self.next_key)
            if should_scroll and row:
                if row.parent():
                    row.parent().setExpanded(True)
                self.progress.scrollToItem(row, QAbstractItemView.ScrollHint.PositionAtCenter)
            elif same_view:
                self.progress.verticalScrollBar().setValue(vertical)
        else:
            self.count.setText(f'Act {act}')
        self.tick()

    def update_deltas(self, engine, records):
        act = engine.run['act']
        campaign_ref = records.campaign
        act_ref = records.act(act, force=True)
        complete = engine.run['status'] == 'COMPLETED'
        values = (
            (engine.elapsed() - campaign_ref.time if complete and campaign_ref else checkpoint(engine, records),
             'Campaign PB' if complete else 'Latest split'),
            (engine.act_duration(act) - act_ref.time if complete and act_ref else checkpoint(engine, records, act),
             f'Act {act} PB' if complete else f'Act {act}  ·  Latest split'),
        )
        for (_, widget), (delta, caption) in zip(self.timer_labels, values):
            widget.setText(f'{caption}   {time_text(delta, signed=True)}')
            tone(widget, GREEN if delta is not None and delta < 0 else
                 RED if delta is not None and delta > 0 else MUTED)
        self.timer_labels[1][1].setToolTip(f'Act {act} PB · {time_text(act_ref.time)}' if act_ref else '')
        if self.simple and not complete:
            detail = self.timer_labels[1][1]
            detail.setText(f'Act {act} PB   {time_text(act_ref.time if act_ref else None)}')
            tone(detail, MUTED)

    def refresh_death_banner(self, engine):
        run = engine.run if engine else None
        self.death_banner.setVisible(bool(run and run['deaths']))
        if not run or not run['deaths']:
            return
        death = run['deaths'][-1]
        zone = death['zone'] or 'Unknown area'
        at = time_text(death['campaign'], hours=True)
        ended = run['status'] == 'DEAD'
        property_style(self.death_banner, 'hardcoreDeath', ended)
        property_style(self.death_title, 'hardcoreDeath', ended)
        self.death_title.setText('Run ended — character died' if ended else f"Death #{len(run['deaths'])} in {zone}")
        self.death_detail.setText(f'{zone}  ·  {at}' if ended else f'At {at}')
        self.continue_softcore.setVisible(self.window.can_continue_softcore(run))

    def page_engine(self):
        engine = self.window.engine
        if engine and bool(engine.run.get('simple')) == self.simple:
            return engine

    def tick(self):
        engine = self.page_engine()
        self.timer_labels[0][0].setText(time_text(engine.elapsed() if engine else 0, hours=True))
        act_time = engine.act_duration(engine.run['act']) if engine else 0
        self.timer_labels[1][0].setText(time_text(act_time, hours=True))
        for index, widget in enumerate(self.acts, 1):
            widget.setText(f'Act {index}\n{time_text(engine.act_duration(index) if engine else None)}')
            property_style(widget, 'active', bool(engine and index == engine.run['act']))
            property_style(widget, 'done', bool(engine and 'end' in engine.run['acts'].get(str(index), {})))
        if not engine or not engine.running:
            return
        for definition in engine.campaign['segments']:
            if row := self.rows.get(definition['id']):
                value, done = engine.segment_result(definition)
                if value is not None and not done:
                    row.setText(1, time_text(value))
        for trial in engine.campaign['trials']:
            if row := self.rows.get(trial['id']):
                attempts = [a for a in engine.run['attempts'] if a['trial'] == trial['id']]
                if attempts and attempts[-1]['status'] == 'ACTIVE':
                    current = time_text(engine.elapsed() - attempts[-1]['start'])
                    row.setText(1, current)
                    row.child(len(attempts) - 1).setText(1, current)

    def double_click(self, row, column):
        if (info := row.data(0, ROLE)) and info[0] == 'milestone':
            self.window.manual_item(info[1])

    def trial_menu(self, menu, engine, key):
        active = any(a['trial'] == key and a['status'] == 'ACTIVE' for a in engine.run['attempts'])
        if not active and engine.trial_start_locked(key):
            menu.addAction('Completed').setEnabled(False)
            return
        for operation, caption in ([('SUCCESS', 'Finish Successfully'), ('FAILED', 'Mark Failed'),
                                    ('ABANDONED', 'Abandon Attempt')] if active else [('ACTIVE', 'Start Attempt')]):
            menu.addAction(caption, lambda op=operation: self.window.change(engine.trial(key, op)))

    def context_menu(self, point):
        row = self.progress.itemAt(point)
        engine = self.window.engine
        if not engine or not engine.active or row is None or not engine.run['started']:
            return
        info = row.data(0, ROLE)
        if not info:
            return
        kind, key = info
        menu = QMenu(self)
        if kind == 'milestone':
            menu.addAction('Complete Milestone', lambda: self.window.manual_item(key))
        elif kind == 'segment':
            menu.addAction('Start Segment', lambda: self.window.change(engine.start_segment(key)))
            if 'zone_entries' in engine.run:
                definition = next(s for s in engine.campaign['segments'] if s['id'] == key)
                for required in definition['requires']:
                    if required not in engine.run['splits']:
                        menu.addAction(f"Mark {engine.items[required]['name']}",
                                       lambda checked=False, item=required: self.window.manual_item(item))
        elif kind == 'trial':
            self.trial_menu(menu, engine, key)
        if not menu.isEmpty():
            menu.exec(self.progress.viewport().mapToGlobal(point))


class History(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        layout.addWidget(label('Run History', 'heading'))
        filters = QHBoxLayout()
        self.mode = combo(['All modes', *MODES])
        self.status = combo(['All statuses', 'In progress', 'Completed', 'Dead', 'Abandoned'])
        self.character_class = combo(['All classes'])
        self.league = combo(['All leagues'])
        self.sort = combo(['Newest first', 'Oldest first', 'Fastest first', 'Slowest first'])
        for widget in (self.mode, self.status, self.character_class, self.league, self.sort):
            filters.addWidget(widget)
            widget.currentTextChanged.connect(self.refresh)
        layout.addLayout(filters)
        splitter = QSplitter()
        self.runs = tree(['Character', 'Mode', 'Time', 'Status'])
        self.runs.currentItemChanged.connect(self.select)
        splitter.addWidget(self.runs)
        pane = QWidget()
        detail = QVBoxLayout(pane)
        self.summary = label('Select a run', 'section')
        self.summary.setWordWrap(True)
        detail.addWidget(self.summary)
        self.detail = tree(['Progression', 'Time', 'PB', 'Delta'])
        detail.addWidget(self.detail, 1)
        actions = QHBoxLayout()
        self.resume = button('Open Active Run', lambda: window.open_active(self.selected_id()))
        self.continue_softcore = button('Continue as Softcore',
                                        lambda: window.continue_softcore(self.selected_id()))
        self.delete = button('Delete…', self.delete_run)
        self.compare = button('Compare…', self.compare_run)
        for widget in (self.resume, self.continue_softcore, self.delete, self.compare):
            actions.addWidget(widget)
        detail.addLayout(actions)
        splitter.addWidget(pane)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

    def selected_id(self):
        current = self.runs.currentItem()
        return current.data(0, ROLE) if current else None

    def refresh(self):
        current = self.selected_id()
        runs = self.window.all_runs()
        for box, key, title in ((self.character_class, 'character_class', 'All classes'),
                                (self.league, 'league', 'All leagues')):
            selection = box.currentText()
            box.blockSignals(True)
            box.clear()
            box.addItems([title, *sorted({r[key] for r in runs if r[key]})])
            box.setCurrentText(selection)
            box.blockSignals(False)
        checks = ((self.mode, 'mode'), (self.status, 'status'), (self.character_class, 'character_class'),
                  (self.league, 'league'))
        runs = [r for r in runs if all(box.currentIndex() <= 0 or r[field].replace('_', ' ').casefold()
                                        == box.currentText().casefold() for box, field in checks)]
        sorting = self.sort.currentIndex()
        runs.sort(key=lambda r: r['created'] if sorting < 2 else r['elapsed'], reverse=sorting in (0, 3))
        self.runs.blockSignals(True)
        self.runs.clear()
        for run in runs:
            kind = ' · Zone' if 'zone_entries' in run else ' · Simple' if run.get('simple') else ''
            character = (run['character'] or 'Unknown character') + kind
            row = QTreeWidgetItem(self.runs, [character, run['mode'].title(),
                                              time_text(run['elapsed'], hours=True),
                                              run['status'].replace('_', ' ').title()])
            row.setData(0, ROLE, run['id'])
            row.setToolTip(0, f"{run['id']}\n{run['created']}")
            if run['id'] == current:
                self.runs.setCurrentItem(row)
        self.runs.blockSignals(False)
        self.select()

    def open(self, identifier):
        for box in (self.mode, self.status, self.character_class, self.league):
            box.setCurrentIndex(0)
        self.refresh()
        for i in range(self.runs.topLevelItemCount()):
            row = self.runs.topLevelItem(i)
            if row.data(0, ROLE) == identifier:
                self.runs.setCurrentItem(row)
                self.runs.scrollToItem(row)
                break

    def select(self, *_):
        run = self.window.find_run(self.selected_id())
        self.detail.clear()
        self.delete.setEnabled(bool(run) and self.window.writable)
        self.compare.setEnabled(bool(run and run['status'] != 'IN_PROGRESS'))
        self.resume.setEnabled(bool(run and run['status'] == 'IN_PROGRESS'))
        self.continue_softcore.setVisible(self.window.can_continue_softcore(run))
        if not run:
            self.summary.setText('Select a run')
            return
        simple = run.get('simple', False)
        zone_only = 'zone_entries' in run
        columns = ZONE_COLUMNS if zone_only else ['Act' if simple else 'Progression', 'Time', 'PB', 'Delta']
        self.detail.setColumnCount(len(columns))
        self.detail.setHeaderLabels(columns)
        self.detail.setColumnWidth(2, 145 if zone_only else 78)
        state = run['status'].replace('_', ' ').title()
        deaths = ''
        if run['mode'] == 'SOFTCORE':
            deaths = f"  ·  {len(run['deaths'])} deaths"
        elif run['status'] == 'DEAD':
            deaths = f"  ·  Died at {time_text(run['deaths'][-1]['campaign'], hours=True)}"
        run_type = '  ·  Zone based' if zone_only else '  ·  Simple Run' if simple else ''
        origin = '  ·  Started in Hardcore' if run.get('started_in_hardcore') else ''
        self.summary.setText(f"{run['character']}  ·  {run['character_class'] or '—'}  ·  {run['league'] or '—'}{run_type}\n"
                             f"{run['mode'].title()}{origin}  ·  {state}  ·  {time_text(run['elapsed'], hours=True)}{deaths}\n"
                             f"{run['created']}\n{run['id']}")
        engine = Engine(run)
        records = Records(self.window.history, run['mode'], run['id'],
                          self.window.settings['comparison'] == COMPARISONS[1])
        reference = 'campaign' if self.window.settings['reference'] == REFERENCES[1] else 'relative'
        for act in range(1, 7):
            entry = run['acts'].get(str(act))
            state = 'Completed' if entry and 'end' in entry else 'Incomplete' if entry else 'Not reached'
            record = records.act(act, force=True)
            done = bool(entry and 'end' in entry)
            duration = engine.act_duration(act) if done or not simple else None
            row = line(self.detail, f'Act {act}  ·  {state}', duration,
                       record.time if record and done else None)
            if zone_only:
                expected = self.window.campaign['zone_route'][str(act)]
                add_zone_entries(row, run, act, records, reference, expected)
            if not simple:
                add_progress(row, engine, act, records, reference, history=True)
        if run['deaths']:
            root = QTreeWidgetItem(self.detail, ['Deaths'])
            for index, death in enumerate(run['deaths'], 1):
                key = death.get('milestone')
                milestone = engine.items[key]['name'] if key in engine.items else '—'
                if zone_only:
                    prior = next((entry['name'] for entry in reversed(run['zone_entries'])
                                  if entry['campaign'] <= death['campaign']), None)
                    milestone = f'{prior} entered' if prior else '—'
                row = line(root, f"{index}  ·  Act {death['act']}  ·  {death['zone'] or 'Unknown zone'}",
                           death['campaign'])
                row.setToolTip(0, f"Act time {time_text(death['relative'])}\nPrevious split · {milestone}")

    def delete_run(self):
        self.window.delete(self.selected_id())

    def compare_run(self):
        first = self.window.find_run(self.selected_id())
        if not first:
            return
        others = [r for r in self.window.history if r['id'] != first['id'] and r['mode'] == first['mode']]
        if not others:
            self.window.notice('No other historical run in this game mode.')
            return
        second = self.window.choose('Compare Runs', 'Reference run',
                                    [(f"{r['character']}  ·  {r['created']}  ·  {r['id'][:8]}", r)
                                     for r in others])
        if second:
            self.window.show_comparison(first, second)


class Bests(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        header.addWidget(label('Personal Bests', 'heading'))
        header.addStretch()
        self.mode = combo(MODES)
        self.mode.currentTextChanged.connect(self.refresh)
        header.addWidget(self.mode)
        layout.addLayout(header)
        frame, self.value, self.detail = card('Best Campaign')
        layout.addWidget(frame)
        self.records = tree(['Record', 'Duration', 'Run'])
        self.records.itemActivated.connect(self.open)
        self.records.itemClicked.connect(self.open)
        layout.addWidget(self.records, 1)

    def refresh(self):
        mode = self.mode.currentText().upper()
        records = Records(self.window.history, mode)
        best = records.campaign
        self.value.setText(time_text(best.time if best else None, hours=True))
        self.detail.setText(f"{best.run['character_class'] or '—'}  ·  {best.run['id']}" if best else '—')
        self.records.clear()

        def add(parent, name, record):
            row = QTreeWidgetItem(parent, [name, time_text(record.time if record else None),
                                           record.run['id'][:12] if record else '—'])
            row.setFont(1, mono())
            if record:
                row.setData(0, ROLE, record.run['id'])
                row.setToolTip(2, record.run['id'])

        acts = QTreeWidgetItem(self.records, ['Acts'])
        for act in range(1, 7):
            add(acts, f'Act {act}', records.act(act, force=True))
        segments = QTreeWidgetItem(self.records, ['Segments'])
        definitions = self.window.campaign['segments']
        for act in sorted({segment['act'] for segment in definitions}):
            row = QTreeWidgetItem(segments, [f'Act {act}'])
            for segment in definitions:
                if segment['act'] == act:
                    add(row, segment['name'], records.segment(segment['id']))
        trials = QTreeWidgetItem(self.records, ['Trials'])
        for trial in self.window.campaign['trials']:
            add(trials, trial['name'], records.trial(trial['id']))
        self.records.expandAll()

    def open(self, row, _):
        if identifier := row.data(0, ROLE):
            self.window.open_history(identifier)


class Settings(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        layout = QVBoxLayout(self)
        layout.addWidget(label('Settings', 'heading'))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        panel = QWidget()
        scroll.setWidget(panel)
        layout.addWidget(scroll, 1)
        form = QFormLayout(panel)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setVerticalSpacing(12)
        form.addRow(label('Game Integration', 'section'))
        self.path = QLineEdit(window.settings['path'])
        self.path.setPlaceholderText('Select your game’s Client.txt')
        location = QHBoxLayout()
        location.addWidget(self.path, 1)
        location.addWidget(button('Browse…', self.browse))
        form.addRow('Client.txt', location)
        self.status = label('No log selected', muted=True)
        self.status.setWordWrap(True)
        form.addRow('Log status', self.status)
        form.addRow(label('Leagues', 'section'))
        self.leagues = combo(window.settings['leagues'])
        self.leagues.setPlaceholderText('No saved leagues')
        saved_leagues = QHBoxLayout()
        saved_leagues.addWidget(self.leagues, 1)
        remove = button('Remove', lambda: self.leagues.removeItem(self.leagues.currentIndex()))
        remove.setEnabled(self.leagues.currentIndex() >= 0)
        self.leagues.currentIndexChanged.connect(lambda index: remove.setEnabled(index >= 0))
        saved_leagues.addWidget(remove)
        form.addRow('Saved leagues', saved_leagues)
        self.league_name = QLineEdit()
        self.league_name.setPlaceholderText('League name')
        self.league_name.returnPressed.connect(self.add_league)
        new_league = QHBoxLayout()
        new_league.addWidget(self.league_name, 1)
        new_league.addWidget(button('Add', self.add_league))
        form.addRow('New league', new_league)
        form.addRow(label('Global Hotkeys', 'section'))
        self.hotkeys = {}
        for action, text in window.settings['hotkeys'].items():
            field = self.hotkeys[action] = QLineEdit(text)
            field.setPlaceholderText('Disabled')
            form.addRow(action, field)
        self.hotkey_status = label('', muted=True)
        self.hotkey_status.setWordWrap(True)
        form.addRow(self.hotkey_status)
        form.addRow(label('Display Preferences', 'section'))
        self.reference = combo(REFERENCES)
        self.reference.setCurrentText(window.settings['reference'])
        form.addRow('Time reference', self.reference)
        self.comparison = combo(COMPARISONS)
        self.comparison.setCurrentText(window.settings['comparison'])
        form.addRow('PB comparison', self.comparison)
        self.mode = combo(MODES)
        self.mode.setCurrentText(window.settings['mode'])
        form.addRow('Default game mode', self.mode)
        self.milestone_type = combo(MILESTONE_TYPES)
        self.milestone_type.setCurrentText(window.settings['milestone_type'])
        form.addRow('Preferred milestone type', self.milestone_type)
        self.autoscroll = QCheckBox('Follow the current milestone')
        self.autoscroll.setChecked(window.settings['autoscroll'])
        form.addRow(self.autoscroll)
        self.geometry = QCheckBox('Remember size and placement')
        self.geometry.setChecked(window.settings['remember'])
        form.addRow(self.geometry)
        form.addRow(label('Timer Overlay', 'section'))
        self.show_overlay = QCheckBox('Show timer while Path of Exile 2 is in focus')
        self.show_overlay.setChecked(window.settings['show_overlay'])
        form.addRow(self.show_overlay)
        self.lock_overlay = QCheckBox('Lock overlay position (click-through)')
        self.lock_overlay.setChecked(window.settings['lock_overlay'])
        form.addRow(self.lock_overlay)
        form.addRow(button('Save Settings', self.save))

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Select Client.txt', self.path.text(),
                                              'Text files (*.txt);;All files (*)')
        if path:
            self.path.setText(path)

    def add_league(self):
        name = self.league_name.text().strip()
        if not name:
            return
        for index in range(self.leagues.count()):
            if self.leagues.itemText(index).casefold() == name.casefold():
                self.leagues.setCurrentIndex(index)
                break
        else:
            self.leagues.addItem(name)
            self.leagues.setCurrentIndex(self.leagues.count() - 1)
        self.league_name.clear()

    def save(self):
        self.window.apply_settings(dict(path=self.path.text().strip(),
                                        leagues=[self.leagues.itemText(i) for i in range(self.leagues.count())],
                                        hotkeys={key: field.text().strip() for key, field in self.hotkeys.items()},
                                        reference=self.reference.currentText(),
                                        comparison=self.comparison.currentText(), mode=self.mode.currentText(),
                                        milestone_type=self.milestone_type.currentText(),
                                        show_overlay=self.show_overlay.isChecked(),
                                        lock_overlay=self.lock_overlay.isChecked(),
                                        autoscroll=self.autoscroll.isChecked(), remember=self.geometry.isChecked()))
