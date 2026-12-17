#!/usr/bin/env python3
"""Validate agency identity and initiative assessments."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))
def require(condition, message):
    if not condition:
        raise SystemExit(message)
registry = load("docs/california/agencies.json")
dataset = load("docs/initiatives/audio-muting-assessments.json")
jurisdictions = {r["code"] for r in load("docs/jurisdictions/jurisdictions.json")["jurisdictions"]}
counties = {r["stable_geographic_code"] for r in load("docs/california/county-coverage-units.json")["units"]}
facilities = {r["facility_id"]: r for p in (ROOT / "registry/data/facilities").glob("*.json") for r in [json.loads(p.read_text(encoding="utf-8"))]}
require(registry["jurisdiction_id"] in jurisdictions and registry["jurisdiction_id"] == dataset["jurisdiction_id"] == "CA", "Invalid jurisdiction")
ids = set()
names = set()
for a in registry["agencies"]:
    aid = a["agency_id"]
    require(aid.startswith("CA-") and aid not in ids, "Invalid or duplicate agency ID: " + aid)
    require(a["name"].casefold() not in names, "Duplicate agency name")
    ids.add(aid)
    names.add(a["name"].casefold())
    require(a["type"] in {"municipal", "county", "state", "specialized"}, "Invalid agency type")
    require(a.get("county_geoid") is None or a["county_geoid"] in counties, "Invalid county GEOID")
    require(bool(a.get("identity_source")), "Missing identity source")
    for fid in a["facility_ids"]:
        require(fid in facilities and facilities[fid]["agency"] == a["name"], "Facility agency mismatch: " + fid)
seen = set()
for row in dataset["assessments"]:
    aid = row["agency_id"]
    require(aid in ids and aid not in seen, "Unknown or duplicate assessment: " + aid)
    seen.add(aid)
    for field, allowed in {
        "research_status": {"not_researched", "in_progress", "reviewed"},
        "deployment": {"unknown", "yes", "no"},
        "audio_muting_policy": {"unknown", "prohibited", "restricted", "broad_discretion", "unclear", "not_applicable"},
        "technical_mute_capability": {"unknown", "enabled", "disabled", "mixed", "not_applicable"},
        "incident_consultations": {"unknown", "prohibited", "restricted", "permitted", "unclear", "not_applicable"},
        "justification_required": {"unknown", "yes", "no", "conditional", "not_applicable"},
    }.items():
        require(row[field] in allowed, aid + ": invalid " + field)
    require(isinstance(row["sources"], list) and isinstance(row["exceptions"], list), "Invalid evidence fields")
    if any(row[k] != "unknown" for k in ("deployment", "audio_muting_policy", "technical_mute_capability", "incident_consultations", "justification_required")):
        require(row["sources"] and row["last_verified"] and row["research_status"] != "not_researched", aid + ": finding requires source, date and research")
    if row["audio_muting_policy"] == "not_applicable":
        require(row["deployment"] == "no", aid + ": not applicable requires verified nondeployment")
    for s in row["sources"]:
        require(all(s.get(k) for k in ("url", "title", "locator", "accessed_date")), aid + ": incomplete source")
require(seen == ids, "Assessment coverage mismatch")
print(f"Validated {len(ids)} California agencies and {len(seen)} assessments")
