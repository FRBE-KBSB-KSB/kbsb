"""
Division 6 plays 9 rounds and numbers them itself. The site counts in the 11
rounds of the other divisions, so from round 7 on division 6 is two behind,
and in rounds 5 and 6 it does not play (20 Dec 2026: clubs were shown, and
could fill in, the pairings of 14 February).
"""

from datetime import date, datetime
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

from kbsb.interclubs.helpers import planning_open, results_open, series_round
from kbsb.interclubs.md_interclubs import ICRound, ICSeries
from kbsb.interclubs.series import anon_getICresults, clb_getICseries, isRoundOpen
from kbsb.interclubs.validation import LineUpValidation

ELEVEN = [
    "2026-09-27", "2026-10-11", "2026-11-15", "2026-11-29", "2026-12-20",
    "2027-01-31", "2027-02-14", "2027-03-07", "2027-03-21", "2027-04-11",
    "2027-04-18",
]  # fmt: skip
NINE = [d for i, d in enumerate(ELEVEN) if i not in (4, 5)]
ICDATA = {
    "rounds11": {i: date.fromisoformat(d) for i, d in enumerate(ELEVEN, 1)},
    "rounds9": {i: date.fromisoformat(d) for i, d in enumerate(NINE, 1)},
}
BRUSSELS = ZoneInfo("Europe/Brussels")


def test_series_round():
    assert [series_round(ICDATA, 6, r) for r in range(1, 12)] == [
        1, 2, 3, 4, None, None, 5, 6, 7, 8, 9,
    ]  # fmt: skip
    assert [series_round(ICDATA, 5, r) for r in range(1, 12)] == list(range(1, 12))


def test_nothing_opens_for_division_6_on_a_day_it_does_not_play():
    today = datetime(2026, 12, 20, 16, 0, tzinfo=BRUSSELS)
    assert results_open(ICDATA, 5, 5, today)
    assert not results_open(ICDATA, 5, 6, today)
    assert not planning_open(ICDATA, 5, 6, today.replace(hour=10))
    assert planning_open(ICDATA, 5, 5, today.replace(hour=10))
    # and it does open on division 6's own days, under the site's number
    assert results_open(ICDATA, 7, 6, datetime(2027, 2, 14, 16, tzinfo=BRUSSELS))


def _doc(division):
    return {"division": division, "index": "A"}


def _series(division, rounds):
    return ICSeries.model_construct(
        division=division,
        index="A",
        teams=[],
        rounds=[ICRound.model_construct(round=r, encounters=["x"]) for r in rounds],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "asked,expected",
    [(5, [(5, [5])]), (7, [(5, [7]), (6, [5])]), (4, [(5, [4]), (6, [4])])],
)
async def test_a_club_gets_the_round_played_that_day(asked, expected):
    stored = {5: _series(5, range(1, 12)), 6: _series(6, range(1, 10))}
    cursor = AsyncMock()
    cursor.to_list.return_value = [_doc(5), _doc(6)]
    with (
        patch("kbsb.interclubs.series.a_get_mongodb") as db,
        patch(
            "kbsb.interclubs.series.encode_model",
            lambda model, doc: stored[doc["division"]].model_copy(),
        ),
        patch("kbsb.interclubs.helpers.load_icdata", AsyncMock(return_value=ICDATA)),
    ):
        db.return_value.__getitem__.return_value.find = lambda *a: cursor
        series = await clb_getICseries(101, asked)
    assert [(s.division, [r.round for r in s.rounds]) for s in series] == expected


@pytest.mark.asyncio
async def test_public_results_keep_later_division_6_rounds_closed():
    find = AsyncMock(return_value=_series(6, range(1, 10)))
    with (
        patch("kbsb.interclubs.series.DbICSeries.find_single", find),
        patch("kbsb.interclubs.series.load_icdata", AsyncMock(return_value=ICDATA)),
        freeze_time("2026-12-20 16:00:00"),
    ):
        assert not await isRoundOpen(5, 6)
        series = await anon_getICresults(6, "A")
    assert [r.round for r in series.rounds if r.encounters] == [1, 2, 3, 4]


def test_the_line_up_checks_skip_a_series_that_does_not_play():
    check = LineUpValidation()
    check.icdata = ICDATA
    six = _series(6, range(1, 10))
    assert check._get_round(six, 5) is None
    assert check._get_round(six, 7).round == 5
    assert check._get_round(_series(5, range(1, 12)), 5).round == 5
