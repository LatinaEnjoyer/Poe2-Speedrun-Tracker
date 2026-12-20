import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication

from tracker.engine import Engine, new_run
from tracker.log import Event
from tracker.records import Records
from tracker.storage import Repository
from tracker.window import Window


def test_dashboard_compact_and_maximized(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = Window(Repository(tmp_path))
    window.engine = Engine(new_run(window.campaign, 'TestRunner', 'Warrior', 'League', 'HARDCORE'))
    window.engine.resume()
    window.change(window.engine.event(Event('zone', 'Vastiri Outskirts', 'G2_1')))
    window.resize(720, 550)
    window.show()
    app.processEvents()
    assert window.nav[0][1].text() == ''
    for width, height in ((720, 550), (1600, 900)):
        window.resize(width, height)
        app.processEvents()
        for index in range(window.stack.count()):
            window.page(index)
            app.processEvents()
            assert window.stack.currentWidget().isVisible()
        window.page(0)
        campaign, act = [pair[0] for pair in window.live.timer_labels]
        assert campaign.mapTo(window, campaign.rect().topLeft()).y() == act.mapTo(window, act.rect().topLeft()).y()
        assert all(widget.isVisible() for widget in window.live.acts)
        assert window.live.progress.columnCount() == 4
        right = window.live.progress.header().sectionViewportPosition(3) + window.live.progress.columnWidth(3)
        assert right <= window.live.progress.viewport().width()
    window.live.show_act(1)
    assert window.live.inspect == 1
    assert window.engine.run['act'] == 2
    window.live.reference.setCurrentIndex(1)
    assert window.settings['reference'] == 'Campaign-relative'
    window.live.return_to_act()
    assert window.live.inspect is None
    window.page(window.stack.indexOf(window.settings_page))
    assert 'Local Data' not in [w.text() for w in window.settings_page.findChildren(type(window.live.metadata))]
    window.engine.pause()
    window.close()
    restored = Window(Repository(tmp_path))
    assert restored.engine.run['act'] == 2
    assert not restored.engine.running
    restored.close()


def test_simple_tab_and_history_use_act_only_run(tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox, QDialogButtonBox, QLineEdit

    app = QApplication.instance() or QApplication([])
    window = Window(Repository(tmp_path))
    window.show()

    def create():
        dialog = app.activeModalWidget()
        dialog.findChild(QLineEdit).setText('SimpleRunner')
        dialog.findChildren(QComboBox)[0].setCurrentText('Warrior')
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()

    window.page(window.stack.indexOf(window.simple_live))
    QTimer.singleShot(0, create)
    window.simple_live.new.click()
    assert window.engine.run['simple']
    assert window.stack.currentWidget() is window.simple_live
    assert window.simple_live.progress.topLevelItemCount() == 6
    assert not window.live.toggle.isEnabled()
    assert window.live.new.isEnabled()
    window.toggle()
    window.change(window.engine.event(Event('zone', 'Vastiri Outskirts', 'G2_1')))
    window.open_history(window.engine.run['id'])
    assert 'Simple' in window.history_page.runs.currentItem().text(0)
    assert window.history_page.detail.topLevelItem(0).childCount() == 0
    window.open_active()
    window.engine.pause()
    window.close()
    restored = Window(Repository(tmp_path))
    assert restored.stack.currentWidget() is restored.simple_live
    assert restored.engine.run['act'] == 2
    assert not restored.engine.running
    restored.close()


def test_hardcore_death_banner_and_continuation_from_history(tmp_path):
    app = QApplication.instance() or QApplication([])
    repository = Repository(tmp_path)
    window = Window(repository)
    window.engine = Engine(new_run(window.campaign, 'TestRunner', 'Duelist', 'League', 'HARDCORE'))
    window.engine.resume()
    assert not window.engine.event(Event('zone', 'Clearfell Encampment', 'G1_town'))
    assert window.engine.event(Event('zone', 'Clearfell', 'G1_2'))
    assert not window.engine.event(Event('zone', 'Clearfell', 'G1_2'))
    window.handle_log(window.generation, [Event('death', 'TestRunner')], 'Client.txt connected')
    dead = window.engine.snapshot()
    assert window.live.death_title.text() == 'Run ended — character died'
    assert 'Clearfell' in window.live.death_detail.text()
    assert not window.live.continue_softcore.isHidden()
    window.close()

    restored = Window(repository)
    restored.open_history(dead['id'])
    restored.show()
    app.processEvents()
    assert restored.history_page.continue_softcore.isVisible()
    restored.history_page.continue_softcore.click()
    continued = restored.engine.snapshot()
    assert continued['id'] == dead['id']
    for key in ('elapsed', 'splits', 'segments', 'deaths'):
        assert continued[key] == dead[key]
    assert continued['mode'] == 'SOFTCORE'
    assert continued['started_in_hardcore']
    assert not restored.engine.running
    assert restored.live.toggle.text() == 'Resume'
    assert restored.live.death_title.text() == 'Death #1 in Clearfell'
    assert restored.live.continue_softcore.isHidden()
    assert repository.read('runs', {})['history'] == []
    restored.open_history(dead['id'])
    assert 'Started in Hardcore' in restored.history_page.summary.text()
    restored.live.toggle.click()
    restored.handle_log(restored.generation, [Event('death', 'TestRunner')] * 19, 'Client.txt connected')
    assert restored.engine.running
    assert restored.live.death_title.text() == 'Death #20 in Clearfell'
    restored.change(restored.engine.finish('COMPLETED'))
    assert Records(restored.history, 'SOFTCORE').campaign.run['id'] == dead['id']
    assert not Records(restored.history, 'HARDCORE').runs
    restored.close()


def test_zone_run_history_and_resume(tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox, QDialogButtonBox

    app = QApplication.instance() or QApplication([])
    repository = Repository(tmp_path)
    window = Window(repository)
    window.settings_page.milestone_type.setCurrentText('Zone based')
    window.settings_page.mode.setCurrentText('Softcore')
    window.settings_page.save()
    window.close()
    window = Window(repository)
    window.show()
    assert 'Zone Run' not in [text for text, _ in window.nav]

    def create():
        dialog = app.activeModalWidget()
        assert dialog.findChild(QComboBox, 'milestoneType').currentText() == 'Zone based'
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()

    QTimer.singleShot(0, create)
    window.live.new.click()
    count = len(window.campaign['zone_route']['1'])
    assert window.live.progress.topLevelItemCount() == count
    assert window.live.progress.topLevelItem(0).text(0) == 'Clearfell Encampment entered'
    assert window.live.progress.topLevelItem(0).text(1) == '—'
    window.live.toggle.click()
    window.handle_log(window.generation, [Event('zone', 'The Grim Tangle'), Event('zone', 'The Red Vale'),
                                         Event('zone', 'Unlisted Town'), Event('zone', 'The Grim Tangle')],
                      'Client.txt connected')
    assert window.live.progress.topLevelItemCount() == count + 1
    assert [window.live.progress.topLevelItem(i).text(0) for i in range(4)] == [
        'The Grim Tangle entered', 'The Red Vale entered', 'Unlisted Town entered', 'Clearfell Encampment entered',
    ]
    window.engine.pause()
    window.close()

    restored = Window(repository)
    restored.show()
    app.processEvents()
    assert restored.stack.currentWidget() is restored.live
    assert restored.live.toggle.text() == 'Resume'
    assert len(restored.live.timer_labels) == 2
    restored.live.toggle.click()
    for boundary in restored.campaign['boundaries'][1:-1]:
        restored.handle_log(restored.generation, [Event('zone', boundary['name'])], 'Client.txt connected')
    restored.handle_log(restored.generation, [
        Event('dialogue', 'The Hooded One: And so at last... it is done!', 'G6_6_2', 'Nexus of Nightmare')],
        'Client.txt connected')
    restored.open_history(restored.engine.run['id'])
    assert 'Zone based' in restored.history_page.summary.text()
    act = restored.history_page.detail.topLevelItem(0)
    assert act.child(0).text(0) == 'The Grim Tangle entered'
    assert act.child(1).text(0) == 'The Red Vale entered'
    assert act.child(2).text(0) == 'Unlisted Town entered'
    assert Records(restored.history, 'SOFTCORE').campaign.run['id'] == restored.engine.run['id']
    restored.close()


def test_switching_active_runs_preserves_all_run_types(tmp_path):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QComboBox, QDialogButtonBox, QLineEdit

    app = QApplication.instance() or QApplication([])
    repository = Repository(tmp_path)
    window = Window(repository)
    window.show()

    def create(page, name, character_class, zone_based=False):
        def accept():
            dialog = app.activeModalWidget()
            dialog.findChild(QLineEdit).setText(name)
            dialog.findChildren(QComboBox)[0].setCurrentText(character_class)
            if zone_based:
                dialog.findChild(QComboBox, 'milestoneType').setCurrentText('Zone based')
            dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()

        window.page(window.stack.indexOf(page))
        QTimer.singleShot(0, accept)
        page.new.click()
        return window.engine.run['id']

    objectives = create(window.live, 'ShadowRunner', 'Shadow')
    window.toggle()
    assert window.windowIcon().cacheKey() == window.running_icon.cacheKey()
    window.handle_log(window.generation, [Event('zone', 'Vastiri Outskirts')], 'Client.txt connected')
    old_generation = window.generation
    zone = create(window.live, 'WarriorRunner', 'Warrior', zone_based=True)
    saved_time = window.find_run(objectives)['elapsed']
    assert window.find_run(objectives)['act'] == 2
    assert not window.engine.running
    assert window.windowIcon().cacheKey() == window.idle_icon.cacheKey()
    window.handle_log(old_generation, [Event('zone', 'Paused Area')], 'Client.txt connected')
    window.toggle()
    window.handle_log(old_generation, [Event('zone', 'Stale Area')], 'Client.txt connected')
    window.handle_log(window.generation, [Event('zone', 'Warrior Area')], 'Client.txt connected')
    simple = create(window.simple_live, 'SimpleRunner', 'Duelist')
    assert window.active_picker.count() == 3
    assert window.find_run(objectives)['elapsed'] == saved_time
    assert [entry['name'] for entry in window.find_run(zone)['zone_entries']] == ['Warrior Area']

    window.active_picker.setCurrentIndex(window.active_picker.findData(objectives))
    assert window.engine.run['id'] == objectives
    assert not window.engine.running and window.engine.elapsed() == saved_time
    assert window.live.toggle.text() == 'Resume'
    window.close()

    restored = Window(repository)
    assert restored.engine.run['id'] == objectives
    assert {run['id'] for run in restored.active_runs()} == {objectives, zone, simple}
    restored.open_history(simple)
    restored.history_page.resume.click()
    assert restored.engine.run['id'] == simple
    assert restored.stack.currentWidget() is restored.simple_live
    assert not restored.engine.running
    restored.close()


def test_running_icon_has_top_right_status_dot(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = Window(Repository(tmp_path))
    idle = window.idle_icon.pixmap(32, 32).toImage()
    running = window.running_icon.pixmap(32, 32).toImage()
    assert idle.pixelColor(27, 4) != running.pixelColor(27, 4)
    assert running.pixelColor(27, 4).name() == '#4ade80'
    assert idle.pixelColor(16, 17) == running.pixelColor(16, 17)
    window.close()


def test_overlay_follows_game_focus_and_keeps_run_time(tmp_path, clock, monkeypatch):
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
    from PySide6.QtGui import QMouseEvent

    app = QApplication.instance() or QApplication([])
    repository = Repository(tmp_path)
    window = Window(repository)
    window.engine = Engine(new_run(window.campaign, 'Runner', 'Duelist', '', 'SOFTCORE'), clock)
    window.engine.resume()
    bounds = QRect(50, 60, 800, 600)
    foreground = bounds
    monkeypatch.setattr(window.game_focus, 'rect', lambda: foreground)
    window.settings_page.show_overlay.setChecked(True)
    window.settings_page.save()
    assert window.overlay.isVisible()
    assert window.overlay.pos() == bounds.topLeft() + QPoint(24, 24)
    assert window.overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
    clock.advance(5)
    foreground = None
    window.update_overlay()
    assert not window.overlay.isVisible()
    clock.advance(3)
    foreground = bounds
    window.update_overlay()
    assert window.overlay.display.text() == '00:00:08'

    window.settings_page.lock_overlay.setChecked(False)
    window.settings_page.save()
    assert not window.overlay.windowFlags() & Qt.WindowType.WindowTransparentForInput
    start = QPointF(window.overlay.pos() + QPoint(4, 4))
    end = start + QPointF(20, 50)
    button = Qt.MouseButton.LeftButton
    for event_type, position, changed, held in (
        (QEvent.Type.MouseButtonPress, start, button, button),
        (QEvent.Type.MouseMove, end, Qt.MouseButton.NoButton, button),
        (QEvent.Type.MouseButtonRelease, end, button, Qt.MouseButton.NoButton),
    ):
        event = QMouseEvent(event_type, QPointF(4, 4), position, changed, held, Qt.KeyboardModifier.NoModifier)
        app.sendEvent(window.overlay, event)
    assert window.overlay.pos() == bounds.topLeft() + QPoint(44, 74)
    assert repository.read('settings', {})['overlay_offset'] == [44, 74]
    for boundary in window.campaign['boundaries'][1:-1]:
        window.handle_log(window.generation, [Event('zone', boundary['name'])], 'Client.txt connected')
    assert window.overlay.isVisible()
    window.handle_log(window.generation, [
        Event('dialogue', 'The Hooded One: And so at last... it is done!', 'G6_6_2', 'Nexus of Nightmare')],
        'Client.txt connected')
    assert window.engine.run['status'] == 'COMPLETED'
    assert not window.overlay.isVisible()
    window.close()


def test_stopped_timer_warning_does_not_change_run(tmp_path, clock, monkeypatch):
    from PySide6.QtCore import QRect

    app = QApplication.instance() or QApplication([])
    window = Window(Repository(tmp_path))
    window.engine = Engine(new_run(window.campaign, 'Runner', 'Duelist', '', 'SOFTCORE'), clock)
    window.settings_page.show_overlay.setChecked(True)
    monkeypatch.setattr(window.game_focus, 'rect', lambda: QRect(0, 0, 800, 600))
    window.settings_page.save()
    initial = window.engine.snapshot()
    window.handle_log(window.generation, [Event('combat', 'AggroGeneric')], 'Client.txt connected')
    assert 'Timer not started' in window.live.timer_warning.text()
    assert 'Combat activity' in window.live.timer_warning.text()
    assert 'Timer not started' in window.overlay.warning.text()
    miller = Event('dialogue', 'Mortimer: Well done! Please come inside.', 'G1_1', 'The Riverbank')
    window.handle_log(window.generation, [miller], 'Client.txt connected')
    assert 'Bloated Miller killed' in window.live.timer_warning.text()
    assert window.engine.snapshot() == initial
    window.toggle()
    assert window.live.timer_warning.isHidden()
    clock.advance(10)
    window.toggle()
    window.handle_log(window.generation, [miller], 'Client.txt connected')
    assert 'Timer paused' in window.live.timer_warning.text()
    assert window.engine.elapsed() == 10_000_000_000
    assert not window.engine.run['splits']
    window.close()


def test_close_confirmation_only_for_running_timer(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    repository = Repository(tmp_path)
    window = Window(repository)
    window.engine = Engine(new_run(window.campaign, 'Runner', 'Duelist', '', 'SOFTCORE'))
    calls = []

    def decline(title, description):
        calls.append(title)
        return False

    monkeypatch.setattr(window, 'confirm', decline)
    window.engine.resume()
    assert not window.close()
    assert window.engine.running
    assert calls == ['Timer is running']
    window.engine.pause()
    assert window.close()
    assert calls == ['Timer is running']
    assert repository.read('runs', {})['active']['id'] == window.engine.run['id']
