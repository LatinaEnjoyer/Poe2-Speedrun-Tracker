import pytest

from tracker.engine import Engine, NS, load_campaign, new_run
from tracker.log import Event


@pytest.fixture
def campaign():
    return load_campaign()


@pytest.fixture
def clock():
    class Clock:
        value = 0

        def __call__(self):
            return self.value

        def advance(self, seconds):
            self.value += int(seconds * NS)
    return Clock()


@pytest.fixture
def run(campaign, clock):
    return Engine(new_run(campaign, 'TestRunner', 'Warrior', 'Test League', 'HARDCORE'), clock)


@pytest.fixture
def zone():
    return lambda name, area=None: Event('zone', name, area, name)
