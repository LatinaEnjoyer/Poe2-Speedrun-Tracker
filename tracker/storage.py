"""Versioned, atomic local storage for settings and run snapshots."""
import json
import os
from pathlib import Path
import tempfile


class StorageError(Exception):
    pass


class Repository:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.blocked = set()

    def read(self, name, default):
        path = self.directory / f'{name}.json'
        try:
            with path.open(encoding='utf-8') as stream:
                data = json.load(stream)
            if data['version'] != 1 or not isinstance(data['data'], type(default)):
                raise ValueError('unsupported file format')
            return data['data']
        except FileNotFoundError:
            return default
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.blocked.add(name)
            raise StorageError(f'Could not read {path.name}. The original file is preserved.') from error

    def write(self, name, data):
        if name in self.blocked:
            raise StorageError(f'{name}.json is unavailable for writing. Repair or move it and restart.')
        temporary = None
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory,
                                             suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                json.dump({'version': 1, 'data': data}, stream, ensure_ascii=False)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(self.directory / f'{name}.json')
        except OSError as error:
            raise StorageError(f'Could not save {name}.json: {error.strerror or error}') from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
