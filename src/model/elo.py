START_RATING = 1500


def expected_home(rating_home, rating_away, home_bonus):
    """Expected score of the home team (between 0 and 1)."""
    return 1 / (1 + 10 ** (-(rating_home + home_bonus - rating_away) / 400))


def goal_multiplier(goal_diff):
    """Bigger wins move the ratings more."""
    if goal_diff <= 1:
        return 1.0
    if goal_diff == 2:
        return 1.5
    return (11 + goal_diff) / 8


def outcome_probs(exp_home, draw_scale):
    """Turn expected score into (home win, draw, away win) probabilities."""
    draw = draw_scale * 4 * exp_home * (1 - exp_home)
    return exp_home - draw / 2, draw, 1 - exp_home - draw / 2


def run_elo(matches, k, home_bonus):
    """Walk through matches in kickoff order.

    Every row keeps the ratings BEFORE the match, so a prediction
    never uses information from the match itself or the future.
    """
    ratings = {}
    league_teams = {}
    rows = []
    for m in matches:
        seen = league_teams.setdefault(m["league_shortcut"], set())
        home, away = m["home_team_id"], m["away_team_id"]

        for team in (home, away):
            if team not in ratings:
                # new team starts at the average of its league so far
                pool = [ratings[t] for t in seen]
                ratings[team] = sum(pool) / len(pool) if pool else START_RATING
            seen.add(team)

        r_home, r_away = ratings[home], ratings[away]
        exp_home = expected_home(r_home, r_away, home_bonus)

        diff = m["home_goals_ft"] - m["away_goals_ft"]
        actual = 1.0 if diff > 0 else 0.5 if diff == 0 else 0.0
        k_eff = k * goal_multiplier(abs(diff))
        change = k_eff * (actual - exp_home)

        ratings[home] = r_home + change
        ratings[away] = r_away - change

        rows.append({
            "match_id": m["match_id"], "season": m["season_start_year"],
            "home_team_id": home, "away_team_id": away,
            "home_before": r_home, "away_before": r_away,
            "home_after": ratings[home], "away_after": ratings[away],
            "k_eff": k_eff, "exp_home": exp_home, "result": actual,
        })
    return rows