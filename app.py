import os
import paho.mqtt.client as mqtt
from flask import Flask, jsonify
from sensors import SensorStore, TOPICS

MQTT_HOST = os.getenv("MQTT_HOST", "192.168.232.253")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))

app = Flask(__name__)
store = SensorStore()

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        store.set_connected(True)
        for topic in TOPICS:
            client.subscribe(topic)
    else:
        store.set_connected(False)

def on_disconnect(client, userdata, flags, reason_code, properties):
    store.set_connected(False)

def on_message(client, userdata, message):
    store.process_message(message.topic, message.payload)

def start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(MQTT_HOST, MQTT_PORT, 60)
    client.loop_start()
    return client

PAGE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Arduino IoT Dashboard</title>
    <style>
        .card {
            border: 1px solid #ccc;
            padding: 10px;
            margin: 10px;
        }
    </style>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
</head>
<body>
    <h1>Arduino IoT Dashboard</h1>
    <span id="status"></span>
    <canvas id="chart" height="100"></canvas>
    <div id="sensors"></div>
    <script>
        const NAMES = ["thermo", "distance", "knob", "movement", "buttons"];

        function addLine(parent, text) {
            const div = document.createElement("div");
            div.textContent = text;
            parent.appendChild(div);
        }

        function refresh() {
            fetch("/api/sensors")
                .then(response => response.json())
                .then(data => {
                    document.getElementById("status").textContent =
                        data.connected ? "MQTT connected" : "MQTT disconnected";
                    const box = document.getElementById("sensors");
                    box.innerHTML = "";
                    for (const name of NAMES) {
                        const card = document.createElement("div");
                        card.className = "card";
                        addLine(card, name);
                        const record = data.sensors[name];
                        if (record) {
                            for (const [key, value] of Object.entries(record.values)) {
                                addLine(card, key + ": " + value);
                            }
                        } else {
                            addLine(card, "No data yet");
                        }
                        box.appendChild(card);
                    }
                    addPoint(data.sensors.thermo);
                })
                .catch(() => {
                    document.getElementById("status").textContent =
                        "Dashboard server unavailable";
                });
        }

        const chart = window.Chart ? new Chart(document.getElementById("chart"), {
          type: "line",
          data: {labels: [], datasets: [{label: "Temperature (C)", data: []}]}
        }) : null;
        let lastUpdated = null;

        function addPoint(thermo) {
          if (!chart || !thermo || thermo.updated === lastUpdated) return;
          lastUpdated = thermo.updated;
          chart.data.labels.push(new Date().toLocaleTimeString());
          chart.data.datasets[0].data.push(thermo.values.temperature);
          if (chart.data.labels.length > 60) {
            chart.data.labels.shift();
            chart.data.datasets[0].data.shift();
          }
          chart.update();
        }

        refresh();
        setInterval(refresh, 1000);
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return PAGE

@app.route("/api/sensors")
def sensors():
    return jsonify(store.snapshot())

if __name__ == "__main__":
    client = start_mqtt()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
