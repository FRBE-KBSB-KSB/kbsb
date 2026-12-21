# copyright Ruben Decrop 2012 - 2024

import logging
from datetime import UTC, datetime, time, timedelta
from typing import Any, cast
from zoneinfo import ZoneInfo

import pymongo
from reddevil.core import (
    RdBadRequest,
    RdException,
    RdNotFound,
    a_get_mongodb,
    encode_model,
    get_settings,
)

from . import (
    GAMERESULT,
    PLAYERSPERDIVISION,
    DbICSeries,
    DbICSeries2324,
    DbICSeries2425,
    DbICSeries2526,
    DbICStandings,
    DbICStandings2324,
    DbICStandings2425,
    DbICStandings2526,
    ICEncounter,
    ICGame,
    ICGameDetails,
    ICPlanning,
    ICResultItem,
    ICRound,
    ICSeries,
    ICSeriesDB,
    ICSeriesUpdate,
    ICStandingsDB,
    ICTeam,
    ICTeamGame,
    ICTeamStanding,
    ICValidationError,
    anon_getICclub,
    anon_getICclub_archive,
    load_icdata,
    ptable10,
    ptable12,
)
from .helpers import check_planning_open, check_results_open, to_series_round
from .validation import LineUpValidation

logger = logging.getLogger(__name__)

settings = get_settings()

belzone = ZoneInfo("Europe/Brussels")

# CRUD


async def create_icseries(division: int, index: str | None) -> str:
    """
    create a new InterclubSeries returning its id
    """
    logger.debug("create icseries")
    doc = {"division": division, "index": index or "", "teams": []}
    logger.debug("create series {doc}")
    return await DbICSeries.add(doc)  # type: ignore


async def get_icseries(id: str, options: dict | None = None) -> ICSeries:
    """
    get the interclub series
    """
    logger.debug("get icseries")
    filter = dict(options or {})
    filter["_model"] = filter.pop("_model", ICSeries)
    filter["id"] = id
    return cast(ICSeries, await DbICSeries.find_single(filter))


async def get_icseries2(options: dict | None = None) -> list[ICSeries]:
    """
    get the interclub series
    """
    logger.debug("get icseries2")
    filter = dict(options or {})
    filter["_model"] = filter.pop("_model", ICSeries)
    return [cast(ICSeries, x) for x in await DbICSeries.find_multiple(filter)]


async def get_icseries_all() -> list[ICSeries]:
    """
    get all the interclub series
    """
    return [
        cast(ICSeries, x) for x in await DbICSeries.find_multiple({"_model": ICSeries})
    ]


async def update_icseries(
    division: int, index: str, iu: ICSeriesUpdate, options: dict[str, Any] | None = None
) -> ICSeries:
    """
    update a interclub series
    """
    logger.info(f"update icseries {division} {index}")
    options1 = dict(options or {})
    options1["_model"] = options1.pop("_model", ICSeries)
    iudict = iu.model_dump(exclude_unset=True)
    return cast(
        ICSeries,
        await DbICSeries.update(
            {"division": division, "index": index}, iudict, options1
        ),
    )


# business methods


async def isRoundOpen(round: int, division: int = 0) -> bool:
    """
    returns True is we passed 15h of the day of the round
    """
    icdata = await load_icdata()
    assert icdata
    rd = "rounds9" if division == 6 else "rounds11"
    rounddate = icdata[rd].get(round)
    if not rounddate:
        return False
    now = datetime.now(tz=belzone)
    rounddatetime = datetime.combine(rounddate, time(hour=14), tzinfo=belzone)
    return now > rounddatetime


async def _series_of_round(idclub: int, round: int) -> list[ICSeries]:
    """
    the series of a club, each with only the round played in this round of the
    11-round calendar; a series that does not play then is left out
    """
    db = a_get_mongodb()
    coll = db[DbICSeries.COLLECTION]
    proj: dict = {i: 1 for i in ICSeries.model_fields}
    filter = {}
    if idclub:
        filter["teams.idclub"] = idclub
    series = []
    cursor = coll.find(filter, proj)
    for doc in await cursor.to_list(length=100):
        s = encode_model(ICSeries, doc)
        if round:
            own = await to_series_round(s.division, round)
            if own is None:
                continue
            s.rounds = [r for r in s.rounds if r.round == own]
        series.append(s)
    return series


