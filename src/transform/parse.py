def extract_scores(match):
    """Return (halftime, final) result dicts of one API match.

    Results are found by name because resultTypeID differs in old seasons.
    The final score is used only when the match is finished.
    """
    results = {r["resultName"]: r for r in match["matchResults"]}
    halftime = results.get("Halbzeitergebnis") or results.get("Halbzeit") or {}
    final = results.get("Endergebnis", {}) if match["matchIsFinished"] else {}
    return halftime, final