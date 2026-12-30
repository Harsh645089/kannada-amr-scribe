"""Validated structured output.

`to_structured(extraction, amr_review, transcript)` converts the extractor output into one JSON document that follows
STRUCTURED_SCHEMA (JSON Schema draft 2020-12).  `validate()` checks the schema AND three invariants that a schema cannot
express and that protect against invented information:

  I1  a fact whose status is present/absent/uncertain cites at least one evidence sentence
  I2  a fact whose status is not_mentioned/unknown has value null and no evidence
  I3  a fact with verification unsupported/contradictory is never status "present"/"absent" (it is demoted to "unknown")

Status vocabulary (fact level): present | absent | unknown | uncertain | not_mentioned.
Medication status: current | historical | prescribed | discontinued | completed | denied | uncertain | unknown.
"""
from __future__ import annotations

from . import verify as _verify  # noqa: F401  (stage 2 must have run before conversion)

SCHEMA_VERSION = "2.0"
FACT_STATUS = ["present", "absent", "unknown", "uncertain", "not_mentioned"]
MED_STATUS = ["current", "historical", "prescribed", "discontinued", "completed", "denied", "uncertain", "unknown"]
VERDICTS = ["verified", "derived", "unsupported", "contradictory", "unchecked"]

_EVIDENCE = {"type": "object", "required": ["turn", "speaker", "quote"],
             "properties": {"turn": {"type": "integer"}, "speaker": {"type": "string"}, "quote": {"type": "string", "minLength": 1}}}
_FACT = {"type": "object", "required": ["value", "status", "evidence", "speakers", "verification", "flags"],
         "properties": {"value": {"type": ["string", "null"]}, "status": {"enum": FACT_STATUS},
                        "evidence": {"type": "array", "items": _EVIDENCE}, "speakers": {"type": "array", "items": {"type": "string"}},
                        "verification": {"enum": VERDICTS}, "flags": {"type": "array", "items": {"type": "string"}},
                        "alternatives": {"type": "array", "items": {"type": "object", "required": ["value"], "properties": {"value": {"type": "string"}}}}}}
_COURSE = {"type": "object", "required": ["tags", "pattern", "evidence", "verification"],
           "properties": {"tags": {"type": "array", "items": {"enum": ["improving", "persistent", "worsening", "resolved"]}},
                          "pattern": {"type": ["string", "null"]}, "evidence": {"type": "array", "items": _EVIDENCE}, "verification": {"enum": VERDICTS}}}
_SOURCE = {"type": "object", "required": ["type", "previously_prescribed", "leftover", "self_administered", "current_prescription", "summary", "evidence"],
           "properties": {"type": {"enum": ["leftover_self_administered", "leftover", "self_obtained", "prescribed", "not_mentioned"]},
                          "previously_prescribed": {"type": "boolean"}, "prescribed_for": {"type": ["string", "null"]}, "leftover": {"type": "boolean"},
                          "self_administered": {"type": "boolean"}, "current_prescription": {"enum": ["yes", "no", "not_reported"]},
                          "summary": {"type": "string"}, "evidence": {"type": "array", "items": _EVIDENCE}, "verification": {"enum": VERDICTS}}}
_NAMED = {"type": "object", "required": ["name", "status", "evidence", "speakers", "verification"],
          "properties": {"name": {"type": "string"}, "status": {"enum": FACT_STATUS}, "evidence": {"type": "array", "items": _EVIDENCE},
                         "speakers": {"type": "array", "items": {"type": "string"}}, "verification": {"enum": VERDICTS},
                         "duration": _FACT, "severity": _FACT, "course": _COURSE, "timing": {"type": ["string", "null"]}, "flags": {"type": "array", "items": {"type": "string"}}}}
_MED = {"type": "object",
        "required": ["name", "name_confidence", "is_antibiotic", "status", "temporal_context", "amount_per_administration", "strength", "dose", "frequency", "duration_prescribed",
                     "duration_taken", "missed_doses", "reason_stopped", "evidence", "speakers", "verification", "flags"],
        "properties": {"name": {"type": ["string", "null"]}, "name_confidence": {"enum": ["confirmed", "suspected", "unknown"]},
                       "is_antibiotic": {"type": "boolean"}, "drug_class": {"type": ["string", "null"]}, "status": {"enum": MED_STATUS},
                       "temporal_context": {"enum": ["current_episode", "historical"]},
                       "dose": _FACT, "strength": _FACT, "amount_per_administration": _FACT, "frequency": _FACT, "duration_prescribed": _FACT, "duration_taken": _FACT, "reason_stopped": _FACT,
                       "missed_doses": {"type": "array", "items": {"type": "object", "required": ["text", "evidence"]}},
                       "restarted_after_gap": {"type": ["boolean", "null"]}, "source": {"type": "string"}, "source_detail": _SOURCE,
                       "evidence": {"type": "array", "items": _EVIDENCE}, "speakers": {"type": "array", "items": {"type": "string"}},
                       "verification": {"enum": VERDICTS}, "flags": {"type": "array", "items": {"type": "string"}}}}
