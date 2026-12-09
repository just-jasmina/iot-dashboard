import json
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import numpy as np
import requests
from bs4 import BeautifulSoup


# Ollama models

OLLAMA_URL = "http://127.0.0.1:11434"
EMBED_MODEL = "nomic-embed-text"
CODING_MODEL = "ollama_chat/qwen2.5-coder:3b"


# Application source files (the agent may edit only these)

SOURCE_FILES = ["sensors.py", "app.py"]
TEST_FILES = ["test_sensors.py", "test_app.py"]


# Application dependencies: pip package -> Python module

DEPENDENCIES = {
    "flask": "flask",
    "paho-mqtt": "paho.mqtt",
    "pytest": "pytest",
}


# MQTT broker connection parameters

MQTT_HOST = "192.168.232.253"
MQTT_PORT = 1883
MQTT_TOPICS = [
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons",
]


# Git publication

GIT_REMOTE = "origin"
GIT_BRANCH = "main"


# RAG settings

DATABASE = Path("knowledge.json")
CONTEXT = Path("rag_context.md")

CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200
TOP_K = 3
MAX_ATTEMPTS = 3
AIDER_TIMEOUT = 600

DOCUMENTATION = {
    "MQTT communication using Python": [
        "https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html",
        "https://eclipse.dev/paho/files/paho.mqtt.python/html/migrations.html",
    ],
    "Flask web application development": [
        "https://flask.palletsprojects.com/en/stable/quickstart/",
        "https://flask.palletsprojects.com/en/stable/patterns/javascript/",
    ],
    "JSON data processing": [
        "https://docs.python.org/3.12/library/json.html",
    ],
    "Concurrent execution and thread safety": [
        "https://docs.python.org/3.12/library/threading.html",
    ],
    "Real-time web-based data visualization": [
        "https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch",
        "https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval",
        "https://www.chartjs.org/docs/latest/getting-started/",
    ],
    "Automated software testing": [
        "https://flask.palletsprojects.com/en/stable/testing/",
        "https://docs.pytest.org/en/stable/how-to/assert.html",
        "https://docs.pytest.org/en/stable/how-to/monkeypatch.html",
    ],
}


# Development prompts

TOPIC_LIST = ", ".join(MQTT_TOPICS)

PROJECT_RULES = f"""
Project: real-time web dashboard for an Arduino UNO R4 WiFi.
MQTT broker: {MQTT_HOST}, TCP port {MQTT_PORT}.
MQTT topics: {TOPIC_LIST}.
Every payload is a JSON object, for example:
  arduino/thermo   {{"temperature": 24.5, "humidity": 41.0}}
  arduino/distance {{"distance_mm": 312.0}}
  arduino/knob     {{"value": 7, "pressed": false}}
  arduino/movement {{"x": 0.006, "y": 0.005, "z": 1.007, "roll": 0.43, "pitch": 0.43, "yaw": 0.0}}
  arduino/buttons  {{"A": false, "B": true, "C": false}}
Use Python 3.12, Flask and paho-mqtt 2.x.
Write the complete file. Do not create any other files.
Do not modify the test files.
"""

SENSORS_PROMPT = f"""
Create sensors.py: thread-safe storage for Arduino sensor data.
Import only json, threading, time and copy.

1. TOPICS = a list with these five strings: {TOPIC_LIST}.

2. class SensorStore with:
   __init__(self): self._lock = threading.Lock(), self._sensors = {{}},
   self._connected = False, self._errors = 0.

   process_message(self, topic, payload):
     payload is bytes.
     If topic is not in TOPICS, return False and change nothing.
     Parse with json.loads(payload.decode("utf-8")).
     If that raises ValueError, add 1 to self._errors and return False.
     If the result is not a dict, add 1 to self._errors and return False.
     Otherwise name = topic.split("/")[1] and store
     self._sensors[name] = {{"values": data, "updated": time.time()}}
     and return True.

   get_sensor(self, name): return copy.deepcopy of the stored record,
     or None if there is no record.

   set_connected(self, value): self._connected = bool(value).

   snapshot(self): return {{"connected": self._connected,
     "errors": self._errors, "sensors": copy.deepcopy(self._sensors)}}.

   Every method that reads or changes data must use: with self._lock:
"""