async def anon_get_icseries_clubround(idclub: int, round: int) -> list[ICSeries]:
    """
    get IC club by idclub, returns None if nothing found or round is not open yet
    """
    if not await isRoundOpen(round):
        logger.info("XXXXXX round not open yet")
        return []
    return await _series_of_round(idclub, round)


async def clb_getICseries(idclub: int, round: int) -> list[ICSeries] | None:
    """
    get IC club by idclub, returns None if nothing found
    """
    if not round:
        return []
    return await _series_of_round(idclub, round)


async def _apply_planning(icplanning: ICPlanning) -> dict:
    """
    apply the planning of a club, returns a dict indexed by (division,index)
    """
    seriesdict: dict = {}
    for plan in icplanning.plannings:
        if (plan.division, plan.index) in seriesdict:
            sr = seriesdict[(plan.division, plan.index)]
        else:
            sr = await DbICSeries.find_single(
                {"division": plan.division, "index": plan.index, "_model": ICSeries}
            )
            assert isinstance(sr, ICSeries)
        own = await to_series_round(sr.division, icplanning.round)
        curround = None
        for r in sr.rounds:
            if r.round == own:
                curround = r
        if not curround:
            raise RdBadRequest(description="InvalidRound")
        for enc in curround.encounters:
            if (
                plan.playinghome
                and (enc.icclub_home == icplanning.idclub)
                and (plan.pairingnumber == enc.pairingnr_home)
            ):
                if enc.games:
                    for ix, g in enumerate(enc.games):
                        g.idnumber_home = plan.games[ix].idnumber_home or 0
                else:
                    enc.games = [
                        ICGame(
                            idnumber_home=g.idnumber_home or 0,
                            idnumber_visit=0,
                        )
                        for g in plan.games
                    ]
            if (
                not plan.playinghome
                and (enc.icclub_visit == icplanning.idclub)
                and (plan.pairingnumber == enc.pairingnr_visit)
            ):
                if enc.games:
                    for ix, g in enumerate(enc.games):
                        g.idnumber_visit = plan.games[ix].idnumber_visit or 0
                else:
                    enc.games = [
                        ICGame(
                            idnumber_home=0,
                            idnumber_visit=g.idnumber_visit or 0,
                        )
                        for g in plan.games
                    ]
        seriesdict[(sr.division, sr.index)] = sr
    return seriesdict


async def clb_saveICplanning(icplanning: ICPlanning) -> None:
    """
    save a lists of pleanning per team
    """
    await check_planning_open(
        icplanning.round, [p.division for p in icplanning.plannings]
    )
    seriesdict = await _apply_planning(icplanning)
    for s in seriesdict.values():
        await DbICSeries.update(
            {"division": s.division, "index": s.index},
            {"rounds": [r.model_dump() for r in s.rounds]},
        )


async def clb_validateICplanning(
    icplanning: ICPlanning,
) -> list[ICValidationError]:
    """
    save a lists of planning per team
    """
    seriesdict = await _apply_planning(icplanning)
    lineUpValidation = LineUpValidation()
    await lineUpValidation.validate_planning(
        icplanning.idclub, icplanning.round, seriesdict
    )
    logger.info(f"validationerrors {lineUpValidation.validationerrors}")
    return lineUpValidation.validationerrors


