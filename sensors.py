import json
import threading
import time
import copy

TOPICS = [
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons",
]

class SensorStore:
    def __init__(self):
        self._lock = threading.Lock()
        self._sensors = {}
        self._connected = False
        self._errors = 0

    def process_message(self, topic, payload):
        with self._lock:
            if topic not in TOPICS:
                return False

            try:
                data = json.loads(payload.decode("utf-8"))
            except ValueError:
                self._errors += 1
                return False

            if not isinstance(data, dict):
                self._errors += 1
                return False

            name = topic.split("/")[1]
            self._sensors[name] = {"values": data, "updated": time.time()}
            return True

    def get_sensor(self, name):
        with self._lock:
            return copy.deepcopy(self._sensors.get(name, None))

    def set_connected(self, value):
        with self._lock:
            self._connected = bool(value)

    def snapshot(self):
        with self._lock:
            return {
                "connected": self._connected,
                "errors": self._errors,
                "sensors": copy.deepcopy(self._sensors),
            }