_REACTION = {"type": "object", "required": ["kind", "medicine", "symptoms", "status", "evidence", "speakers", "verification"],
             "properties": {"kind": {"enum": ["current", "historical"]}, "medicine": {"type": "string"}, "symptoms": {"type": "array", "items": {"type": "string"}},
                            "timing": {"type": ["string", "null"]}, "status": {"enum": FACT_STATUS}, "confirmed_allergy": {"const": False},
                            "evidence": {"type": "array", "items": _EVIDENCE}, "speakers": {"type": "array", "items": {"type": "string"}},
                            "verification": {"enum": VERDICTS}}}
_ADVICE = {"type": "object", "required": ["type", "text", "speaker", "evidence", "verification"],
           "properties": {"type": {"type": "string"}, "text": {"type": "string"}, "speaker": {"type": "string"},
                          "urgency": {"type": ["string", "null"]}, "condition": {"type": ["string", "null"]},
                          "evidence": {"type": "array", "items": _EVIDENCE}, "verification": {"enum": VERDICTS}}}

STRUCTURED_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema", "title": "Kannada AMR scribe - structured conversation record",
    "type": "object",
    "required": ["schema_version", "patient", "symptoms", "history", "medications", "allergies", "reactions", "advice", "follow_up", "amr_review", "verification_summary"],
    "properties": {
        "schema_version": {"const": SCHEMA_VERSION},
        "patient": {"type": "object", "required": ["name", "age", "gender", "location"], "properties": {k: _FACT for k in ("name", "age", "gender", "location")}},
        "symptoms": {"type": "array", "items": _NAMED},
        "history": {"type": "array", "items": _NAMED},
        "family_history": {"type": "array", "items": _NAMED},
        "medications": {"type": "array", "items": _MED},
        "medications_denied": {"type": "array", "items": _EVIDENCE},
        "allergies": {"type": "object", "required": ["status", "confirmed_allergies", "evidence", "verification", "allergy_confirmation", "other_allergies"],
                      "properties": {"status": {"enum": FACT_STATUS},
                                     "allergy_confirmation": {"enum": ["not_established", "reported_by_patient", "denied", "not_mentioned"]},
                                     "other_allergies": {"type": "object", "required": ["status", "evidence"], "properties": {"status": {"enum": ["absent", "not_mentioned"]}, "evidence": {"type": "array", "items": _EVIDENCE}}}, "confirmed_allergies": {"type": "array", "items": {"type": "string"}},
                                     "evidence": {"type": "array", "items": _EVIDENCE}, "verification": {"enum": VERDICTS}, "note": {"type": "string"}}},
        "reactions": {"type": "array", "items": _REACTION},
        "advice": {"type": "array", "items": _ADVICE},
        "follow_up": {"type": "array", "items": _ADVICE},
        "amr_review": {"type": "object", "required": ["prompts"], "properties": {"prompts": {"type": "array", "items": {"type": "object", "required": ["id", "rule", "category", "text_en"]}}}},
        "verification_summary": {"type": "object", "required": ["verified", "derived", "unsupported", "contradictory", "total"]},
    },
}

_FACT_MAP = {"found": "present", "not_mentioned": "not_mentioned", "not_applicable": "not_mentioned", "needs_verification": "uncertain",
             "conflicting": "uncertain", "unverified": "unknown", "present": "present", "denied": "absent", "uncertain": "uncertain",
             "unknown": "unknown", "reaction_reported": "uncertain", "reported": "present"}
_MED_MAP = {"current": "current", "present": "current", "stopped": "discontinued", "completed": "completed", "denied": "denied", "historical": "historical",
            "taken_past_or_unclear": "uncertain", "unclear": "uncertain", "uncertain": "uncertain", "needs_verification": "uncertain", "unverified": "unknown"}


def _speakers(evs):
    out = []
    for e in evs or []:
        for s in str(e.get("speaker", "")).split("/"):
            s = s.strip()
            if s and s not in out:
                out.append(s)
    return out


