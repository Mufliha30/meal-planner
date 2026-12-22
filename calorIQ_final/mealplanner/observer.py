"""Observer: publish current nutrient-limit events to dashboard listeners."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class LimitAlert:
    nutrient: str
    total: float
    limit: float


class AlertPublisher:
    """Subject keeps subscribers independent of meal and display logic."""

    def __init__(self):
        self._listeners = []

    def subscribe(self, listener):
        if listener not in self._listeners:
            self._listeners.append(listener)

    def unsubscribe(self, listener):
        self._listeners.remove(listener)

    def publish(self, user, day, alerts):
        for listener in self._listeners:
            listener.update(user, day, alerts)


class AlertListener:
    """Concrete observer stores the latest alerts for each account and date."""

    def __init__(self):
        self._alerts = {}

    def update(self, user, day, alerts):
        self._alerts[user, day] = tuple(alerts)

    def current(self, user, day):
        return [asdict(alert) for alert in self._alerts.get((user, day), ())]
