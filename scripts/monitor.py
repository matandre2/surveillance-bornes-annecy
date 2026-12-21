#!/usr/bin/env python3
import csv, io, json, os, sys
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

URL = "https://transport.data.gouv.fr/resources/84098/download"
IDS = ["FREVCE9990711","FREVCE9990712","FREVCE9990731","FREVCE9990732"]
STATE_PATH = "data/state.json"
STATUS_PATH = "site/status.json"
DIAGNOSTIC_PATH = "site/diagnostic.json"
DIAGNOSTIC_FIELDS = ["id_pdc_itinerance", "id_pdc_local", "id_station_itinerance", "id_station_local", "nom_operateur", "nom_enseigne", "adresse_station", "coordonneesXY", "etat_pdc", "occupation_pdc", "horodatage"]
MAX_DATA_AGE = timedelta(hours=5)
NOW = datetime.now(timezone.utc)

def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def parse_time(value):
    if not value:
        return None
    s=value.strip().replace("Z","+00:00")
    try:
        dt=datetime.fromisoformat(s)
        if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None

def load_json(path, default):
    try:
        with open(path,encoding="utf-8") as f: return json.load(f)
    except (OSError,ValueError): return default

def send_ntfy(topic, title, message):
    if not topic: return
    req=Request("https://ntfy.sh/"+topic, data=message.encode("utf-8"), headers={
        "Title":title, "Priority":"default", "Tags":"electric_plug",
        "Content-Type":"text/plain; charset=utf-8"
    }, method="POST")
    with urlopen(req,timeout=15) as response:
        if response.status >= 300: raise RuntimeError("ntfy HTTP "+str(response.status))

def is_available_transition(previous_occupation, current_occupation):
    """Return True only for a real occupied-to-free transition."""
    return previous_occupation == "occupe" and current_occupation == "libre"


def main():
    state=load_json(STATE_PATH,{"points":{},"notifications_enabled":True})
    old_points=state.get("points",{})
    topic=os.environ.get("NTFY_TOPIC","").strip()
    if not topic:
        print("ATTENTION : secret NTFY_TOPIC non transmis ; les statuts seront mis à jour, mais les notifications ntfy seront désactivées.")

    req=Request(URL,headers={"User-Agent":"surveillance-bornes-annecy/1.0"})
    with urlopen(req,timeout=60) as response:
        raw=response.read()
    text=raw.decode("utf-8-sig")
    reader=csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not {"id_pdc_itinerance","etat_pdc","occupation_pdc","horodatage"}.issubset(reader.fieldnames):
        raise RuntimeError("Colonnes dynamiques IRVE attendues introuvables: "+str(reader.fieldnames))
    rows={}
    for row in reader:
        pid=(row.get("id_pdc_itinerance") or "").strip()
        if pid in IDS:
            ts=parse_time(row.get("horodatage"))
            if pid not in rows or (ts and (not rows[pid]["_ts"] or ts>rows[pid]["_ts"])):
                rows[pid]={"etat":(row.get("etat_pdc") or "inconnu").strip().lower(),
                           "occupation":(row.get("occupation_pdc") or "inconnu").strip().lower(),
                           "source_time":row.get("horodatage","").strip(),
                           "raw":{field:(row.get(field) or "").strip() for field in DIAGNOSTIC_FIELDS},
                           "_ts":ts}
    missing=[pid for pid in IDS if pid not in rows]
    if missing:
        raise RuntimeError("Identifiants absents du flux : "+", ".join(missing))

    out={}
    next_points={}
    for pid in IDS:
        r=rows[pid]
        source_ts=r["_ts"]
        stale=not source_ts or (NOW-source_ts)>MAX_DATA_AGE or source_ts>NOW+timedelta(minutes=5)
        # Keep the last reported state even when its timestamp is old.
        # "stale" is a freshness warning, not a replacement for that state.
        occ=r["occupation"]
        etat=r["etat"]
        prev=old_points.get(pid,{})
        occupied_since=prev.get("occupied_since")
        if occ=="occupe":
            if prev.get("occupation")!="occupe" or not occupied_since:
                occupied_since=iso(NOW)
        else:
            occupied_since=None
        point={"etat":etat,"occupation":occ,"source_time":r["source_time"],
               "occupied_since":occupied_since,"stale":stale}
        out[pid]=point
        next_points[pid]=point
        if state.get("notifications_enabled",True) and is_available_transition(prev.get("occupation"), occ):
            send_ntfy(topic,"Prise Type 2 disponible",pid+" est maintenant libre à Carrefour Énergies Annecy.")
    state["points"]=next_points
    state["last_checked"]=iso(NOW)
    os.makedirs("data",exist_ok=True)
    os.makedirs("site",exist_ok=True)
    with open(STATE_PATH,"w",encoding="utf-8") as f: json.dump(state,f,ensure_ascii=False,indent=2); f.write("\n")
    public={"updated_at":iso(NOW),"points":out}
    diagnostic={"checked_at":iso(NOW),"source_url":URL,"source_columns":reader.fieldnames,
                "points":{pid:rows[pid]["raw"] for pid in IDS}}
    with open(DIAGNOSTIC_PATH,"w",encoding="utf-8") as f: json.dump(diagnostic,f,ensure_ascii=False,indent=2); f.write("\\n")
    with open(STATUS_PATH,"w",encoding="utf-8") as f: json.dump(public,f,ensure_ascii=False,indent=2); f.write("\n")
    print("Statuts traités :",", ".join(pid+"="+out[pid]["occupation"] for pid in IDS))

if __name__=="__main__":
    try: main()
    except (HTTPError,URLError,TimeoutError) as e:
        print("Erreur de récupération du flux :",e,file=sys.stderr); sys.exit(1)
