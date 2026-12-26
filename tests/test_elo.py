import copy

from src.model.elo import run_elo


def make_matches(n=60):
    """Small fake league: 4 teams playing each other again and again."""
    pairs = [(1, 2), (3, 4), (1, 3), (2, 4), (1, 4), (2, 3)]
    matches = []
    for i in range(n):
        home, away = pairs[i % 6]
        matches.append({
            "match_id": i, "league_shortcut": "bl1", "season_start_year": 2020,
            "home_team_id": home, "away_team_id": away,
            "home_goals_ft": (i * 7) % 4, "away_goals_ft": (i * 5) % 3,
        })
    return matches


def test_future_matches_do_not_change_past_ratings():
    matches = make_matches()
    base = run_elo(matches, 15, 60)

    changed = copy.deepcopy(matches)
    for m in changed[-10:]:            # rewrite the last 10 results
        m["home_goals_ft"], m["away_goals_ft"] = 9, 0
    alt = run_elo(changed, 15, 60)

    for i in range(len(matches) - 10):  # everything before must be identical
        assert base[i]["home_before"] == alt[i]["home_before"]
        assert base[i]["away_before"] == alt[i]["away_before"]


def test_own_result_is_not_used_for_own_prediction():
    matches = make_matches()
    base = run_elo(matches, 15, 60)

    changed = copy.deepcopy(matches)
    changed[20]["home_goals_ft"] = 9    # change only match 20
    alt = run_elo(changed, 15, 60)

    assert base[20]["home_before"] == alt[20]["home_before"]
    assert base[20]["exp_home"] == alt[20]["exp_home"]
    assert base[20]["home_after"] != alt[20]["home_after"]  # only the update moves


def test_rating_before_equals_previous_rating_after():
    last_after = {}
    for r in run_elo(make_matches(), 15, 60):
        for team, before, after in [
            (r["home_team_id"], r["home_before"], r["home_after"]),
            (r["away_team_id"], r["away_before"], r["away_after"]),
        ]:
            if team in last_after:
                assert before == last_after[team]
            last_after[team] = after