APP_PROMPT = f"""
Create app.py: Flask dashboard that receives sensor data over MQTT.

1. Imports: os, paho.mqtt.client as mqtt, from flask import Flask, jsonify,
   from sensors import SensorStore, TOPICS.
2. MQTT_HOST = os.getenv("MQTT_HOST", "{MQTT_HOST}")
   MQTT_PORT = int(os.getenv("MQTT_PORT", "{MQTT_PORT}"))
3. app = Flask(__name__) and store = SensorStore() at module level.
4. def on_connect(client, userdata, flags, reason_code, properties):
     if reason_code == 0: store.set_connected(True) and
     call client.subscribe(topic) for every topic in TOPICS.
     else: store.set_connected(False).
5. def on_disconnect(client, userdata, flags, reason_code, properties):
     store.set_connected(False).
6. def on_message(client, userdata, message):
     store.process_message(message.topic, message.payload).
7. def start_mqtt():
     client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
     set client.on_connect, client.on_disconnect, client.on_message,
     client.reconnect_delay_set(min_delay=1, max_delay=30),
     client.connect_async(MQTT_HOST, MQTT_PORT, 60), client.loop_start(),
     return client.
8. PAGE = an HTML string with title "Arduino IoT Dashboard", simple CSS
   for .card, <span id="status"></span>, <div id="sensors"></div>
   and exactly this JavaScript inside <script>:

   const NAMES = ["thermo", "distance", "knob", "movement", "buttons"];

   function addLine(parent, text) {{
     const div = document.createElement("div");
     div.textContent = text;
     parent.appendChild(div);
   }}

   function refresh() {{
     fetch("/api/sensors")
       .then(response => response.json())
       .then(data => {{
         document.getElementById("status").textContent =
           data.connected ? "MQTT connected" : "MQTT disconnected";
         const box = document.getElementById("sensors");
         box.innerHTML = "";
         for (const name of NAMES) {{
           const card = document.createElement("div");
           card.className = "card";
           addLine(card, name);
           const record = data.sensors[name];
           if (record) {{
             for (const [key, value] of Object.entries(record.values)) {{
               addLine(card, key + ": " + value);
             }}
           }} else {{
             addLine(card, "No data yet");
           }}
           box.appendChild(card);
         }}
       }})
       .catch(() => {{
         document.getElementById("status").textContent =
           "Dashboard server unavailable";
       }});
   }}

   refresh();
   setInterval(refresh, 1000);

9. @app.route("/") returns PAGE.
   @app.route("/api/sensors") returns jsonify(store.snapshot()).
10. if __name__ == "__main__": start_mqtt() and
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000"))).
    Do not connect to MQTT anywhere else.
"""

CHART_PROMPT = """
Change only the PAGE HTML in app.py: add a live temperature chart.
Keep all Python code and all existing JavaScript working.
1. In <head> add
   <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
2. Add <canvas id="chart" height="100"></canvas> before #sensors.
3. At the start of the main <script>, before refresh(), add exactly:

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

4. In refresh(), after the for loop that builds the cards, call
   addPoint(data.sensors.thermo);
"""

TASKS = [
    {
        "title": "Create thread-safe sensor storage",
        "files": ["sensors.py"],
        "read": ["test_sensors.py"],
        "tests": ["test_sensors.py"],
        "prompt": SENSORS_PROMPT,
    },
    {
        "title": "Create Flask dashboard with MQTT client",
        "files": ["app.py"],
        "read": ["sensors.py", "test_app.py"],
        "tests": TEST_FILES,
        "prompt": APP_PROMPT,
    },
    {
        "title": "Add live temperature chart",
        "files": ["app.py"],
        "read": ["test_app.py"],
        "tests": TEST_FILES,
        "prompt": CHART_PROMPT,
    },
]

os.chdir(Path(__file__).resolve().parent)
os.environ["OLLAMA_API_BASE"] = OLLAMA_URL