async def mgmt_saveICresults(results: list[ICResultItem]) -> None:
    """
    save a list of results per team
    """
    for res in results:
        s = await DbICSeries.find_single(
            {"division": res.division, "index": res.index, "_model": ICSeriesDB}
        )
        assert isinstance(s, ICSeriesDB)
        own = await to_series_round(s.division, res.round)
        curround = None
        for r in s.rounds:
            if r.round == own:
                curround = r
        if not curround:
            raise RdBadRequest(description="InvalidRound")
        for enc in curround.encounters:
            if enc.icclub_home == 0 or enc.icclub_visit == 0:
                continue
            if (
                enc.icclub_home == res.icclub_home
                and enc.icclub_visit == res.icclub_visit
                and enc.pairingnr_home == res.pairingnr_home
                and enc.pairingnr_visit == res.pairingnr_visit
            ):
                enc.games = [
                    ICGame(
                        idnumber_home=g.idnumber_home,
                        idnumber_visit=g.idnumber_visit,
                        result=g.result,
                        overruled=g.overruled,
                    )
                    for g in res.games
                ]
                if res.signhome_idnumber:
                    enc.signhome_idnumber = res.signhome_idnumber
                    enc.signhome_ts = res.signhome_ts
                if res.signvisit_idnumber:
                    enc.signvisit_idnumber = res.signvisit_idnumber
                    enc.signvisit_ts = res.signvisit_ts
                calc_points(enc)
        await DbICSeries.update(
            {"division": res.division, "index": res.index},
            {"rounds": [r.model_dump() for r in s.rounds]},
        )
        await calc_standings(s)


def _games_key(games) -> list[tuple[int, int, str]]:
    """
    the games of a result as plain values, trailing empty boards dropped, so a
    card padded to the number of boards compares equal to the stored one
    """
    key = [
        (g.idnumber_home or 0, g.idnumber_visit or 0, str(g.result or ""))
        for g in games
    ]
    while key and key[-1] == (0, 0, ""):
        key.pop()
    return key


async def clb_saveICresults(
    results: list[ICResultItem], signing_clubs: frozenset[int] = frozenset()
) -> None:
    """
    save a list of results per team
    signing_clubs: the clubs the caller may sign for (an interclub role there)

    A signature is for the result as it stands. So:
    - changing the games of a played result (an overwrite) removes both
      signatures; the clubs sign the new result again
    - a new signature sent with games that differ from the stored ones is
      refused (ResultChangedReload): the card was loaded before someone else
      overwrote it, and signing must not quietly put the old games back
    """
    await check_results_open([(res.round, res.division) for res in results])
    for res in results:
        s = await DbICSeries.find_single(
            {"division": res.division, "index": res.index, "_model": ICSeriesDB}
        )
        assert isinstance(s, ICSeriesDB)
        own = await to_series_round(s.division, res.round)
        curround = None
        for r in s.rounds:
            if r.round == own:
                curround = r
        if not curround:
            raise RdBadRequest(description="InvalidRound")
        for enc in curround.encounters:
            if enc.icclub_home == 0 or enc.icclub_visit == 0:
                continue
            if (
                enc.icclub_home == res.icclub_home
                and enc.icclub_visit == res.icclub_visit
                and enc.pairingnr_home == res.pairingnr_home
                and enc.pairingnr_visit == res.pairingnr_visit
            ):
                changed = enc.played and _games_key(res.games) != _games_key(enc.games)
                signs_now = bool(
                    (
                        res.signhome_idnumber
                        and res.signhome_idnumber != enc.signhome_idnumber
                        and enc.icclub_home in signing_clubs
                    )
                    or (
                        res.signvisit_idnumber
                        and res.signvisit_idnumber != enc.signvisit_idnumber
                        and enc.icclub_visit in signing_clubs
                    )
                )
                if changed and signs_now:
                    raise RdBadRequest(description="ResultChangedReload")
                # a club cannot set or clear an overrule: each board keeps the
                # one the tournament director stored
                stored = {ix: g.overruled for ix, g in enumerate(enc.games)}
                enc.games = [
                    ICGame(
                        idnumber_home=g.idnumber_home,
                        idnumber_visit=g.idnumber_visit,
                        result=g.result,
                        overruled=stored.get(ix) or GAMERESULT.NOTOVERRULED,
                    )
                    for ix, g in enumerate(res.games)
                ]
                if changed:
                    enc.signhome_idnumber = 0
                    enc.signhome_ts = None
                    enc.signvisit_idnumber = 0
                    enc.signvisit_ts = None
                    res.signhome_idnumber = 0
                    res.signvisit_idnumber = 0
                # a club signs only its own side, at the server's time; a
                # signature sent back unchanged keeps its stored time
                if (
                    res.signhome_idnumber
                    and res.signhome_idnumber != enc.signhome_idnumber
                    and enc.icclub_home in signing_clubs
                ):
                    enc.signhome_idnumber = res.signhome_idnumber
                    enc.signhome_ts = datetime.now(UTC)
                if (
                    res.signvisit_idnumber
                    and res.signvisit_idnumber != enc.signvisit_idnumber
                    and enc.icclub_visit in signing_clubs
                ):
                    enc.signvisit_idnumber = res.signvisit_idnumber
                    enc.signvisit_ts = datetime.now(UTC)
                calc_points(enc)
        await DbICSeries.update(
            {"division": res.division, "index": res.index},
            {"rounds": [r.model_dump() for r in s.rounds]},
        )
        await calc_standings(s)


