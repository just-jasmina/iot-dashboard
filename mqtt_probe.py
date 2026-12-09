"""Task 1: print every message from the Arduino topics with its field types."""
import json
import sys
import time

import paho.mqtt.client as mqtt

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.232.253"
PORT = 1883
SECONDS = 30
TOPICS = [
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons",
]


def on_connect(client, userdata, flags, reason_code, properties):
    print("Connected:", reason_code)
    for topic in TOPICS:
        client.subscribe(topic)


def on_message(client, userdata, message):
    text = message.payload.decode("utf-8", errors="replace")
    try:
        data = json.loads(text)
    except ValueError:
        print(f"{message.topic:18} NOT JSON: {text!r}")
        return
    if isinstance(data, dict):
        fields = ", ".join(f"{k}={v!r} ({type(v).__name__})" for k, v in data.items())
    else:
        fields = f"{data!r} ({type(data).__name__})"
    print(f"{message.topic:18} {fields}")


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
try:
    client.connect(HOST, PORT, 60)
except OSError as error:
    print(f"Cannot reach MQTT broker {HOST}:{PORT}: {error}")
    print("Connect to the INHA network, or test at home with a local broker:")
    print("  python mqtt_probe.py 127.0.0.1")
    sys.exit(1)
client.loop_start()
try:
    time.sleep(SECONDS)
except KeyboardInterrupt:
    pass
client.loop_stop()
client.disconnect()
