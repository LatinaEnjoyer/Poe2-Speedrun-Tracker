"""Application orchestration and the persistent desktop shell."""
from copy import deepcopy
from pathlib import Path
from threading import Event as StopEvent, Thread

from PySide6.QtCore import QByteArray, QObject, QPoint, QSignalBlocker, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFrame, QFormLayout,
                               QComboBox, QHBoxLayout, QInputDialog, QLineEdit, QMainWindow, QMessageBox,
                               QStackedWidget, QStyle, QVBoxLayout, QWidget)

from .engine import Engine, can_continue_softcore, load_campaign, new_run, upgrade_active_triggers
from .hotkeys import Hotkeys
from .log import LogTail
from .overlay import FocusedGame, TimerOverlay
from .pages import Bests, COMPARISONS, History, Live, MILESTONE_TYPES, MODES, REFERENCES, Settings
from .records import Records, zone_entry_act, zone_entry_time
from .storage import StorageError
from .widgets import button, combo, label, line, property_style, tree

CHARACTER_CLASSES = (
    'Druid', 'Duelist', 'Huntress', 'Mercenary', 'Monk',
    'Ranger', 'Shadow', 'Sorceress', 'Warrior', 'Witch',
)

DEFAULTS = dict(path='', leagues=[], reference=REFERENCES[0], comparison=COMPARISONS[0], mode=MODES[0],
                milestone_type=MILESTONE_TYPES[0], autoscroll=True, remember=True, placement='',
                show_overlay=False, lock_overlay=True, overlay_offset=[24, 24],
                hotkeys={'Start / Pause / Resume': 'F6', 'Manual Split': 'F7',
                         'Undo Last Split': 'F8', 'Reset Run': 'F9'})


class MonitorSignals(QObject):
    sample = Signal(int, list, str)


def monitor(tail, generation, stop, signals):
    last_status = None
    while not stop.is_set():
        try:
            events = tail.poll()
            status = 'Client.txt connected'
        except OSError as error:
            events = []
            status = f'Log unavailable · {error.strerror or type(error).__name__}'
        if not stop.is_set() and (events or status != last_status):
            signals.sample.emit(generation, events, status)
        last_status = status
        stop.wait(0.20)