def _ev(evs):
    return [{"turn": int(e["turn"]), "speaker": str(e["speaker"]), "quote": e["quote"]} for e in (evs or []) if e and e.get("quote")]


def _verdict(f):
    return f.get("verification", "unchecked")


def _status(f, mapping=_FACT_MAP):
    st = f.get("status_before_verification") if f.get("status") == "unverified" else f.get("status")
    s = mapping.get(st, "unknown")
    return "unknown" if _verdict(f) in ("unsupported", "contradictory") else s


def _fact(f):
    if isinstance(f, str):        # a bare string such as "Not mentioned" (field never filled)
        f = {"value": f, "status": "not_mentioned", "evidence": [], "flags": []}
    if not f:
        return {"value": None, "status": "not_mentioned", "evidence": [], "speakers": [], "verification": "unchecked", "flags": []}
    st = _status(f)
    ev = _ev(f.get("evidence"))
    val = f.get("value")
    if st in ("not_mentioned", "unknown") and not ev:
        val = None
    out = {"value": None if val in (None, "Not mentioned", "Not applicable") else str(val), "status": st, "evidence": ev,
           "speakers": _speakers(ev), "verification": _verdict(f), "flags": list(f.get("flags", []))}
    if f.get("alternatives"):
        out["alternatives"] = [{"value": a["value"], "evidence": _ev([a["evidence"]] if isinstance(a.get("evidence"), dict) else a.get("evidence"))} for a in f["alternatives"]]
    return out


def _named(x):
    ev = _ev(x.get("evidence"))
    out = {"name": x["name"], "status": _status(x), "evidence": ev, "speakers": _speakers(ev), "verification": _verdict(x), "flags": list(x.get("flags", []))}
    if "duration" in x and x["duration"] is not None:
        out["duration"] = _fact(x["duration"])
    if "severity" in x:
        out["severity"] = _fact(x["severity"])
    if "course" in x:
        c = x["course"] or {}
        out["course"] = {"tags": list(c.get("tags", [])), "pattern": c.get("pattern"), "evidence": _ev(c.get("evidence")), "verification": _verdict(c)}
    if "timing" in x:
        out["timing"] = None if x["timing"] in (None, "Not mentioned") else x["timing"]
    return out


def _med(m):
    ev = _ev(m.get("evidence"))
    st = _MED_MAP.get(m.get("status_before_verification") if m.get("status") == "unverified" else m.get("status"), "unknown")
    if m.get("temporal_context") == "historical" and st in ("current", "uncertain"):
        st = "historical"
    if _verdict(m) in ("unsupported", "contradictory"):
        st = "unknown"
    prescribed = m.get("prescribed", "")
    return {"name": m["name"] if m.get("named") else None, "name_status": ("named" if m.get("named") else "unknown_to_patient" if m.get("name_unknown_evidence") else "not_mentioned"), "name_confidence": m.get("name_confidence", "unknown"),
            "name_evidence": _ev(m.get("name_evidence")), "is_antibiotic": bool(m["is_antibiotic"]), "drug_class": m.get("drug_class"),
            "status": st, "temporal_context": m.get("temporal_context", "current_episode"),
            "dose": _fact(m["dose"]), "strength": _fact(m["dose"]), "amount_per_administration": _fact(m.get("amount")), "frequency": _fact(m["frequency"]),
            "duration_prescribed": _fact(m.get("duration_prescribed")), "duration_taken": _fact(m.get("duration_taken")),
            "missed_doses": [{"text": d["text"], "evidence": _ev([d["evidence"]])} for d in m.get("missed_doses", [])],
            "restarted_after_gap": m.get("restarted_after_gap"), "reason_stopped": _fact(m["reason_stopped"]),
            "source": prescribed or "Not mentioned",
            "source_detail": ({k: v for k, v in {**m["source"], "evidence": _ev(m["source"].get("evidence")), "verification": _verdict(m["source"])}.items() if k != "detailed"}
                              if m.get("source") else {"type": "not_mentioned", "previously_prescribed": False, "leftover": False, "self_administered": False,
                                                       "current_prescription": "not_reported", "summary": "Not mentioned", "evidence": [], "verification": "unchecked"}),
            "evidence": ev, "speakers": _speakers(ev), "verification": _verdict(m),
            "flags": list(m.get("flags", []))}


def _advice(x):
    ev = _ev(x.get("evidence"))
    return {"type": x["kind"], "types": x.get("kinds", [x["kind"]]), "text": x["text"], "speaker": x.get("speaker", ""), "urgency": x.get("urgency"),
            "condition": x.get("condition"), "evidence": ev, "verification": _verdict(x), "flags": list(x.get("flags", []))}


