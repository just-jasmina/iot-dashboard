import threading

import pytest

from sensors import TOPICS, SensorStore

THERMO = b'{"temperature": 24.5, "humidity": 41.0}'
EMPTY_SNAPSHOT = {"connected": False, "errors": 0, "sensors": {}}


def test_topics_contain_five_arduino_topics():
    assert sorted(TOPICS) == [
        "arduino/buttons",
        "arduino/distance",
        "arduino/knob",
        "arduino/movement",
        "arduino/thermo",
    ]


def test_valid_payload_is_stored():
    store = SensorStore()

    assert store.process_message("arduino/thermo", THERMO) is True

    record = store.get_sensor("thermo")
    assert record["values"] == {"temperature": 24.5, "humidity": 41.0}
    assert isinstance(record["updated"], float)


def test_every_topic_is_accepted():
    store = SensorStore()

    for topic in TOPICS:
        assert store.process_message(topic, b'{"value": 1}') is True

    names = sorted(store.snapshot()["sensors"])
    assert names == ["buttons", "distance", "knob", "movement", "thermo"]


def test_new_message_replaces_old_value():
    store = SensorStore()
    store.process_message("arduino/distance", b'{"distance_mm": 100}')
    store.process_message("arduino/distance", b'{"distance_mm": 250}')

    assert store.get_sensor("distance")["values"] == {"distance_mm": 250}


def test_empty_store():
    store = SensorStore()

    assert store.snapshot() == EMPTY_SNAPSHOT
    assert store.get_sensor("thermo") is None


@pytest.mark.parametrize(
    "payload",
    [b"not json", b"{broken", b"", b"\xff\xfe", b"[1, 2]", b"42", b'"text"'],
)
def test_invalid_payload_is_rejected(payload):
    store = SensorStore()

    assert store.process_message("arduino/thermo", payload) is False
    assert store.get_sensor("thermo") is None
    assert store.snapshot()["errors"] == 1


def test_invalid_payload_keeps_previous_value():
    store = SensorStore()
    store.process_message("arduino/thermo", THERMO)
    store.process_message("arduino/thermo", b"broken")

    assert store.get_sensor("thermo")["values"]["temperature"] == 24.5


@pytest.mark.parametrize(
    "topic",
    ["arduino/unknown", "home/thermo", "arduino", "arduino/thermo/extra"],
)
def test_unsupported_topic_is_ignored(topic):
    store = SensorStore()

    assert store.process_message(topic, THERMO) is False
    assert store.snapshot() == EMPTY_SNAPSHOT


def test_connection_status():
    store = SensorStore()

    store.set_connected(True)
    assert store.snapshot()["connected"] is True

    store.set_connected(False)
    assert store.snapshot()["connected"] is False


def test_snapshot_returns_a_copy():
    store = SensorStore()
    store.process_message("arduino/thermo", THERMO)

    snapshot = store.snapshot()
    snapshot["sensors"]["thermo"]["values"]["temperature"] = 99

    assert store.get_sensor("thermo")["values"]["temperature"] == 24.5


def test_get_sensor_returns_a_copy():
    store = SensorStore()
    store.process_message("arduino/thermo", THERMO)

    record = store.get_sensor("thermo")
    record["values"]["temperature"] = 99

    assert store.get_sensor("thermo")["values"]["temperature"] == 24.5


def test_concurrent_messages_are_counted_correctly():
    store = SensorStore()

    def publish_many():
        for i in range(200):
            store.process_message("arduino/distance", b'{"distance_mm": %d}' % i)
            store.process_message("arduino/thermo", b"broken")

    threads = [threading.Thread(target=publish_many) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert store.snapshot()["errors"] == 8 * 200
    assert store.get_sensor("distance")["values"]["distance_mm"] in range(200)
