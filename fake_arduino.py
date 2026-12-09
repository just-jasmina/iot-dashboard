"""Publish fake Arduino sensor data to a local MQTT broker (for testing at home)."""
import json
import math
import random
import sys
import time

import paho.mqtt.client as mqtt

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = 1883

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect(HOST, PORT, 60)
client.loop_start()
print(f"Publishing fake sensor data to {HOST}:{PORT} (Ctrl+C to stop)")

step = 0
try:
    while True:
        messages = {
            "arduino/thermo": {
                "temperature": round(24 + 2 * math.sin(step / 10), 1),
                "humidity": round(40 + random.uniform(-2, 2), 1),
            },
            "arduino/distance": {"distance_mm": round(random.uniform(80, 400), 1)},
            "arduino/knob": {"value": step % 25, "pressed": step % 7 == 0},
            "arduino/movement": {
                "roll": round(random.uniform(-5, 5), 1),
                "pitch": round(random.uniform(-5, 5), 1),
                "yaw": round(random.uniform(-5, 5), 1),
            },
            "arduino/buttons": {"A": step % 2 == 0, "B": step % 3 == 0, "C": False},
        }
        for topic, payload in messages.items():
            client.publish(topic, json.dumps(payload))
        if step % 10 == 5:
            client.publish("arduino/thermo", "not json")
        step += 1
        time.sleep(1)
except KeyboardInterrupt:
    pass
finally:
    client.loop_stop()
    client.disconnect()
