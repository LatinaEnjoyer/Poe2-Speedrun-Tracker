import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication

from tracker.engine import Engine, new_run
from tracker.log import Event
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
    assert not window.live.new.isEnabled()
    window.toggle()
    window.change(window.engine.event(Event('zone', 'Vastiri Outskirts', 'G2_1')))
    window.open_history(window.engine.run['id'])
    assert 'Simple' in window.history_page.runs.currentItem().text(0)
    assert window.history_page.detail.topLevelItem(0).childCount() == 0
    window.open_active()
    window.close()
    restored = Window(Repository(tmp_path))
    assert restored.stack.currentWidget() is restored.simple_live
    assert restored.engine.run['act'] == 2
    assert not restored.engine.running
    restored.close()