class Window(QMainWindow):
    def __init__(self, repository):
        super().__init__()
        self.repository = repository
        self.setWindowTitle('Path of Exile 2 Campaign Tracker')
        assets = Path(__file__).resolve().parents[1] / 'assets'
        self.idle_icon = QIcon(str(assets / 'tracker.ico'))
        self.running_icon = QIcon(str(assets / 'tracker-running.ico'))
        self.setWindowIcon(self.idle_icon)
        self.resize(1120, 780)
        self.setMinimumSize(720, 550)
        self.campaign = load_campaign()
        self.writable = True
        self.settings = deepcopy(DEFAULTS)
        self.history = []
        self.engine = None
        self.timer_warning = None
        self.paused_runs = {}
        self.reference_history = []
        errors = []
        try:
            settings = self.repository.read('settings', {})
            self.settings.update(settings)
            self.settings['hotkeys'] = DEFAULTS['hotkeys'] | settings.get('hotkeys', {})
        except (StorageError, TypeError) as error:
            errors.append(str(error))
            self.settings = deepcopy(DEFAULTS)
        try:
            store = self.repository.read('runs', {})
            self.history = store.get('history', [])
            self.paused_runs = {run['id']: run for run in store.get('paused', [])}
            active = store.get('active')
            if not active and self.paused_runs:
                active = self.paused_runs.pop(next(iter(self.paused_runs)))
            if active:
                upgrade_active_triggers(active, self.campaign)
                self.engine = Engine(active)
        except (StorageError, KeyError, TypeError) as error:
            self.writable = False
            errors.append(f'Run data unavailable · {error}')
        self.reference_history = list(self.history)
        self.storage_error = ''
        self.setCentralWidget(body := QWidget())
        shell = QHBoxLayout(body)
        shell.setContentsMargins(10, 10, 10, 10)
        self.sidebar = QFrame()
        self.sidebar.setObjectName('sidebar')
        rail = QVBoxLayout(self.sidebar)
        self.wordmark = label('Campaign Tracker', 'section')
        rail.addWidget(self.wordmark)
        self.nav = []
        self.stack = QStackedWidget()
        self.live = Live(self)
        self.simple_live = Live(self, simple=True)
        self.history_page = History(self)
        self.bests = Bests(self)
        self.settings_page = Settings(self)
        icons = (QStyle.StandardPixmap.SP_MediaPlay, QStyle.StandardPixmap.SP_MediaSeekForward,
                 QStyle.StandardPixmap.SP_FileDialogDetailedView,
                 QStyle.StandardPixmap.SP_DialogApplyButton, QStyle.StandardPixmap.SP_FileDialogContentsView)
        for index, (text, icon, page) in enumerate(zip(
                ('Live Run', 'Simple Run', 'Run History', 'Personal Bests', 'Settings'), icons,
                (self.live, self.simple_live, self.history_page, self.bests, self.settings_page))):
            widget = button(text, lambda checked=False, i=index: self.page(i))
            widget.setObjectName('nav')
            widget.setIcon(self.style().standardIcon(icon))
            widget.setToolTip(text)
            self.nav.append((text, widget))
            rail.addWidget(widget)
            self.stack.addWidget(page)
        rail.addStretch()
        self.connection = label('No log selected', muted=True)
        self.connection.setWordWrap(True)
        self.connection.setMaximumWidth(145)
        rail.addWidget(self.connection)
        shell.addWidget(self.sidebar)
        main = QVBoxLayout()
        self.active_bar = QWidget()
        active_layout = QHBoxLayout(self.active_bar)
        active_layout.setContentsMargins(0, 0, 0, 0)
        active_layout.addWidget(label('Active Runs'))
        self.active_picker = QComboBox()
        self.active_picker.setAccessibleName('Active Runs')
        self.active_picker.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.active_picker.setMinimumContentsLength(28)
        self.active_picker.currentIndexChanged.connect(self.pick_active_run)
        active_layout.addWidget(self.active_picker, 1)
        main.addWidget(self.active_bar)
        main.addWidget(self.stack, 1)
        shell.addLayout(main, 1)
        self.hotkeys = Hotkeys(QApplication.instance(), self.hotkey)
        self.hotkey_status()
        self.monitor_signals = MonitorSignals()
        self.monitor_signals.sample.connect(self.handle_log)
        self.generation = 0
        self.stop_monitor = StopEvent()
        self.restart_monitor()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.live.tick)
        self.timer.timeout.connect(self.simple_live.tick)
        self.timer.start(250)
        self.game_focus = FocusedGame()
        self.overlay = TimerOverlay()
        self.overlay.offset = QPoint(*self.settings['overlay_offset'])
        self.overlay.moved.connect(self.save_overlay_position)
        self.overlay_timer = QTimer(self)
        self.overlay_timer.setInterval(100)
        self.overlay_timer.timeout.connect(self.update_overlay)
        self.apply_overlay_settings()
        self.checkpoint = QTimer(self)
        self.checkpoint.timeout.connect(self.periodic_save)
        self.checkpoint.start(5000)
        if self.settings['remember'] and self.settings['placement']:
            self.restoreGeometry(QByteArray.fromBase64(self.settings['placement'].encode('ascii')))
        self.open_active()
        self.refresh_active_picker()
        if errors:
            QTimer.singleShot(0, lambda: self.notice('\n'.join(errors), 15000))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'connection'):
            compact = self.width() < 980
            self.sidebar.setFixedWidth(54 if compact else 170)
            self.wordmark.setText('PoE' if compact else 'Campaign Tracker')
            for title, widget in self.nav:
                widget.setText('' if compact else title)
            self.update_connection(self.connection.toolTip() or 'No log selected')
            self.centralWidget().layout().activate()

    def page(self, index):
        self.stack.setCurrentIndex(index)
        for i, (_, widget) in enumerate(self.nav):
            property_style(widget, 'active', index == i)
        current = self.stack.currentWidget()
        if current in (self.live, self.simple_live, self.history_page, self.bests):
            current.refresh()

    def notice(self, text, duration=6000):
        self.statusBar().showMessage(text, duration)

    def update_connection(self, status):
        self.connection.setToolTip(status)
        self.connection.setText(('●' if status.endswith('connected') else '○') if self.width() < 980 else status)
        self.settings_page.status.setText(status)

    def restart_monitor(self, *, prime=False):
        self.stop_monitor.set()
        self.generation += 1
        self.stop_monitor = StopEvent()
        path = self.settings['path']
        self.update_connection('Opening Client.txt…' if path else 'No log selected')
        if path:
            tail = LogTail(path)
            if prime:
                try:
                    tail.poll()
                except OSError:
                    pass
            Thread(target=monitor, args=(tail, self.generation, self.stop_monitor, self.monitor_signals),
                   name='ClientLog', daemon=True).start()

    def handle_log(self, generation, events, status):
        if generation != self.generation:
            return
        self.update_connection(status)
        if self.engine and self.engine.running:
            changed = False
            for event in events:
                if not self.engine.running:
                    break
                if self.engine.event(event):
                    changed = True
            if changed:
                self.change(True)
        elif self.engine and self.engine.active:
            self.check_paused_activity(events)

    def check_paused_activity(self, events):
        if self.timer_warning and self.timer_warning[0] == 'milestone':
            return
        warning = self.timer_warning
        for event in events:
            if milestone := self.engine.paused_milestone(event):
                warning = ('milestone', f'Detected: {milestone}')
                break
            if event.kind == 'combat' and warning is None:
                warning = ('combat', 'Combat activity detected')
        if warning != self.timer_warning:
            self.timer_warning = warning
            self.refresh_runs()

    def timer_warning_title(self):
        if not self.timer_warning or not self.engine or not self.engine.active or self.engine.running:
            return ''
        running_before = self.engine.run['started']
        title = 'Timer paused' if running_before else 'Timer not started'
        hotkey = self.settings['hotkeys']['Start / Pause / Resume']
        if hotkey:
            title += f' · Press {hotkey}'
        return title

    def save_runs(self):
        if not self.writable:
            return False
        active = self.engine.snapshot() if self.engine and self.engine.active else None
        try:
            self.repository.write('runs', dict(active=active, paused=list(self.paused_runs.values()),
                                               history=self.history))
            self.storage_error = ''
            return True
        except StorageError as error:
            self.storage_error = str(error)
            self.notice(self.storage_error, 15000)
            return False

    def periodic_save(self):
        if (self.engine and self.engine.running) or self.storage_error:
            self.save_runs()

    def save_settings(self):
        try:
            self.repository.write('settings', self.settings)
            return True
        except StorageError as error:
            self.notice(str(error), 15000)
            return False

    def change(self, changed):
        if not changed:
            return
        if self.engine and not self.engine.active:
            snapshot = self.engine.snapshot()
            if not any(r['id'] == snapshot['id'] for r in self.history):
                self.history.append(snapshot)
        self.save_runs()
        self.refresh_runs()

    def refresh_runs(self):
        icon = self.running_icon if self.engine and self.engine.running else self.idle_icon
        if self.windowIcon().cacheKey() != icon.cacheKey():
            self.setWindowIcon(icon)
        self.refresh_active_picker()
        if self.overlay_timer.isActive():
            self.update_overlay()
        self.live.refresh()
        self.simple_live.refresh()
        current = self.stack.currentWidget()
        if current in (self.history_page, self.bests):
            current.refresh()

    def refresh_active_picker(self):
        selected = self.engine.run['id'] if self.engine and self.engine.active else None
        runs = self.active_runs()
        with QSignalBlocker(self.active_picker):
            self.active_picker.clear()
            if selected is None and runs:
                self.active_picker.addItem('Select an active run…')
            for run in sorted(runs, key=lambda run: (run['created'], run['id'])):
                kind = 'Simple' if run.get('simple') else 'Zone based' if 'zone_entries' in run else 'Objectives based'
                character = run['character'] or 'Unidentified character'
                identity = f"{character} · {run['character_class']}" if run['character_class'] else character
                state = 'Running' if run['id'] == selected and self.engine.running else (
                    'Paused' if run['started'] else 'Ready')
                self.active_picker.addItem(f"{identity} · {kind} · {state} · {run['id'][:6]}", run['id'])
            if selected is not None:
                self.active_picker.setCurrentIndex(self.active_picker.findData(selected))
        self.active_bar.setVisible(bool(runs))

    def pick_active_run(self, index):
        if identifier := self.active_picker.itemData(index):
            self.open_active(identifier)

    def active_runs(self):
        selected = [self.engine.snapshot()] if self.engine and self.engine.active else []
        return selected + list(self.paused_runs.values())

    def activate_run(self, run):
        if not self.writable:
            return
        previous_engine = self.engine
        previous_paused = self.paused_runs
        previous_history = self.history
        was_running = bool(previous_engine and previous_engine.running)
        self.paused_runs = dict(previous_paused)
        if previous_engine and previous_engine.active:
            previous_engine.pause()
            self.paused_runs[previous_engine.run['id']] = previous_engine.snapshot()
        self.paused_runs.pop(run['id'], None)
        self.history = [entry for entry in self.history if entry['id'] != run['id']]
        upgrade_active_triggers(run, self.campaign)
        self.engine = Engine(run)
        if not self.save_runs():
            self.engine = previous_engine
            self.paused_runs = previous_paused
            self.history = previous_history
            if was_running:
                previous_engine.resume()
            self.refresh_active_picker()
            return
        self.reference_history = list(self.history)
        self.timer_warning = None
        self.restart_monitor(prime=True)
        page = self.run_page(run)
        page.inspect = None
        page.follow = True
        self.refresh_runs()
        self.open_active()

    def new(self, *, simple=False):
        if not self.writable:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('New Simple Run' if simple else 'New Run')
        form = QFormLayout(dialog)
        name = QLineEdit()
        name.setPlaceholderText('Auto-detect on level-up')
        char_class = combo(CHARACTER_CLASSES)
        char_class.setPlaceholderText('Auto-detect on level-up')
        char_class.setCurrentIndex(-1)
        league = combo(['No league'])
        league.addItems(self.settings['leagues'])
        mode = combo(MODES)
        mode.setCurrentText(self.settings['mode'])
        for title, widget in (('Character name', name), ('Character class', char_class),
                              ('League', league), ('Game mode', mode)):
            form.addRow(title, widget)
        if not simple:
            milestone_type = combo(MILESTONE_TYPES)
            milestone_type.setObjectName('milestoneType')
            milestone_type.setCurrentText(self.settings['milestone_type'])
            form.addRow('Milestone type', milestone_type)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        create = controls.button(QDialogButtonBox.StandardButton.Ok)

        def update_create():
            create.setEnabled(bool(name.text().strip()) == (char_class.currentIndex() >= 0))

        update_create()
        name.textChanged.connect(update_create)
        char_class.currentIndexChanged.connect(update_create)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        if dialog.exec():
            selected_league = league.currentText() if league.currentIndex() > 0 else ''
            run = new_run(self.campaign, name.text().strip(), char_class.currentText(),
                          selected_league, mode.currentText().upper(), simple=simple,
                          zone_only=not simple and milestone_type.currentIndex() == 1)
            self.activate_run(run)

    def toggle(self):
        if not self.engine or not self.engine.active:
            return
        self.timer_warning = None
        if self.engine.running:
            changed = self.engine.pause()
            self.restart_monitor(prime=True)
        else:
            self.restart_monitor(prime=True)
            changed = self.engine.resume()
        self.change(changed)

    def manual_item(self, key):
        if self.engine and self.engine.active and self.engine.run['started']:
            for trial in self.engine.campaign['trials']:
                if trial.get('milestone') == key and self.engine.trial(trial['id'], 'SUCCESS'):
                    self.change(True)
                    return
            self.change(self.engine.split(key))

    def choose(self, title, prompt, choices):
        if not choices:
            return None
        captions = [caption for caption, _ in choices]
        caption, accepted = QInputDialog.getItem(self, title, prompt, captions, editable=False)
        return choices[captions.index(caption)][1] if accepted else None

    def split(self):
        if not self.engine or not self.engine.active or not self.engine.run['started']:
            return
        if 'zone_entries' in self.engine.run:
            zone = self.engine.zone
            if zone in self.engine.campaign.get('zone_exclusions', ()):
                self.notice('The current zone has no split.')
            elif zone and self.engine.record_zone(zone, self.engine.elapsed()):
                self.change(True)
            else:
                self.notice('The current zone has already been recorded.' if zone else 'No zone detected yet.')
            return
        choices = self.engine.choices()
        if len(choices) > 1:
            key = self.choose('Manual Split', 'Milestone', [(i['name'], i['id']) for i in choices])
        else:
            key = choices[0]['id'] if choices else None
        if key:
            self.manual_item(key)

    def manual_act_split(self):
        if self.engine and self.engine.active:
            item = next(item for item in self.engine.items.values()
                        if item['kind'] == 'boundary' and item['act'] == self.engine.run['act'])
            self.change(self.engine.split(item['id']))

    def undo(self):
        if self.engine and self.engine.run['status'] in ('IN_PROGRESS', 'COMPLETED'):
            if not self.engine.active:
                if not self.confirm('Undo Campaign Finish', 'Reopen this run in a paused state?'):
                    return
                self.history = [r for r in self.history if r['id'] != self.engine.run['id']]
            changed = (self.engine.undo_zone_split() if 'zone_entries' in self.engine.run
                       else self.engine.undo())
            if changed:
                self.change(True)
            else:
                self.notice('There is no split to undo.')

    def confirm(self, title, text):
        if not self.isActiveWindow():
            QApplication.alert(self)
        return QMessageBox.question(self, title, text, QMessageBox.StandardButton.Yes |
                                    QMessageBox.StandardButton.No, QMessageBox.StandardButton.No
                                    ) == QMessageBox.StandardButton.Yes

    def death(self):
        if not self.engine or not self.engine.active:
            return
        if self.engine.run['mode'] == 'HARDCORE' and not self.confirm(
                'Register Hardcore Death', 'End this run and save it as dead?'):
            return
        self.change(self.engine.death())

    def can_continue_softcore(self, run):
        return self.writable and can_continue_softcore(run)

    def continue_softcore(self, identifier=None):
        run = self.find_run(identifier) if identifier else self.engine.snapshot() if self.engine else None
        if not self.can_continue_softcore(run):
            return
        engine = Engine(deepcopy(run))
        engine.continue_softcore()
        self.activate_run(engine.run)

    def abandon(self):
        if not self.engine or not self.engine.active:
            return
        if self.confirm('Abandon Run', 'Stop the timer and save this run as abandoned?'):
            self.change(self.engine.finish('ABANDONED'))

    def find_run(self, identifier):
        if self.engine and self.engine.run['id'] == identifier:
            return self.engine.snapshot()
        if identifier in self.paused_runs:
            return self.paused_runs[identifier]
        return next((r for r in self.history if r['id'] == identifier), None)

    def all_runs(self):
        return self.active_runs() + self.history

    def live_records(self):
        run = self.engine.run
        history = self.reference_history if self.engine.active else self.history
        return Records(history, run['mode'], run['id'],
                       self.settings['comparison'] == COMPARISONS[1])

    def open_active(self, identifier=None):
        if identifier in self.paused_runs:
            self.activate_run(deepcopy(self.paused_runs[identifier]))
            return
        page = self.run_page(self.engine.run) if self.engine else self.live
        self.page(self.stack.indexOf(page))

    def run_page(self, run):
        return self.simple_live if run.get('simple') else self.live

    def open_history(self, identifier):
        self.page(self.stack.indexOf(self.history_page))
        self.history_page.open(identifier)

    def delete(self, identifier):
        run = self.find_run(identifier)
        if not run or not self.writable or not self.confirm(
                'Delete Run', f"Permanently delete the run for {run['character']}?"):
            return
        previous = self.history
        paused = self.paused_runs
        engine = self.engine
        self.history = [r for r in self.history if r['id'] != identifier]
        self.paused_runs = {key: run for key, run in paused.items() if key != identifier}
        if self.engine and self.engine.run['id'] == identifier:
            self.engine = None
        if not self.save_runs():
            self.history = previous
            self.paused_runs = paused
            self.engine = engine
        self.refresh_runs()

    def show_comparison(self, first, second):
        dialog = QDialog(self)
        dialog.setWindowTitle('Run Comparison')
        dialog.resize(780, 620)
        layout = QVBoxLayout(dialog)
        layout.addWidget(label(f"{first['character']} vs {second['character']}  ·  {first['mode'].title()}", 'section'))
        table = tree(['Progression', 'Run', 'Reference', 'Delta'])
        layout.addWidget(table)
        left = Engine(first)
        right = Engine(second)
        line(table, 'Campaign', first['elapsed'], second['elapsed'])
        reference = 'campaign' if self.settings['reference'] == REFERENCES[1] else 'relative'
        act_only = first.get('simple') or second.get('simple')
        for act in range(1, 7):
            row = line(table, f'Act {act}', left.act_duration(act), right.act_duration(act))
            if act_only:
                continue
            zone_a, zone_b = first.get('zone_entries'), second.get('zone_entries')
            if zone_a is not None and zone_b is not None:
                a = {e['name']: zone_entry_time(first, e, reference) for e in zone_a if zone_entry_act(first, e) == act}
                b = {e['name']: zone_entry_time(second, e, reference) for e in zone_b if zone_entry_act(second, e) == act}
                for name in a | b:
                    line(row, f'{name} entered', a.get(name), b.get(name))
            items = left.items | right.items if zone_a is None and zone_b is None else {}
            for key, item in items.items():
                if item['act'] == act:
                    line(row, item['name'], first['splits'].get(key, {}).get(reference),
                         second['splits'].get(key, {}).get(reference))
            left_segments = {s['id']: s for s in left.campaign['segments']}
            right_segments = {s['id']: s for s in right.campaign['segments']}
            for key, definition in (left_segments | right_segments).items():
                if definition['act'] != act:
                    continue
                a = left.segment_result(left_segments[key]) if key in left_segments else (None, False)
                b = right.segment_result(right_segments[key]) if key in right_segments else (None, False)
                line(row, definition['name'], a[0] if a[1] else None, b[0] if b[1] else None)
        dialog.exec()

    def hotkey(self, name):
        handlers = {'Start / Pause / Resume': self.toggle, 'Manual Split': self.split,
                    'Undo Last Split': self.undo, 'Reset Run': self.abandon}
        handlers[name]()

    def hotkey_status(self):
        conflicts = self.hotkeys.register(self.settings['hotkeys'])
        self.settings_page.hotkey_status.setText('\n'.join(conflicts) if conflicts else 'Enabled shortcuts registered')

    def set_reference(self, reference):
        self.settings['reference'] = reference
        with QSignalBlocker(self.settings_page.reference):
            self.settings_page.reference.setCurrentText(reference)
        self.save_settings()
        self.live.refresh()

    def apply_settings(self, data):
        rebuild_monitor = self.settings['path'] != data['path']
        self.settings.update(data)
        self.live.apply_settings()
        self.hotkey_status()
        self.apply_overlay_settings()
        if rebuild_monitor:
            self.restart_monitor()
        if self.save_settings():
            self.notice('Settings saved')
        self.live.refresh()
        self.simple_live.refresh()

    def apply_overlay_settings(self):
        self.overlay.set_locked(self.settings['lock_overlay'])
        if self.settings['show_overlay']:
            self.overlay_timer.start()
            self.update_overlay()
        else:
            self.overlay_timer.stop()
            self.overlay.hide()

    def update_overlay(self):
        bounds = self.game_focus.rect() if self.engine and self.engine.run['status'] != 'COMPLETED' else None
        self.overlay.update_timer(bounds, self.engine.elapsed() if bounds else None, self.timer_warning_title())

    def save_overlay_position(self, point):
        self.settings['overlay_offset'] = [point.x(), point.y()]
        self.save_settings()

    def closeEvent(self, event):
        if self.engine and self.engine.running and not self.confirm(
                'Timer is running', 'Close the tracker and save this run paused?'):
            event.ignore()
            return
        if (self.engine or self.paused_runs) and self.writable and not self.save_runs():
            if not self.confirm('Save Failed', f'{self.storage_error}\n\nClose anyway?'):
                event.ignore()
                return
        if self.settings['remember']:
            self.settings['placement'] = bytes(self.saveGeometry().toBase64()).decode('ascii')
            self.save_settings()
        self.stop_monitor.set()
        self.overlay_timer.stop()
        self.overlay.close()
        self.hotkeys.clear()
        super().closeEvent(event)