async def anon_getICresults(division: str, index: int) -> ICSeries | None:
    """
    get the results of all runds of a series, returns None if nothing found
    """
    try:
        s = await DbICSeries.find_single(
            {"division": division, "index": index, "_model": ICSeries}
        )
        assert isinstance(s, ICSeries)
        for r in s.rounds:
            logger.info(f"Checking round {r.round} in {division}{index}")
            if not await isRoundOpen(r.round, s.division):
                r.encounters = []
        return s
    except RdNotFound:
        return None


def calc_points(enc: ICEncounter):
    """
    calculate the matchpoint and boardpoint for the encounter
    """
    enc.boardpoint2_home = 0
    enc.boardpoint2_visit = 0
    enc.matchpoint_home = 0
    enc.matchpoint_visit = 0
    allfilled = True
    forfeited = False
    for g in enc.games:
        result = (
            g.overruled
            if g.overruled and g.overruled != GAMERESULT.NOTOVERRULED
            else g.result
        )
        if result in [GAMERESULT.HOMEWIN, GAMERESULT.FORFEIT_VISIT]:
            enc.boardpoint2_home += 2
        if result in [GAMERESULT.VISITWIN, GAMERESULT.FORFEIT_HOME]:
            enc.boardpoint2_visit += 2
        if result in [GAMERESULT.DRAW, GAMERESULT.SPECIAL_5_0]:
            enc.boardpoint2_home += 1
        if result in [GAMERESULT.DRAW, GAMERESULT.SPECIAL_0_5]:
            enc.boardpoint2_visit += 1
        if result == GAMERESULT.FORFEIT_TEAM:
            forfeited = True
        if result == GAMERESULT.NOTPLAYED:
            allfilled = False
    if allfilled:
        enc.played = True
        if not forfeited:
            if enc.boardpoint2_home > enc.boardpoint2_visit:
                enc.matchpoint_home = 2
            if enc.boardpoint2_home == enc.boardpoint2_visit:
                enc.matchpoint_home = 1
                enc.matchpoint_visit = 1
            if enc.boardpoint2_home < enc.boardpoint2_visit:
                enc.matchpoint_visit = 2
    else:
        enc.played = False


async def anon_getICencounterdetails(
    division: int,
    index: str,
    round: int,
    icclub_home: int,
    icclub_visit: int,
    pairingnr_home: int,
    pairingnr_visit: int,
) -> list[ICGameDetails]:
    own = await to_series_round(division, round)
    if own is None or not await isRoundOpen(round):
        return []
    icserie = await DbICSeries.find_single(
        {
            "_model": ICSeries,
            "division": division,
            "index": index,
        }
    )
    assert isinstance(icserie, ICSeries)
    details = []
    for r in icserie.rounds:
        if r.round == own:
            for enc in r.encounters:
                if not enc.icclub_home or not enc.icclub_visit:
                    continue
                if (
                    enc.icclub_home == icclub_home
                    and enc.icclub_visit == icclub_visit
                    and enc.pairingnr_home == pairingnr_home
                    and enc.pairingnr_visit == pairingnr_visit
                ):
                    homeclub = await anon_getICclub(icclub_home)
                    assert homeclub and homeclub.players
                    homeplayers = {p.idnumber: p for p in homeclub.players}
                    visitclub = await anon_getICclub(icclub_visit)
                    assert visitclub and visitclub.players
                    visitplayers = {p.idnumber: p for p in visitclub.players}
                    for g in enc.games:
                        if not g.idnumber_home or not g.idnumber_visit:
                            continue
                        hpl = homeplayers[g.idnumber_home]
                        vpl = visitplayers[g.idnumber_visit]
                        details.append(
                            ICGameDetails(
                                idnumber_home=g.idnumber_home,
                                fullname_home=f"{hpl.last_name}, {hpl.first_name}",
                                rating_home=hpl.assignedrating,
                                idnumber_visit=g.idnumber_visit,
                                fullname_visit=f"{vpl.last_name}, {vpl.first_name}",
                                rating_visit=vpl.assignedrating,
                                result=g.result,
                                overruled=g.overruled,
                            )
                        )
    return details


