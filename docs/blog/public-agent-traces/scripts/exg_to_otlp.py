"""Convert Exgentic/traces-v2 rows (CDLA-Permissive-2.0) into OTLP/JSON that agentest reads.

Adapted from the converter used in earlier local validation work
(/workspace/agentest-contract/real/convert_exg.py). Span names, ids, timing,
attributes, events and status are carried over unchanged; only the OTLP/JSON
envelope is added.
"""

import datetime
import json


def ns(iso):
    dt = datetime.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.UTC)
    return str(int(dt.timestamp() * 1_000_000_000))


def val(v):
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, list):
        return {"arrayValue": {"values": [val(x) for x in v]}}
    if isinstance(v, dict):
        return {"stringValue": json.dumps(v)}
    return {"stringValue": str(v)}


def attrs(d):
    return [{"key": k, "value": val(v)} for k, v in (d or {}).items() if v is not None]


KIND = {"SPAN_KIND_INTERNAL": 1, "SPAN_KIND_SERVER": 2, "SPAN_KIND_CLIENT": 3, "SPAN_KIND_PRODUCER": 4, "SPAN_KIND_CONSUMER": 5}


def to_otlp(row):
    spans = []
    for s in row["spans"]:
        ev = []
        try:
            for e in json.loads(s.get("events") or "[]"):
                ev.append({"name": e.get("name", ""), "timeUnixNano": ns(e["timestamp"]) if e.get("timestamp") else ns(s["start_time"]), "attributes": attrs(e.get("attributes"))})
        except Exception:
            pass
        st = s.get("status") or {}
        sp = {
            "traceId": s["trace_id"],
            "spanId": s["span_id"],
            "name": s["name"],
            "kind": KIND.get(s["kind"], 1),
            "startTimeUnixNano": ns(s["start_time"]),
            "endTimeUnixNano": ns(s["end_time"]),
            "attributes": attrs(s["attributes"]),
            "events": ev,
        }
        if s.get("parent_span_id"):
            sp["parentSpanId"] = s["parent_span_id"]
        if st.get("code"):
            sp["status"] = {"code": st["code"], "message": st.get("message") or ""}
        spans.append(sp)
    res = attrs(row["spans"][0].get("resource_attributes"))
    if not any(a["key"] == "service.name" for a in res):
        res.append({"key": "service.name", "value": {"stringValue": f"{row['benchmark']}_{row['harness']}"}})
    return {"resourceSpans": [{"resource": {"attributes": res}, "scopeSpans": [{"scope": {"name": "exgentic"}, "spans": spans}]}]}
