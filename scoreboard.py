"""Compact head-to-head summary. Weekly scores belong with the squads."""
from base64 import b64encode
from html import escape
from pathlib import Path

STYLESHEET = Path(__file__).with_name('matchbook.css')


def stylesheet():
    """Bundle artwork and fonts once, independent of the hosting proxy's static routes."""
    css = STYLESHEET.read_text()
    for name, mime in (
        ('barlow-condensed.woff2', 'font/woff2'),
        ('barlow-medium.woff2', 'font/woff2'),
        ('plex-mono.woff2', 'font/woff2'),
        ('matchbook.svg', 'image/svg+xml'),
        ('havertz-haaland.png', 'image/png'),
    ):
        asset = STYLESHEET.parent / 'static' / name
        data = b64encode(asset.read_bytes()).decode('ascii')
        css = css.replace(f'/app/static/{name}', f'data:{mime};base64,{data}')
    return css


def scoreboard(*, gw, state, checked, refresh, names, totals, start, include_live, has_results):
    """Show competition totals and make the scope of provisional points explicit."""
    human, agent = map(escape, names)
    home, away = totals
    delta = abs(home - away)
    if not (include_live or has_results):
        outcome = 'Awaiting scores'
    elif not delta:
        outcome = 'Level on points'
    else:
        lead = f'{human} leads' if home > away else f'{agent} lead'
        outcome = f'{lead} by {delta} {"pt" if delta == 1 else "pts"}'

    def side(name, points):
        score = points if include_live or has_results else '—'
        return (f'<div class="side"><div class="name">{name}</div>'
                f'<div class="score">{score}</div></div>')

    phase = f'GW{gw} · {escape(state)}'
    time = checked.strftime('%H:%M:%S %Z') if checked else ''
    tip = checked.strftime('Last check · %b %-d, %Y · %H:%M:%S %Z') if checked else phase
    if refresh:
        tip += f' · Refreshes every {refresh}'
    scope = f'Net points since GW{start}'
    if refresh and not include_live:
        scope = 'Final scores only' if has_results else f'GW{gw}'
    digits = max(len(str(n)) for n in totals)
    scale = 'small-score' if digits >= 4 else 'compact' if digits == 3 else 'regular'
    return (
        '<div class="duel">'
        '<div class="masthead">'
        '<div class="brand">'
        '<div class="wordmark" role="img" aria-label="Matchbook"></div>'
        '<div class="footballers" role="img" aria-label="Kai Havertz and Erling Haaland" '
        'title="Kai Havertz · Erling Haaland"></div></div>'
        f'<div class="status" title="{tip}">'
        f'<span class="phase{" live" if state == "Live" else ""}">{phase}</span>'
        f'<span class="checked">{time}</span></div></div>'
        f'<div class="totals {scale}">{side(human, home)}'
        f'<div class="separator" aria-hidden="true">:</div>{side(agent, away)}</div>'
        f'<div class="summary"><span>{scope}</span><strong>{outcome}</strong></div>'
        '</div>'
    )