# Generate embeddings using Ollama

def embed(texts):
    response = requests.post(
        OLLAMA_URL + "/api/embed",
        json={
            "model": EMBED_MODEL,
            "input": texts
        },
        timeout=300
    )

    response.raise_for_status()

    return response.json()["embeddings"]


# Download and index documentation

def build_knowledge():

    records = []

    for topic, urls in DOCUMENTATION.items():

        for url in urls:

            print("Downloading:", url)

            response = requests.get(url, timeout=60)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, "html.parser")

            for tag in soup.select(
                "script, style, nav, header, footer, aside"
            ):
                tag.decompose()

            main = soup.find("main") or soup.body
            text = main.get_text(" ", strip=True)

            chunks = [
                text[i:i + CHUNK_SIZE]
                for i in range(0, len(text), CHUNK_SIZE - CHUNK_OVERLAP)
            ]

            for start in range(0, len(chunks), 16):

                batch = chunks[start:start + 16]

                vectors = embed([
                    "search_document: " + chunk
                    for chunk in batch
                ])

                for chunk, vector in zip(batch, vectors):

                    records.append({
                        "topic": topic,
                        "source": url,
                        "text": chunk,
                        "embedding": vector
                    })

            print("  chunks:", len(chunks))

    DATABASE.write_text(
        json.dumps(records),
        encoding="utf-8"
    )

    print("Indexed chunks:", len(records))


# Retrieve relevant documentation

def retrieve(task):

    records = json.loads(
        DATABASE.read_text(encoding="utf-8")
    )

    query = np.array(
        embed(["search_query: " + task])[0]
    )

    vectors = np.array([
        record["embedding"]
        for record in records
    ])

    scores = (vectors @ query) / (
        np.linalg.norm(vectors, axis=1)
        * np.linalg.norm(query)
        + 1e-12
    )

    indexes = np.argsort(scores)[-TOP_K:][::-1]

    sections = [
        "# Retrieved Technical Documentation"
    ]

    for index in indexes:

        record = records[index]

        print(f"Retrieved ({scores[index]:.3f}):", record["source"])

        sections.append(
            "Source: " + record["source"]
            + "\n\n" + record["text"]
        )

    CONTEXT.write_text(
        "\n\n---\n\n".join(sections),
        encoding="utf-8"
    )


# Execute a shell command

def run(command):

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace"
    )

    output = result.stdout + result.stderr

    print(output)

    return result.returncode, output


# Check application dependencies

def check_dependencies():

    missing = []

    for package, module in DEPENDENCIES.items():

        try:
            found = find_spec(module) is not None
        except ModuleNotFoundError:
            found = False

        if not found:
            missing.append(package)

    if missing:

        print("Missing packages:", ", ".join(missing))
        print("Install them with:")
        print(" ", sys.executable, "-m pip install", " ".join(missing))

    return not missing


# Validate generated code

def test_project(test_files):

    python_files = [
        name
        for name in SOURCE_FILES + test_files
        if Path(name).exists()
    ]

    code, output = run([
        sys.executable,
        "-m",
        "py_compile",
        *python_files
    ])

    if code != 0:
        return code, output

    code, output = run([
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        *test_files
    ])

    if code != 0 or not Path("app.py").exists():
        return code, output

    return run([
        sys.executable,
        "-c",
        "from app import app; "
        "client = app.test_client(); "
        "assert client.get('/').status_code == 200; "
        "assert client.get('/api/sensors').is_json"
    ])


# Undo edits outside the allowed source files

def revert_unexpected_changes(allowed):

    code, status = run([
        "git", "status", "--porcelain", "--untracked-files=all"
    ])

    for line in status.splitlines():

        path = line[3:].strip('"')

        if not path or path in allowed:
            continue

        print("Reverting unexpected change:", path)

        if line.startswith("??") or line[0] == "A":
            run(["git", "rm", "-q", "--cached", "--force", "--", path])
            Path(path).unlink(missing_ok=True)
        else:
            run(["git", "checkout", "HEAD", "--", path])


# Invoke Aider

