"""Phase 2: read-only adapter for the plant's Ignition gateway.

Sources, in order: MQTT Sparkplug B subscription, a read-only WebDev endpoint the plant exposes,
or the tag historian's database with written permission. Writes process_signals and alarms into
staging and a snapshot for the 3D twin. Never writes to Ignition or the PLCs.
Not implemented yet: no live gateway has been connected.
"""
from __future__ import annotations


def to_process_signals(rows: list[dict], tag_map: dict) -> list[dict]:
    """Map historian rows {tagpath, t_stamp, value} to process_signals using packs/ignition/tags.yaml."""
    out = []
    for r in rows:
        m = tag_map.get(r["tagpath"].rsplit("/", 1)[0])
        if not m:
            continue
        sig = r["tagpath"].rsplit("/", 1)[1]
        lim = m["signals"].get(sig, {})
        out.append({"machine_id": m["machine_id"], "ts": r["t_stamp"], "signal": sig, "value": r["value"],
                    "limit_lo": lim.get("lo"), "limit_hi": lim.get("hi"),
                    "source_record": f"ignition:{r['tagpath']}@{r['t_stamp']}"})
    return out
