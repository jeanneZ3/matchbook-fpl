"""Display only. Live scores never update reports, picks or finalized standings."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from requests import RequestException
from season import check, timestamp
from live_feed import analyzer

FEED_ERRORS = (RequestException, KeyError, ValueError, IndexError, TypeError)


def opponents(pairs):
    labels = defaultdict(list)
    for home, away in pairs:
        labels[home].append(f'{away} (H)')
        labels[away].append(f'{home} (A)')
    return dict(labels)


def history_points(call, gw, i, matches):
    # The leaderboard is capped. Missing players can have negative points.
    player = call('player', player_id=int(i))
    check(str(player['player']['id']) == i, 'wrong player')
    rows = [r for r in player['recent_history'] if r['gameweek'] == gw]
    check(Counter((r['opponent'], r['was_home']) for r in rows) == Counter(matches),
          'player history pending')
    return sum(int(r['total_points']) for r in rows)


def read_points(call, gw, clubs):
    schedule = call('fixtures', gameweek=gw)
    games = schedule['fixtures']
    check(games and len(games) == schedule['count'], 'incomplete fixture list')
    started = defaultdict(list)
    scores = []
    for game in games:
        check(game['gameweek'] == gw, 'wrong fixture week')
        home, away = game['home_short'], game['away_short']
        if game['kickoff']:
            kickoff = timestamp(game['kickoff'])
            check((2026, 8) <= (kickoff.year, kickoff.month) <= (2027, 6), 'wrong season')
        if game['home_score'] is None and not game['finished']:
            continue
        started[home].append((away, True))
        started[away].append((home, False))
        scores.append(f"{home} {game['home_score']}–{game['away_score']} {away}")
    labels = opponents((f['home_short'], f['away_short']) for f in games)
    points, pending = {}, []
    if started:
        data = call('live', gameweek=gw, top_n=100)
        check(data['gameweek'] == gw, 'wrong points week')
        ranked = {str(p['id']): p for p in data['top_performers']}
        for i, club in clubs.items():
            if club not in started:
                continue
            try:
                points[i] = (int(ranked[i]['total_points']) if i in ranked else
                             history_points(call, gw, i, started[club]))
            except FEED_ERRORS:
                pending.append(i)
    return dict(labels=labels, points=points, scores=scores, pending=pending,
                checked=datetime.now(timezone.utc).isoformat(),
                finished=all(g['finished'] for g in games))


def fetch(gw, clubs):
    with analyzer(timeout=8) as call:
        return read_points(call, gw, clubs)


def provisional(team, points, pending=()):
    """Score the locked XI until FPL settles substitutions and captain changes."""
    ids = team.get('ids') or team['xi'] + team['bench']
    mult = {i: int(j < 11 or team['chip'] == 'bboost') for j, i in enumerate(ids)}
    mult[team['cap']] = 3 if team['chip'] == '3xc' else 2
    gross = sum(points.get(i, 0) * mult[i] for i in ids)
    hit = team.get('hit')
    incomplete = any(mult.get(i) and i not in points for i in pending)
    return dict(points=points, mult=mult, gross=None if incomplete else gross, pending=pending,
                net=None if incomplete or hit is None else gross-hit)