async def calc_standings(series: ICSeriesDB) -> ICStandingsDB:
    """
    calculates and persists standings of a series
    """
    logger.info(f"recalculate standings {series.division}{series.index}")
    try:
        standings = await DbICStandings.find_single(
            {
                "division": series.division,
                "index": series.index,
                "_model": ICStandingsDB,
            }
        )
        assert isinstance(standings, ICStandingsDB)
    except RdNotFound:
        standings = ICStandingsDB(
            division=series.division,
            index=series.index,
            teams=[
                ICTeamStanding(
                    name=t.name,
                    idclub=t.idclub,
                    pairingnumber=t.pairingnumber,
                    matchpoints=0,
                    boardpoints=0,
                    games=[],
                )
                for t in series.teams
                if t.idclub
            ],
        )
        await DbICStandings.add(standings.model_dump(exclude_none=True))
    for r in series.rounds:
        for enc in r.encounters:
            if enc.icclub_home == 0 or enc.icclub_visit == 0:
                continue
            if not enc.played:
                continue

            team_home = next(
                (x for x in standings.teams if x.pairingnumber == enc.pairingnr_home),
                None,
            )
            team_visit = next(
                (x for x in standings.teams if x.pairingnumber == enc.pairingnr_visit),
                None,
            )
            if not team_home or not team_visit:
                continue
            game_home = next(
                (
                    x
                    for x in team_home.games
                    if x.pairingnumber_opp == team_visit.pairingnumber
                ),
                None,
            )
            if not game_home:
                game_home = ICTeamGame(
                    pairingnumber_opp=team_visit.pairingnumber, round=r.round
                )
                team_home.games.append(game_home)
            game_visit = next(
                (
                    x
                    for x in team_visit.games
                    if x.pairingnumber_opp == team_home.pairingnumber
                ),
                None,
            )
            if not game_visit:
                game_visit = ICTeamGame(
                    pairingnumber_opp=team_home.pairingnumber, round=r.round
                )
                team_visit.games.append(game_visit)
            game_home.matchpoints = enc.matchpoint_home
            game_home.boardpoints2 = enc.boardpoint2_home
            game_visit.matchpoints = enc.matchpoint_visit
            game_visit.boardpoints2 = enc.boardpoint2_visit
    for t in standings.teams:
        t.matchpoints = sum(g.matchpoints for g in t.games)
        t.boardpoints = sum(g.boardpoints2 for g in t.games) / 2
    standings.teams = sorted(
        standings.teams, key=lambda t: (-t.matchpoints, -t.boardpoints)
    )
    standings.dirtytime = None
    return await DbICStandings.update(
        {
            "division": series.division,
            "index": series.index,
        },
        standings.model_dump(),
        {"_model": ICStandingsDB},
    )  # type: ignore


async def anon_getICstandings(idclub: int) -> list[ICStandingsDB] | None:
    """
    get the Standings by club
    """
    options: dict[str, Any] = {"_model": ICStandingsDB}
    if idclub:
        options["teams.idclub"] = idclub
    docs: list[ICStandingsDB] = await DbICStandings.find_multiple(options)
    for ix, d in enumerate(docs):
        assert isinstance(d, ICStandingsDB)
        dirty = d.dirtytime.replace(tzinfo=UTC) if d.dirtytime else None
        if dirty and dirty < datetime.now(UTC) - timedelta(minutes=5):
            logger.info("recalc standings")
            series = await DbICSeries.find_single(
                {"division": d.division, "index": d.index, "_model": ICSeriesDB}
            )
            assert isinstance(series, ICSeriesDB)
            docs[ix] = await calc_standings(series)
    return docs


