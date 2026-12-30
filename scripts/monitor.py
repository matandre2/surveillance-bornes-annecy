#!/usr/bin/env python3
"""Surveillance des quatre prises Type 2 du Carrefour Drive Annecy via PlugShare/API.SH."""

import json
import os
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_URL = "https://api.api.sh/plugshare/v1/location?id=717076&fresh=1"
STATE_PATH = "data/state.json"
STATUS_PATH = "site/status.json"
DIAGNOSTIC_PATH = "site/diagnostic.json"

POINTS = {
    "FRALLEGO999071-1": "999071-1",
    "FRALLEGO999071-2": "999071-2",
    "FRALLEGO999073-1": "999073-1",
    "FRALLEGO999073-2": "999073-2",
}


def iso_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def normalize_available(value):
    """1 = disponible, 2 = occupée."""
    if value == 1 or value == "1":
        return "libre"
    if value == 2 or value == "2":
        return "occupe"
    return "inconnu"


def display_occupation(value):
    """Convertit les statuts internes pour leur affichage."""
    return {
        "libre": "libre",
        "occupe": "occupé",
        "inconnu": "inconnu",
    }.get(value, "inconnu")


def is_state_transition(previous, current):
    """Détecte les changements confirmés entre libre et occupé."""
    return (
        previous in ("libre", "occupe")
        and current in ("libre", "occupe")
        and previous != current
    )


def extract_points(payload):
    if str(payload.get("id")) != "717076":
        raise RuntimeError("L'API n'a pas renvoyé la station PlugShare 717076.")

    stations = payload.get("stations")
    if not isinstance(stations, list):
        raise RuntimeError("Réponse API invalide : liste stations absente.")

    found = {}

    for station in stations:
        if not isinstance(station, dict):
            continue

        station_id = station.get("network_station_id") or station.get("name")

        if station_id in POINTS:
            if station_id in found:
                raise RuntimeError(
                    "Identifiant de prise en double : " + station_id
                )
            found[station_id] = station

    missing = [
        station_id
        for station_id in POINTS
        if station_id not in found
    ]

    if missing:
        raise RuntimeError(
            "Prises absentes de la réponse PlugShare : " + ", ".join(missing)
        )

    result = {}

    for station_id, label in POINTS.items():
        station = found[station_id]

        result[station_id] = {
            "label": label,
            "occupation": normalize_available(station.get("available")),
            "available_raw": station.get("available"),
            "status_changed_at": station.get("available_changed_at"),
            "kilowatts": station.get("kilowatts"),
            "plugshare_id": station.get("id"),
        }

    return result


def send_ntfy(topic, lines):
    if not topic or not lines:
        return

    request = Request(
        "https://ntfy.sh/" + topic,
        data="\n".join(lines).encode("utf-8"),
        headers={
            "Title": "Changement d'etat - bornes Allego",
            "Priority": "high",
            "Tags": "electric_plug",
            "Content-Type": "text/plain; charset=utf-8",
        },
        method="POST",
    )

    with urlopen(request, timeout=20) as response:
        if response.status >= 300:
            raise RuntimeError(
                "Échec de l'envoi ntfy : HTTP " + str(response.status)
            )


def main():
    if os.environ.get("SURVEILLANCE_ACTIVE", "").strip().lower() != "true":
        print("Surveillance désactivée : aucun appel API.SH effectué (0 crédit consommé).")
        return

    api_key = os.environ.get("APISH_KEY", "").strip()

    if not api_key:
        raise RuntimeError("Secret APISH_KEY absent.")

    state = load_json(
        STATE_PATH,
        {"points": {}, "notifications_enabled": True}
    )

    previous_points = state.get("points", {})
    topic = os.environ.get("NTFY_TOPIC", "").strip()

    if not topic:
        print("ATTENTION : secret NTFY_TOPIC absent ; aucune notification ne sera envoyée.")

    request = Request(
        API_URL,
        headers={
            "x-api-key": api_key,
            "User-Agent": "surveillance-bornes-annecy/2.0",
        },
    )

    with urlopen(request, timeout=35) as response:
        payload = json.loads(response.read().decode("utf-8"))

    current_time = iso_now()
    current_points = extract_points(payload)

    next_points = {}
    changed = False

    for station_id, current in current_points.items():
        previous = previous_points.get(station_id, {})
        occupation = current["occupation"]

        occupied_since = previous.get("occupied_since")

        if occupation == "occupe":
            if previous.get("occupation") != "occupe" or not occupied_since:
                occupied_since = current_time
        else:
            occupied_since = None

        next_points[station_id] = {
            **current,
            "occupied_since": occupied_since,
        }

        if (
            state.get("notifications_enabled", True)
            and is_state_transition(previous.get("occupation"), occupation)
        ):
            changed = True

    # Une seule notification récapitulative si au moins une prise a changé.
    notification_lines = []

    if changed:
        for station_id, point in next_points.items():
            label = point["label"]
            current = point["occupation"]
            previous = previous_points.get(station_id, {}).get("occupation")

            if is_state_transition(previous, current):
                previous_display = display_occupation(previous)
                current_display = display_occupation(current)
                previous_dot = "🟢" if previous == "libre" else "🔴"
                current_dot = "🟢" if current == "libre" else "🔴"
                notification_lines.append(
                    f"{current_dot} {label} : {previous_dot} {previous_display} → {current_dot} {current_display}"
                )
            else:
                current_display = display_occupation(current)
                current_dot = {
                    "libre": "🟢",
                    "occupe": "🔴",
                    "inconnu": "⚪",
                }.get(current, "⚪")
                notification_lines.append(
                    f"{current_dot} {label} : {current_display}"
                )

    # Enregistrement des états après validation des quatre prises.
    state["points"] = next_points
    state["last_checked"] = current_time
    state["source"] = "PlugShare via API.SH"

    os.makedirs("data", exist_ok=True)
    os.makedirs("site", exist_ok=True)

    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.write("\n")

    public = {
        "updated_at": current_time,
        "fetched_at": payload.get("fetched_at"),
        "cached": payload.get("cached"),
        "source": "PlugShare via API.SH",
        "points": next_points,
    }

    diagnostic = {
        "checked_at": current_time,
        "fetched_at": payload.get("fetched_at"),
        "cached": payload.get("cached"),
        "plugshare_location_id": payload.get("id"),
        "station_name": payload.get("name"),
        "station_count": payload.get("station_count"),
        "available_station_count": payload.get("available_station_count"),
        "in_use_station_count": payload.get("in_use_station_count"),
        "points": next_points,
    }

    for path, data in (
        (STATUS_PATH, public),
        (DIAGNOSTIC_PATH, diagnostic),
    ):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")

    if notification_lines:
        send_ntfy(topic, notification_lines)

    print("Source : PlugShare via API.SH")
    print("Relevé effectué :", len(next_points), "prises Type 2")

    for station_id, point in next_points.items():
        print(
            station_id,
            point["occupation"],
            "available=",
            point["available_raw"],
        )

    print(
        "Données récupérées :",
        payload.get("fetched_at"),
        "| cache :",
        payload.get("cached"),
    )

    print(
        "Notification récapitulative envoyée :",
        bool(notification_lines and topic),
    )


if __name__ == "__main__":
    try:
        main()
    except (
        HTTPError,
        URLError,
        TimeoutError,
        json.JSONDecodeError,
        RuntimeError,
    ) as error:
        print("Erreur de surveillance :", error, file=sys.stderr)
        sys.exit(1)