def to_structured(extraction: dict, amr_review: dict, transcript=None) -> dict:
    a = extraction["allergies"]
    aev = _ev(a.get("evidence"))
    allergy_map = {"denied": "absent", "reported": "present", "not_mentioned": "not_mentioned", "needs_verification": "uncertain", "reaction_reported": "uncertain"}
    ast = allergy_map.get(a.get("status_before_verification") if a.get("status") == "unverified" else a.get("status"), "unknown")
    if _verdict(a) in ("unsupported", "contradictory"):
        ast = "unknown"
    adv = [x for x in extraction["advice"]]
    out = {
        "schema_version": SCHEMA_VERSION,
        "transcript": ({"turns": len(transcript.turns), "source": transcript.source, "language": transcript.language, "asr_model": transcript.asr_model,
                        "was_corrected": transcript.original_turns is not None} if transcript is not None else None),
        "patient": {k: _fact(v) for k, v in extraction["patient"].items()},
        "symptoms": [_named(s) for s in extraction["symptoms"]],
        "history": [_named(h) for h in extraction["history"]],
        "family_history": [_named(h) for h in extraction["family_history"]],
        "medications": [_med(m) for m in extraction["medications"]],
        "medications_denied": _ev(extraction.get("medications_denied")),
        "allergies": {"status": ast, "confirmed_allergies": [r.get("allergen", "") if isinstance(r, dict) else str(r) for r in a.get("reported", [])],
                      "evidence": aev, "verification": _verdict(a), "note": a.get("value", ""),
                      "allergy_confirmation": a.get("confirmed_allergy", "not_mentioned"),
                      "other_allergies": {"status": "absent" if a.get("other_allergies_denied") else "not_mentioned", "evidence": _ev(a.get("other_denied_evidence"))}},
        "reactions": [{"kind": r["kind"], "medicine": r["medicine"], "symptoms": list(r["symptoms"]), "timing": r.get("timing"),
                       "status": _status(r), "confirmed_allergy": False, "evidence": _ev([r["evidence"]]), "speakers": _speakers([r["evidence"]]),
                       "verification": _verdict(r)} for r in a.get("reactions", [])],
        "advice": [_advice(x) for x in adv if x["kind"] in ("advice", "investigation", "caution") and not (set(x.get("kinds", [])) & {"emergency", "bring_documents", "referral", "follow_up"})],
        "follow_up": [_advice(x) for x in adv if x["kind"] in ("referral", "follow_up", "emergency", "bring_documents")],
        "amr_review": {"prompts": [{k: p[k] for k in ("id", "rule", "category", "priority", "text_en", "evidence")} for p in amr_review["prompts"]]},
        "verification_summary": dict(extraction.get("verification_report", {}).get("summary", {"verified": 0, "derived": 0, "unsupported": 0, "contradictory": 0, "total": 0})),
    }
    return out


def _walk_facts(doc: dict):
    def facts(o, path):
        if isinstance(o, dict):
            if {"value", "status", "evidence", "verification"} <= o.keys() or ("status" in o and "evidence" in o and "verification" in o):
                yield path, o
            for k, v in o.items():
                yield from facts(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from facts(v, f"{path}[{i}]")
    yield from facts(doc, "$")


def invariant_errors(doc: dict) -> list[str]:
    errs = []
    for path, f in _walk_facts(doc):
        st, ev = f.get("status"), f.get("evidence", [])
        if st in ("present", "absent", "uncertain") and not ev and path.split(".")[-1] not in ("alternatives",):
            errs.append(f"{path}: status '{st}' without evidence (I1)")
        if st in ("not_mentioned", "unknown") and "value" in f and f["value"] is not None and not ev:
            errs.append(f"{path}: value '{f['value']}' with status '{st}' and no evidence (I2)")
        if f.get("verification") in ("unsupported", "contradictory") and st in ("present", "absent"):
            errs.append(f"{path}: unverified field kept as '{st}' (I3)")
    return errs


def validate(doc: dict) -> list[str]:
    """Return a list of error strings ([] when valid)."""
    try:
        import jsonschema
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("jsonschema is required: pip install jsonschema") from e
    v = jsonschema.Draft202012Validator(STRUCTURED_SCHEMA)
    errs = [f"{'/'.join(map(str, e.absolute_path)) or '$'}: {e.message[:160]}" for e in sorted(v.iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))]
    return errs + invariant_errors(doc)