# Finished seasons only. The running season is not an archive: its series
# hold the planned line-ups of rounds that have not opened yet, and the
# archive endpoints are public and have no round-open check.
dbseasons = {
    "2324": DbICStandings2324,
    "2425": DbICStandings2425,
    "2526": DbICStandings2526,
}
dbseries = {
    "2324": DbICSeries2324,
    "2425": DbICSeries2425,
    "2526": DbICSeries2526,
}


def _archived(table: dict, season: str):
    if season not in table:
        raise RdNotFound(description="SeasonNotArchived")
    return table[season]


async def anon_getICstandingsArchive(season: str) -> list[ICStandingsDB] | None:
    """
    get the Standings by club
    """
    options = {
        "_model": ICStandingsDB,
        "_sort": [("division", pymongo.ASCENDING), ("index", pymongo.ASCENDING)],
    }
    dbseason = _archived(dbseasons, season)
    return await dbseason.find_multiple(options)


async def anon_getICresultsArchive(season: str, round: int) -> list[ICSeriesDB]:
    """
    get IC results from a season for a round
    """
    dbresult = _archived(dbseries, season)
    db = a_get_mongodb()
    coll = db[dbresult.COLLECTION]
    logger.info(f"coll {coll}")
    proj: dict = {i: 1 for i in ICSeries.model_fields}
    proj["rounds"] = {"$elemMatch": {"round": round}}
    logger.info(f"proj {proj}")
    series = []
    async for doc in coll.find(
        {}, proj, sort=[("division", pymongo.ASCENDING), ("index", pymongo.ASCENDING)]
    ):
        try:
            doc["id"] = str(doc["_id"])
            s = encode_model(ICSeriesDB, doc)
        except RdException:
            logger.error(f"encoding ICSeriesDB {doc}")
            continue
        series.append(s)
    return series


async def anon_getICencounterdetails_archive(
    season: str,
    round: int,
    division: int,
    index: str,
    icclub_home: int,
    icclub_visit: int,
    pairingnr_home: int,
    pairingnr_visit: int,
) -> list[ICGameDetails]:
    dbresult = _archived(dbseries, season)
    icserie = await dbresult.find_single(
        {
            "_model": ICSeries,
            "division": division,
            "index": index,
        }
    )
    details = []
    for r in icserie.rounds:
        if r.round == round:
            for enc in r.encounters:
                if not enc.icclub_home or not enc.icclub_visit:
                    continue
                if (
                    enc.icclub_home == icclub_home
                    and enc.icclub_visit == icclub_visit
                    and enc.pairingnr_home == pairingnr_home
                    and enc.pairingnr_visit == pairingnr_visit
                ):
                    homeclub = await anon_getICclub_archive(season, icclub_home)
                    assert homeclub
                    assert homeclub.players
                    homeplayers = {p.idnumber: p for p in homeclub.players}
                    visitclub = await anon_getICclub_archive(season, icclub_visit)
                    assert visitclub
                    assert visitclub.players
                    visitplayers = {p.idnumber: p for p in visitclub.players}
                    for g in enc.games:
                        if not g.idnumber_home or not g.idnumber_visit:
                            continue
                        hpl = homeplayers[g.idnumber_home]
                        vpl = visitplayers[g.idnumber_visit]
                        details.append(
                            ICGameDetails(
                                idnumber_home=g.idnumber_home,
                                fullname_home=f"{hpl.last_name}, {hpl.first_name}",
                                rating_home=hpl.assignedrating,
                                idnumber_visit=g.idnumber_visit,
                                fullname_visit=f"{vpl.last_name}, {vpl.first_name}",
                                rating_visit=vpl.assignedrating,
                                result=g.result,
                                overruled=g.overruled,
                            )
                        )
    return details


