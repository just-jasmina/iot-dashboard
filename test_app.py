import pytest

import app as dashboard
from sensors import TOPICS, SensorStore

KNOB = b'{"value": 7, "pressed": false}'


class FakeMessage:
    def __init__(self, topic, payload):
        self.topic = topic
        self.payload = payload


class FakeClient:
    def __init__(self):
        self.subscribed = []

    def subscribe(self, topic, qos=0):
        self.subscribed.append(topic)


@pytest.fixture
def store(monkeypatch):
    fresh = SensorStore()
    monkeypatch.setattr(dashboard, "store", fresh)
    return fresh


@pytest.fixture
def client(store):
    dashboard.app.config["TESTING"] = True
    return dashboard.app.test_client()


def test_dashboard_page_is_available(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"/api/sensors" in response.data


def test_api_works_without_sensor_data(client):
    response = client.get("/api/sensors")

    assert response.status_code == 200
    assert response.is_json
    assert response.get_json() == {"connected": False, "errors": 0, "sensors": {}}


def test_api_returns_stored_sensor_data(client, store):
    store.process_message("arduino/knob", KNOB)

    data = client.get("/api/sensors").get_json()

    assert data["sensors"]["knob"]["values"] == {"value": 7, "pressed": False}


def test_api_reports_connection_status(client, store):
    store.set_connected(True)

    assert client.get("/api/sensors").get_json()["connected"] is True


def test_on_connect_subscribes_to_all_topics(store):
    fake = FakeClient()

    dashboard.on_connect(fake, None, None, 0, None)

    assert sorted(fake.subscribed) == sorted(TOPICS)
    assert store.snapshot()["connected"] is True


def test_failed_connection_is_reported(store):
    dashboard.on_connect(FakeClient(), None, None, 5, None)

    assert store.snapshot()["connected"] is False


def test_on_disconnect_reports_disconnected(store):
    store.set_connected(True)

    dashboard.on_disconnect(None, None, None, 0, None)

    assert store.snapshot()["connected"] is False


def test_on_message_stores_valid_payload(store):
    message = FakeMessage("arduino/thermo", b'{"temperature": 22.0, "humidity": 40.0}')

    dashboard.on_message(None, None, message)

    assert store.get_sensor("thermo")["values"]["temperature"] == 22.0


def test_on_message_handles_malformed_payload(client, store):
    dashboard.on_message(None, None, FakeMessage("arduino/thermo", b"oops"))

    data = client.get("/api/sensors").get_json()
    assert data["sensors"] == {}
    assert data["errors"] == 1


def test_on_message_ignores_unsupported_topic(store):
    dashboard.on_message(None, None, FakeMessage("arduino/unknown", KNOB))

    assert store.snapshot()["sensors"] == {}


def test_dashboard_has_live_temperature_chart(client):
    page = client.get("/").get_data(as_text=True)

    assert '<canvas id="chart"' in page
    assert "window.Chart ? new Chart(" in page
    assert "function addPoint(thermo)" in page
    assert "addPoint(data.sensors.thermo)" in page
