from src.transform.parse import extract_scores


def test_new_season_format():
    match = {"matchIsFinished": True, "matchResults": [
        {"resultName": "Halbzeitergebnis", "pointsTeam1": 0, "pointsTeam2": 2, "resultTypeID": 1},
        {"resultName": "Endergebnis", "pointsTeam1": 2, "pointsTeam2": 3, "resultTypeID": 2},
    ]}
    half, final = extract_scores(match)
    assert (half["pointsTeam1"], half["pointsTeam2"]) == (0, 2)
    assert (final["pointsTeam1"], final["pointsTeam2"]) == (2, 3)


def test_old_season_format_with_type_id_zero():
    match = {"matchIsFinished": True, "matchResults": [
        {"resultName": "Endergebnis", "pointsTeam1": 3, "pointsTeam2": 2, "resultTypeID": 0},
        {"resultName": "Halbzeit", "pointsTeam1": 1, "pointsTeam2": 1, "resultTypeID": 0},
    ]}
    half, final = extract_scores(match)
    assert (half["pointsTeam1"], half["pointsTeam2"]) == (1, 1)
    assert (final["pointsTeam1"], final["pointsTeam2"]) == (3, 2)


def test_unfinished_match_has_no_final_score():
    match = {"matchIsFinished": False, "matchResults": [
        {"resultName": "Endergebnis", "pointsTeam1": 1, "pointsTeam2": 0, "resultTypeID": 2},
    ]}
    assert extract_scores(match)[1] == {}