async def mgmt_register_teamforfeit(division: int, index: str, name: str) -> None:
    """
    register a team default
    don't do this for the last round or the standings won't be correct
    """
    logger.info("teamforfeit")
    series = await DbICSeries.find_single(
        {
            "division": division,
            "index": index,
            "_model": ICSeriesDB,
        }
    )
    assert isinstance(series, ICSeriesDB)
    logger.info(f"found series {series.division} {series.index}")
    for t in series.teams:
        if t.name == name:
            team = t
            break
    else:
        raise RdNotFound(description="TeamNotFound")
    team.teamforfeit = True
    for r in series.rounds:
        for enc in r.encounters:
            if team.pairingnumber in [enc.pairingnr_home, enc.pairingnr_visit]:
                if enc.games:
                    for g in enc.games:
                        g.overruled = GAMERESULT.FORFEIT_TEAM
                else:
                    enc.games = [
                        ICGame(overruled=GAMERESULT.FORFEIT_TEAM)
                        for ix in range(PLAYERSPERDIVISION[division])
                    ]
                calc_points(enc)
    await DbICSeries.update(
        {"_id": series.id},
        {
            "rounds": [r.model_dump() for r in series.rounds],
            "teams": [t.model_dump() for t in series.teams],
        },
    )
    logger.info("series updated")
    await calc_standings(series)
    logger.info("standings updated")


async def script_addteam_icseries(
    division: int, index: str, name: str, idclub: int, pairingnumber: int
):
    """
    Add a team to a division
    Does not take care of the titulars
    """
    from kbsb.interclubs.icclubs import ICClubDB, get_icclub, update_icclub

    logger.info(f"division: {division}, name: {name}")
    filter = {"division": division, "index": index or ""}
    series = await get_icseries2(filter)
    if not series:
        # create the series and fetch it
        id = await create_icseries(division=division, index=index)
        logger.info(f"id created series {id}")
        s = await get_icseries(id)
    else:
        s = series[0]
    for tm in s.teams:
        if tm.pairingnumber == pairingnumber:
            raise RdBadRequest(description="PairingnumberAlreadyAssigned")
    team = ICTeam(
        division=division,
        index=index,
        idclub=idclub,
        pairingnumber=pairingnumber,
        name=name,
    )
    s.teams.append(team)
    await update_icseries(division, index or "", ICSeriesUpdate(teams=s.teams))
    if idclub != 0:
        icclub = await get_icclub({"idclub": idclub})
        assert icclub and icclub.teams
        for t in icclub.teams:
            if t.name == name:
                break
        else:
            icclub.teams.append(team)
            await update_icclub(ICClubDB(idclub=idclub, teams=icclub.teams))


async def script_create_encounters():
    """
    create all encounters
    """
    icdata = await load_icdata()
    assert icdata and "rounds11" in icdata and "rounds9" in icdata
    ss = await get_icseries_all()
    for s in ss:
        rounds = []
        if s.rounds:
            continue
        logger.info(f"filling series {s.division} {s.index}")
        if s.division < 6:
            for r in range(11):  # adding all rounds
                encounters = []
                tm_indexed = {t.pairingnumber: t for t in s.teams}
                for home, visit in ptable12[r]:
                    enc = ICEncounter(
                        icclub_home=tm_indexed[home].idclub,
                        icclub_visit=tm_indexed[visit].idclub,
                        pairingnr_home=home,
                        pairingnr_visit=visit,
                    )
                    encounters.append(enc)
                rounds.append(
                    ICRound(
                        round=r + 1,
                        rdate=icdata["rounds11"][r + 1].isoformat()[0:10],
                        encounters=encounters,
                    )
                )
            await update_icseries(s.division, s.index, ICSeriesUpdate(rounds=rounds))
        else:  # dvision 6
            for r in range(9):  # adding all rounds
                encounters = []
                tm_indexed = {t.pairingnumber: t for t in s.teams}
                for home, visit in ptable10[r]:
                    enc = ICEncounter(
                        icclub_home=tm_indexed[home].idclub,
                        icclub_visit=tm_indexed[visit].idclub,
                        pairingnr_home=home,
                        pairingnr_visit=visit,
                    )
                    encounters.append(enc)
                rounds.append(
                    ICRound(
                        round=r + 1,
                        rdate=icdata["rounds9"][r + 1].isoformat()[0:10],
                        encounters=encounters,
                    )
                )
            await update_icseries(s.division, s.index, ICSeriesUpdate(rounds=rounds))
