#!/usr/bin/env python3
"""Holt Leos Läufe von Garmin und schreibt sie nach garmin.json (nur Zusammenfassung, kein GPS).
Läuft als GitHub Action. Der Garmin-Schlüssel kommt aus dem Repo-Secret GARMIN_KEY."""
import datetime as dt, json, os, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://personal.connectapi.garmin.com"
OUT = Path(__file__).resolve().parent.parent / "garmin.json"
TAGE = 60


def token(k):
    req = urllib.request.Request(BASE + "/personalapitoken-service/personal-api/personal-api-key/token",
                                 method="POST", data=b"", headers={"Authorization": "ApiKey " + k, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode().strip()
    if t.startswith("{"):
        j = json.loads(t)
        t = j.get("access_token") or j.get("accessToken") or j.get("token") or ""
    return t.strip('"')


def hole(tok, pfad, **q):
    url = BASE + pfad + ("?" + urllib.parse.urlencode(q) if q else "")
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        b = r.read()
    return json.loads(b) if b.strip() else None


def art(x):
    lab = str(x.get("trainingEffectLabel") or "").upper()
    name = str(x.get("activityName") or "").lower()
    an = x.get("anaerobicTrainingEffect") or 0
    if "sprint" in name or lab == "SPRINT" or an >= 3.5:
        return "sprint"
    if "4x4" in name or "4×4" in name or "intervall" in name or "interval" in name or lab in ("VO2MAX", "ANAEROBIC_CAPACITY") or an >= 2:
        return "int"
    if "tempo" in name or lab in ("LACTATE_THRESHOLD", "THRESHOLD", "TEMPO"):
        return "tempo"
    if "fahrtspiel" in name:
        return "fahrt"
    if "regen" in name or lab == "RECOVERY":
        return "regen"
    return "grund"


def main():
    k = os.environ.get("GARMIN_KEY", "").strip()
    if not k:
        sys.exit("GARMIN_KEY fehlt (Repo → Settings → Secrets → Actions).")
    tok = token(k)
    heute = dt.date.today()
    von = (heute - dt.timedelta(days=TAGE)).isoformat()
    akt, start = [], 0
    while True:
        j = hole(tok, "/activitylist-service/activities/search/activities", start=start, limit=50, startDate=von, endDate=heute.isoformat())
        seite = j if isinstance(j, list) else next((v for v in (j or {}).values() if isinstance(v, list)), [])
        akt += seite
        if len(seite) < 50:
            break
        start += 50
    runs = []
    for x in akt:
        typ = str((x.get("activityType") or {}).get("typeKey", ""))
        if "run" not in typ or not x.get("activityId"):
            continue
        dur = x.get("duration") or x.get("movingDuration") or 0
        dist = x.get("distance") or 0
        runs.append({
            "gid": str(x["activityId"]),
            "d": str(x.get("startTimeLocal") or "")[:10],
            "min": round(dur / 60),
            "km": round(dist / 1000, 2) if dist else None,
            "hr": round(x["averageHR"]) if x.get("averageHR") else None,
            "mx": round(x["maxHR"]) if x.get("maxHR") else None,
            "t": art(x),
            "band": "treadmill" in typ or "indoor" in typ,
            "te": round(x["aerobicTrainingEffect"], 1) if x.get("aerobicTrainingEffect") else None,
            "kcal": round(x["calories"]) if x.get("calories") else None,
        })
    runs.sort(key=lambda r: r["d"])
    alt = json.loads(OUT.read_text()) if OUT.exists() else {}
    neu = {"runs": runs}
    if alt.get("runs") == runs:
        print("Keine neuen Läufe.")
        return
    neu["at"] = dt.datetime.utcnow().isoformat(timespec="seconds") + "Z"
    OUT.write_text(json.dumps(neu, ensure_ascii=False, indent=1))
    print(f"{len(runs)} Läufe geschrieben.")


if __name__ == "__main__":
    main()