def generate_code(prompt, files, read):

    command = [
        "aider",
        "--model", CODING_MODEL,
        "--edit-format", "whole",
        "--map-tokens", "0",
        "--no-analytics",
        "--no-auto-commits",
        "--no-dirty-commits",
        "--no-detect-urls",
        "--no-check-update",
        "--yes-always",
        "--read", str(CONTEXT),
    ]

    for name in read:
        command += ["--read", name]

    command += ["--message", prompt, *files]

    try:
        code = subprocess.run(command, timeout=AIDER_TIMEOUT).returncode
    except subprocess.TimeoutExpired:
        print(f"Aider did not finish in {AIDER_TIMEOUT} seconds.")
        code = 1

    revert_unexpected_changes(files)

    return code


# Choose a predefined task or describe a new one

def choose_task():

    print("\nDevelopment tasks:")

    for number, task in enumerate(TASKS, start=1):
        print(f"  {number}. {task['title']} ({', '.join(task['files'])})")

    answer = input(
        "\nEnter a task number or describe a new task: "
    ).strip()

    if answer.isdigit() and 1 <= int(answer) <= len(TASKS):
        return TASKS[int(answer) - 1]

    if not answer:
        return None

    return {
        "title": answer,
        "files": SOURCE_FILES,
        "read": TEST_FILES,
        "tests": TEST_FILES,
        "prompt": answer,
    }


# Commit and push after human approval

def publish(title):

    run(["git", "diff", "--stat"])

    answer = input(
        "\nCommit and push changes to GitHub? (y/n): "
    )

    if answer.lower() != "y":

        print("Changes remain local.")
        return

    files = [name for name in SOURCE_FILES if Path(name).exists()]

    commands = [
        ["git", "add", *files],
        ["git", "commit", "-m", "RAG agent: " + title],
        ["git", "push", GIT_REMOTE, GIT_BRANCH]
    ]

    for command in commands:

        code, output = run(command)

        if code != 0:

            print("Git operation failed.")
            return

    print("Code pushed successfully.")
    print("Jenkins will detect the repository update.")


# Main agent workflow

def main():

    if "--index" in sys.argv:

        build_knowledge()
        return

    if "--search" in sys.argv:

        position = sys.argv.index("--search")
        query = " ".join(sys.argv[position + 1:])

        if not DATABASE.exists():
            build_knowledge()

        retrieve(query)
        print(CONTEXT.read_text(encoding="utf-8"))
        return

    if not check_dependencies():
        return

    code, status = run([
        "git", "status", "--porcelain"
    ])

    if code != 0 or status.strip():

        print("Start with a clean Git working tree.")
        return

    if not DATABASE.exists():

        build_knowledge()

    print("\nChecking existing project...")

    code, output = test_project(TEST_FILES)

    if code != 0:

        print("Some checks fail now. The agent will try to fix them.")

    task = choose_task()

    if task is None:
        return

    print("\nRetrieving documentation...")

    retrieve(task["title"] + "\n" + task["prompt"])

    base_prompt = (
        PROJECT_RULES
        + "\nTask:\n" + task["prompt"]
        + "\nUse the retrieved documentation as reference."
        + "\nPreserve existing functionality."
    )

    prompt = base_prompt

    for attempt in range(1, MAX_ATTEMPTS + 1):

        print(f"\nAttempt {attempt}/{MAX_ATTEMPTS}")

        code = generate_code(prompt, task["files"], task["read"])

        if code != 0:

            print("Aider execution failed.")
            return

        code, output = test_project(task["tests"])

        if code == 0:

            print("\nAll automated checks passed.")
            break

        prompt = (
            base_prompt
            + "\nThe previous version failed these checks."
            + " Correct the errors:\n"
            + output[-3000:]
        )

    else:

        print("Maximum correction attempts reached.")
        print("Changes were not pushed to GitHub.")
        return

    code, changes = run([
        "git", "status", "--porcelain"
    ])

    if code != 0 or not changes.strip():

        print("No changes to publish.")
        return

    publish(task["title"])


if __name__ == "__main__":

    main()
