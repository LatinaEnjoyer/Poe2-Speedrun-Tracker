"""Launch the desktop tracker."""
import os
from pathlib import Path
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from tracker.storage import Repository
from tracker.theme import STYLE, font
from tracker.window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('PoE2 Campaign Tracker')
    app.setFont(font('Inter', 'Segoe UI', 'Arial'))
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    directory = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'PoE2CampaignTracker'
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        QMessageBox.critical(None, 'Campaign Tracker', f'Could not open application storage.\n{error}')
        return 1
    lock = QLockFile(str(directory / 'tracker.lock'))
    if not lock.tryLock(0):
        QMessageBox.warning(None, 'Campaign Tracker', 'Another tracker instance is using this data.')
        return 1
    window = Window(Repository(directory))
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
