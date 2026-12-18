"""Application orchestration and the persistent desktop shell."""
from copy import deepcopy
from threading import Event as StopEvent, Thread

from PySide6.QtCore import QByteArray, QObject, QSignalBlocker, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFrame, QFormLayout,
                               QHBoxLayout, QInputDialog, QLineEdit, QMainWindow, QMessageBox,
                               QStackedWidget, QStyle, QVBoxLayout, QWidget)

from .engine import Engine, load_campaign, new_run, upgrade_active_triggers
from .hotkeys import Hotkeys
from .log import LogTail
from .pages import Bests, COMPARISONS, History, Live, MODES, REFERENCES, Settings
from .records import Records
from .storage import StorageError
from .widgets import button, combo, label, line, property_style, tree

CHARACTER_CLASSES = (
    'Druid', 'Duelist', 'Huntress', 'Mercenary', 'Monk',
    'Ranger', 'Shadow', 'Sorceress', 'Warrior', 'Witch',
)

DEFAULTS = dict(path='', leagues=[], reference=REFERENCES[0], comparison=COMPARISONS[0], mode=MODES[0],
                autoscroll=True, remember=True, placement='',
                hotkeys={'Start / Pause / Resume': 'F6', 'Manual Split': 'F7',
                         'Undo Last Split': 'F8', 'Reset Run': 'F9'})


class MonitorSignals(QObject):
    sample = Signal(int, list, str)


def monitor(path, generation, stop, signals):
    tail = LogTail(path)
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
        self.resize(1120, 780)
        self.setMinimumSize(720, 550)
        self.campaign = load_campaign()
        self.writable = True
        self.settings = deepcopy(DEFAULTS)
        self.history = []
        self.engine = None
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
            active = store.get('active')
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
        shell.addWidget(self.stack, 1)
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
        self.checkpoint = QTimer(self)
        self.checkpoint.timeout.connect(self.periodic_save)
        self.checkpoint.start(5000)
        if self.settings['remember'] and self.settings['placement']:
            self.restoreGeometry(QByteArray.fromBase64(self.settings['placement'].encode('ascii')))
        self.open_active()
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

    def restart_monitor(self):
        self.stop_monitor.set()
        self.generation += 1
        self.stop_monitor = StopEvent()
        path = self.settings['path']
        self.update_connection('Opening Client.txt…' if path else 'No log selected')
        if path:
            Thread(target=monitor, args=(path, self.generation, self.stop_monitor, self.monitor_signals),
                   name='ClientLog', daemon=True).start()

    def handle_log(self, generation, events, status):
        if generation != self.generation:
            return
        self.update_connection(status)
        if self.engine and self.engine.active:
            changed = False
            for event in events:
                if self.engine.event(event):
                    changed = True
            if changed:
                self.change(True)

    def save_runs(self):
        if not self.writable:
            return False
        active = self.engine.snapshot() if self.engine and self.engine.active else None
        try:
            self.repository.write('runs', dict(active=active, history=self.history))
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
        self.live.refresh()
        self.simple_live.refresh()
        current = self.stack.currentWidget()
        if current in (self.history_page, self.bests):
            current.refresh()

    def new(self, *, simple=False):
        if not self.writable or self.engine and self.engine.active:
            self.notice('The current run must be finished or abandoned first.')
            return
        dialog = QDialog(self)
        dialog.setWindowTitle('New Simple Run' if simple else 'New Run')
        form = QFormLayout(dialog)
        name = QLineEdit()
        char_class = combo(CHARACTER_CLASSES)
        char_class.setPlaceholderText('Select a class')
        char_class.setCurrentIndex(-1)
        league = combo(['No league'])
        league.addItems(self.settings['leagues'])
        mode = combo(MODES)
        mode.setCurrentText(self.settings['mode'])
        for title, widget in (('Character name', name), ('Character class', char_class),
                              ('League', league), ('Game mode', mode)):
            form.addRow(title, widget)
        controls = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        create = controls.button(QDialogButtonBox.StandardButton.Ok)

        def update_create():
            create.setEnabled(bool(name.text().strip()) and char_class.currentIndex() >= 0)

        update_create()
        name.textChanged.connect(update_create)
        char_class.currentIndexChanged.connect(update_create)
        controls.accepted.connect(dialog.accept)
        controls.rejected.connect(dialog.reject)
        form.addRow(controls)
        if dialog.exec():
            selected_league = league.currentText() if league.currentIndex() > 0 else ''
            run = new_run(self.campaign, name.text().strip(), char_class.currentText(),
                          selected_league, mode.currentText().upper(), simple=simple)
            self.engine = Engine(run)
            self.reference_history = list(self.history)
            self.live.inspect = None
            self.live.follow = True
            self.change(True)
            self.open_active()

    def toggle(self):
        if not self.engine or not self.engine.active:
            return
        self.change(self.engine.pause() if self.engine.running else self.engine.resume())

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
        choices = self.engine.choices()
        if len(choices) > 1:
            key = self.choose('Manual Split', 'Milestone', [(i['name'], i['id']) for i in choices])
        else:
            key = choices[0]['id'] if choices else None
        if key:
            self.manual_item(key)

    def undo(self):
        if self.engine and self.engine.run['status'] in ('IN_PROGRESS', 'COMPLETED'):
            if not self.engine.active:
                if not self.confirm('Undo Campaign Finish', 'Reopen this run in a paused state?'):
                    return
                self.history = [r for r in self.history if r['id'] != self.engine.run['id']]
            if self.engine.undo():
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

    def abandon(self):
        if not self.engine or not self.engine.active:
            return
        if self.confirm('Abandon Run', 'Stop the timer and save this run as abandoned?'):
            self.change(self.engine.finish('ABANDONED'))

    def find_run(self, identifier):
        if self.engine and self.engine.run['id'] == identifier:
            return self.engine.snapshot()
        return next((r for r in self.history if r['id'] == identifier), None)

    def all_runs(self):
        active = [self.engine.snapshot()] if self.engine and self.engine.active else []
        return active + self.history

    def live_records(self):
        run = self.engine.run
        history = self.reference_history if self.engine.active else self.history
        return Records(history, run['mode'], run['id'],
                       self.settings['comparison'] == COMPARISONS[1])

    def open_active(self):
        simple = self.engine and self.engine.run.get('simple')
        self.page(self.stack.indexOf(self.simple_live if simple else self.live))

    def open_history(self, identifier):
        self.page(self.stack.indexOf(self.history_page))
        self.history_page.open(identifier)

    def delete(self, identifier):
        run = self.find_run(identifier)
        if not run or not self.writable or not self.confirm(
                'Delete Run', f"Permanently delete the run for {run['character']}?"):
            return
        previous = self.history
        engine = self.engine
        self.history = [r for r in self.history if r['id'] != identifier]
        if self.engine and self.engine.run['id'] == identifier:
            self.engine = None
        if not self.save_runs():
            self.history = previous
            self.engine = engine
        self.change(True)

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
            items = left.items | right.items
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
        if rebuild_monitor:
            self.restart_monitor()
        if self.save_settings():
            self.notice('Settings saved')
        self.live.refresh()
        self.simple_live.refresh()

    def closeEvent(self, event):
        if self.engine and self.writable and not self.save_runs():
            if not self.confirm('Save Failed', f'{self.storage_error}\n\nClose anyway?'):
                event.ignore()
                return
        if self.settings['remember']:
            self.settings['placement'] = bytes(self.saveGeometry().toBase64()).decode('ascii')
            self.save_settings()
        self.stop_monitor.set()
        self.hotkeys.clear()
        super().closeEvent(event)
