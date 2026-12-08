from tsi.standings.ladder import Ladder, Result, Season, Step, order
from tsi.standings.rules import LADDERS, SHARED, ladder_for


def season(results: list[tuple[int, int]], teams: int, **numbers) -> Season:
    """Teams 1..teams; results as (winner, loser)."""
    return Season(list(range(1, teams + 1)), [Result(w, lo) for w, lo in results], **numbers)


def test_conference_win_percentage_comes_first():
    s = season([(1, 2), (1, 3), (2, 3)], teams=3, rating={3: 99.0})
    assert order(s, SHARED) == [1, 2, 3]


def test_two_teams_head_to_head():
    # 1 and 2 are both 2-1; 2 beat 1
    s = season([(2, 1), (1, 3), (1, 4), (2, 5), (3, 2)], teams=5, rating={1: 9.0})
    assert order(s, SHARED)[:2] == [2, 1]


def test_two_teams_who_did_not_meet_go_to_common_opponents():
    # 1 and 2 are 2-1; common opponents 3 and 4: 1 beat both, 2 split them
    s = season([(1, 3), (1, 4), (5, 1), (2, 3), (4, 2), (2, 6)], teams=6, rating={2: 9.0})
    assert order(s, SHARED)[1:3] == [1, 2]  # 5 is 1-0, first


def test_only_the_tied_teams_count_in_head_to_head():
    # A circle 1 > 2 > 3 > 1, but outside it 1 and 3 are 3-1 and 2 is 2-2: 3 beat 1
    results = [(1, 2), (2, 3), (3, 1), (1, 4), (1, 5), (2, 4), (5, 2), (3, 4), (3, 5)]
    assert order(season(results, teams=5), SHARED)[:3] == [3, 1, 2]


def test_a_placed_team_leaves_and_the_rest_restart():
    # 1, 2, 3 are 2-2; 1 beat 2 and 3, who didn't meet: 1 goes first. Then 2 v 3 restart
    # with the two-team steps: no game, so common opponents (1, 6, 7): 2 is 2-1, 3 is 1-2.
    results = [(1, 2), (1, 3), (4, 1), (5, 1), (2, 6), (2, 7), (4, 2), (3, 6), (3, 5), (7, 3)]
    s = season(results, teams=7, rating={3: 10.0})
    ordered = order(s, SHARED, [1, 2, 3])
    assert ordered == [1, 2, 3]


def test_lost_to_all_goes_last_except_in_the_big_ten():
    # 1, 2, 3 all .500; 3 lost to 1 and 2, who didn't meet
    results = [(1, 3), (4, 1), (2, 3), (5, 2), (3, 4), (3, 5)]
    s = season(results, teams=5, rating={1: 1.0, 2: 2.0, 3: 10.0})
    # SHARED: 3 lost to both, so it's last; 1 v 2 then tie on everything up to the rating
    assert order(s, SHARED, [1, 2, 3]) == [2, 1, 3]
    # The Big Ten has no lost-to-all step: nothing else separates them before the rating
    assert order(s, LADDERS["Big Ten"], [1, 2, 3]) == [3, 2, 1]


def test_common_opponents_in_order_of_finish():
    # 1 and 2 are 1-1 and didn't meet; common opponents 3 (3-1) and 4 (1-3): 1 beat 3 and
    # lost to 4, 2 the reverse. All common opponents: equal; the higher-placed one: 1.
    results = [(1, 3), (4, 1), (3, 2), (2, 4), (3, 5), (3, 6), (5, 4), (6, 4)]
    s = season(results, teams=6, rating={2: 10.0})
    assert order(s, LADDERS["Pac-12"], [1, 2]) == [1, 2]
    assert order(s, SHARED, [1, 2]) == [1, 2]


def test_opponents_conference_win_percentage():
    # 2 and 4 are 0-1 and share no opponent: 2 lost to the 2-0 team, 4 to the 1-1 team
    s = season([(1, 2), (3, 4), (1, 3)], teams=4, rating={4: 10.0})
    assert order(s, SHARED, [2, 4]) == [2, 4]


def test_the_mountain_west_goes_to_the_composite():
    # 1, 2, 3 beat each other in a circle: the computer-ranking composite decides (lower wins)
    s = season([(1, 2), (2, 3), (3, 1)], teams=3, composite={1: 60.0, 2: 38.0, 3: 90.0})
    assert order(s, LADDERS["Mountain West"]) == [2, 1, 3]


def test_the_acc_goes_from_head_to_head_to_the_resume():
    s = season([(1, 2), (2, 3), (3, 1)], teams=3, resume={1: 0.2, 2: 0.1, 3: 0.9})
    assert order(s, LADDERS["ACC"]) == [3, 1, 2]


def test_unbroken_ties_fall_back_to_the_rating_then_the_id():
    s = season([], teams=3, rating={2: 5.0, 3: 5.0, 1: 1.0})
    assert order(s, Ladder(two=(), many=())) == [2, 3, 1]


def test_conferences_without_their_own_ladder_share_one():
    assert ladder_for("Big Sky") is SHARED
    assert ladder_for("ACC").two == (Step.HEAD_TO_HEAD, Step.RESUME)
