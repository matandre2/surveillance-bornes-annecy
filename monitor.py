import csv, io, json, os, sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen

URL = "https://transport.data.gouv.fr/resources/84098/download"
IDS = ["FREVCE9990711", "FREVCE9990712", "FREVCE9990731", "FREVCE9990732"]
STATE_PATH = "state.json"
OUT_PATH = "docs/status.json"

def now():
    return datetime.now(timezone.utc)

def iso(dt):
    return dt.isoformat(timespec="seconds").replace("+00:00", "Z")

req = Request(URL, headers={"User-Agent": "borne-annecy-monitor/1.0"})
with urlopen(req, timeout=45) as response:
    raw = response.read().decode("utf-8-sig")

reader = csv.DictReader(io.StringIO(raw))
rows = {}
for row in reader:
    pid = (row.get("id_pdc_itinerance") or "").strip()
    if pid in IDS:
        rows[pid] = row

missing = [pid for pid in IDS if pid not in rows]
if missing:
    raise RuntimeError("Identifiants absents du flux dynamique : " + ", ".join(missing))

try:
    with open(STATE_PATH, encoding="utf-8") as f:
        previous = json.load(f)
except (FileNotFoundError, json.JSONDecodeError):
    previous = {}

current_time = now()
new_state = previous.copy()
items = []
notifications = []

labels = {
    "FREVCE9990711": "Prise Type 2 – 1",
    "FREVCE9990712": "Prise Type 2 – 2",
    "FREVCE9990731": "Prise Type 2 – 3",
    "FREVCE9990732": "Prise Type 2 – 4",
}

for pid in IDS:
    row = rows[pid]
    occupancy = (row.get("occupation_pdc") or "inconnu").strip().lower()
    operating = (row.get("etat_pdc") or "inconnu").strip().lower()
    timestamp = (row.get("horodatage") or "").strip()
    old = previous.get(pid, {})
    since = old.get("occupied_since")
    old_occupancy = old.get("occupation_pdc")

    if occupancy == "occupe":
        if old_occupancy != "occupe" or not since:
            since = iso(current_time)
    else:
        since = None

    if old_occupancy == "occupe" and occupancy == "libre":
        notifications.append(f"{labels[pid]} est maintenant LIBRE.")

    new_state[pid] = {
        "occupation_pdc": occupancy,
        "etat_pdc": operating,
        "occupied_since": since,
        "last_source_timestamp": timestamp,
    }

    items.append({
        "id": pid,
        "label": labels[pid],
        "occupation": occupancy,
        "etat": operating,
        "occupied_since": since,
        "source_timestamp": timestamp,
    })

with open(STATE_PATH, "w", encoding="utf-8") as f:
    json.dump(new_state, f, ensure_ascii=False, indent=2)

os.makedirs("docs", exist_ok=True)
payload = {
    "updated_at": iso(current_time),
    "source": "Base nationale consolidée IRVE – données dynamiques",
    "items": items,
}
with open(OUT_PATH, "w", encoding="utf-8") as f:
    json.dump(payload, f, ensure_ascii=False, indent=2)

topic = os.environ.get("NTFY_TOPIC", "").strip()
if notifications and topic:
    body = "\n".join(notifications)
    req = Request(
        "https://ntfy.sh/" + topic,
        data=body.encode("utf-8"),
        headers={"Title": "Borne Type 2 disponible", "Priority": "high", "Tags": "electric_plug"},
        method="POST",
    )
    with urlopen(req, timeout=20) as response:
        if response.status >= 300:
            raise RuntimeError("Échec de l'envoi ntfy : HTTP " + str(response.status))

print("Relevé effectué :", len(items), "prises suivies")
for item in items:
    print(item["id"], item["occupation"], item["etat"], item["source_timestamp"])
print("Notifications envoyées :", len(notifications) if topic else 0)
