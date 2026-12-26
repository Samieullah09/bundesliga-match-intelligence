import pytest

from src.model.elo import START_RATING, expected_home, goal_multiplier, outcome_probs, run_elo
from src.model.fit_elo import brier


def test_equal_teams_without_bonus_are_fifty_fifty():
    assert expected_home(1500, 1500, 0) == pytest.approx(0.5)


def test_home_bonus_raises_home_expectation():
    assert expected_home(1500, 1500, 60) > 0.5


def test_goal_multiplier_grows_with_margin():
    assert goal_multiplier(1) == 1.0
    assert goal_multiplier(2) == 1.5
    assert goal_multiplier(3) == pytest.approx(1.75)


def test_probabilities_sum_to_one():
    assert sum(outcome_probs(0.62, 0.291)) == pytest.approx(1.0)


def test_rating_change_is_zero_sum_and_new_team_starts_at_1500():
    match = {"match_id": 1, "league_shortcut": "bl1", "season_start_year": 2020,
             "home_team_id": 1, "away_team_id": 2, "home_goals_ft": 2, "away_goals_ft": 0}
    row = run_elo([match], 15, 60)[0]
    assert row["home_before"] == START_RATING and row["away_before"] == START_RATING
    assert (row["home_after"] - START_RATING) == pytest.approx(-(row["away_after"] - START_RATING))
    assert row["home_after"] > START_RATING  # winner gains


def test_brier_perfect_and_uniform_guess():
    assert brier([((1, 0, 0), 1.0)]) == 0
    assert brier([((1 / 3, 1 / 3, 1 / 3), 1.0)]) == pytest.approx(6 / 9)