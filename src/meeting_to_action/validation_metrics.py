"""Separate generation, structural validation and quotation metrics."""
def _rate(valid, total):
    return {"valid": valid, "total": total,
            "rate": round(valid/total, 4) if total else None}


def validation_metrics(details):
    first, final, attempts = [], [], []
    first_meetings, final_meetings = [], []
    retried = 0
    for detail in details:
        result = detail.get("result", {})
        segments = result.get("validation_segments")
        if segments is None:
            if "error" in detail:
                segments = [{"attempts": a, "selected_attempt": None}
                            for a in detail.get("validation_segments", [])]
                if not segments:
                    segments = [{"attempts": detail.get("validation_attempts", []),
                                 "selected_attempt": None}]
            else:
                segments = [{"attempts": result.get("validation_attempts", []),
                             "selected_attempt": result.get("selected_attempt")}]
        initial, chosen = [], []
        for segment in segments:
            rows = segment["attempts"]
            attempts.extend(rows)
            retried += len(rows) > 1
            a = rows[0] if rows else {}
            # A failed segment is counted as a failure, not as missing data.
            b = next((row for row in rows if row["attempt"] == segment["selected_attempt"]), {})
            initial.append(a)
            chosen.append(b)
        first.extend(initial)
        final.extend(chosen)
        first_meetings.append(initial)
        final_meetings.append(chosen if "error" not in detail else [{}])
    def summarize(rows, meetings):
        return {
            "json_compliance_by_segment": _rate(sum(bool(a.get("json_valid")) for a in rows),len(rows)),
            "structural_compliance_by_segment": _rate(sum(bool(a.get("structural_valid")) for a in rows),len(rows)),
            "structural_compliance_by_meeting": _rate(sum(bool(m) and all(a.get("structural_valid") for a in m) for m in meetings),len(meetings)),
            "raw_evidence_validity": _rate(sum(a.get("evidence_valid",0) for a in rows),sum(a.get("evidence_total",0) for a in rows)),
        }
    return {"first_pass_validation": summarize(first,first_meetings),
            "final_validation": summarize(final,final_meetings),
            "retry_audit": {"segments_retried": retried, "total_attempts":len(attempts),
                            "attempts_with_errors":sum(bool(a.get("errors")) for a in attempts)},
            "schema_compliance_note": "Legacy schema_compliance combines structure and evidence rejection; evidence_validity measures retained predictions only. Raw evidence validity includes rejected candidates. Semantic correctness requires independent review."}
