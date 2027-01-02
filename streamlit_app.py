"""Display published squads and public scores without manager credentials."""
import html,json,shutil
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
import streamlit as st
import matchday
from scoreboard import stylesheet, scoreboard
from season import timestamp,START,END,review_status

st.set_page_config(page_title='Matchbook · FPL',page_icon='⚽',layout='wide',initial_sidebar_state='collapsed')
root=Path(__file__).parent/'reports'
esc=lambda v:html.escape(str(v))
central=ZoneInfo('America/Chicago')
HUMAN_NAME = 'skywalker_'
AGENT_NAME = 'Northstar Rovers'
def when(t):
    return timestamp(t).astimezone(central).strftime('%b %-d, %Y · %-I:%M %p %Z') if t else 'Not yet reported'
chips={'bboost':'Bench Boost','3xc':'Triple Captain','freehit':'Free Hit','wildcard':'Wildcard',None:'No chip'}
def squad_caption(team):
    chip=chips.get(team['chip'],team['chip'] or 'No chip')
    bank=team.get('bank')
    balance=f'£{bank/10:.1f}m in bank' if bank is not None else 'Bank pending'
    hit=team.get('hit')
    cost='Transfer cost pending'
    if hit is not None:
        cost=f'−{hit} transfer cost' if hit else 'No transfer cost'
    return f'{chip} · {balance} · {cost}'
def block(x): st.markdown(x,unsafe_allow_html=True)
def load():
    status=json.loads((root/'status.json').read_text())
    weeks={}
    for path in sorted(root.glob('gw*.json')):
        x=json.loads(path.read_text())
        if timestamp(x['plan']['deadline'])<=datetime.now(timezone.utc):
            weeks[x['plan']['gw']]=x
    return status,weeks

st.html(f'<style>{stylesheet()}</style>')
status,weeks=load()
# This checkout only. Streamlit Cloud follows the repository directly.
if (root.parent/'.git').exists() and shutil.which('gh') and (root.parent/'.local-dashboard').exists():
    from dashboard_sync import sync_reports
    status,weeks=sync_reports(load,status,weeks)
done={g:w for g,w in weeks.items() if 'human' in w and 'result' in w}
a=sum(w['result']['net'] for w in done.values())
h=sum(w['human']['net'] for w in done.values())

def draw(ids,players,cap,vice,result,labels):
    def person(i):
        p=players[i]
        role='person captain' if i==cap else 'person'
        badge='<span class="captain-badge" title="Captain" aria-label="Captain">C</span>' if i==cap else ''
        tag=' (V)' if i==vice else ''
        matches=labels.get(p['club'],[]) if labels else []
        fixture='<br>'.join(map(esc,matches)) or ('Blank' if labels else 'Fixture pending')
        raw=result['points'].get(i) if result else None
        factor=result['mult'][i] if result else 0
        if raw is not None:
            metric=f'{raw * (factor or 1)} pts'
            detail=f'{raw} × {factor}' if factor>1 else 'Not counted' if not factor else 'Points'
            if i in result.get('pending',[]): metric+=' *'
        elif result and i in result.get('pending',[]):
            metric=detail='Pending'
        else:
            metric=f"{p['pred']:.1f} xP" if 'pred' in p and (matches or not labels) else '—'
            detail='Forecast' if metric!='—' else 'No points yet'
        style='metric' if raw is not None and factor else 'metric muted'
        return (f'<div class="{role}">{badge}<span class="shirt">{esc(p["club"])}</span>'
                f'<div class="player-name">{esc(p["name"])}{tag}</div>'
                f'<div class="opponent">{fixture}</div><div class="{style}" title="{detail}">{metric}</div></div>')
    def row(lst):return '<div class="row">'+''.join(map(person,lst))+'</div>'
    block('<div class="pitch">'+''.join(row([i for i in ids[:11] if players[i]['pos']==pos]) for pos in ['GK','DEF','MID','FWD'])+
          '<div class="bench"><div class="eyebrow" style="margin-top:6px">Bench</div>'+row(ids[11:])+'</div></div>')


current=max(weeks,default=None)
livegw=current if current and current not in done and 'result' not in weeks[current] else None

@st.cache_data(ttl=40,show_spinner=False)
def live_data(gw,clubs):
    return matchday.fetch(gw,clubs)


def refresh(gw,week):
    players=week['plan']['players'] | week.get('lineup',{}).get('players',{})
    key=f'snapshot-{gw}'
    previous=st.session_state.get(key)
    if previous and previous['finished'] and not previous['pending']:
        age=(datetime.now(timezone.utc)-timestamp(previous['checked'])).total_seconds()
        if age<600:
            return previous,False
    try:
        snapshot=live_data(gw,{i:p['club'] for i,p in players.items()})
        if previous:
            for i in snapshot['pending']:
                if i in previous['points']:
                    snapshot['points'][i]=previous['points'][i]
        st.session_state[key]=snapshot
        return snapshot,False
    except matchday.FEED_ERRORS:
        return previous,True


@st.fragment(run_every=60 if livegw or status.get("upcoming") else None)
def dashboard():
    # A tab can remain open across a report release. Rebuild the whole page
    # when the public data changes, including the current week and totals.
    if status.get('snapshot'):
        try:
            changed = load() != (status, weeks)
        except (OSError, ValueError, KeyError):
            changed = False  # Keep the previous snapshot during deployment.
        if changed:
            st.rerun()
    snapshot,stale_feed=refresh(livegw,weeks[livegw]) if livegw else (None,False)
    agent=user=None
    if snapshot:
        week=weeks[livegw]
        agent=matchday.provisional(week['plan'],snapshot['points'],snapshot['pending'])
        if 'lineup' in week:
            user=matchday.provisional(week['lineup'],snapshot['points'],snapshot['pending'])
    include=user is not None and user['net'] is not None and agent['net'] is not None
    home=h+user['net'] if include else h
    away=a+agent['net'] if include else a
    nextgw=status.get('upcoming')
    checked=None
    rate=None
    if livegw:
        state='Delayed' if stale_feed else 'Checking' if snapshot['finished'] else 'Live'
        checked=timestamp(snapshot['checked']).astimezone(central) if snapshot else None
        rate='10 min' if snapshot and snapshot['finished'] and not snapshot['pending'] and not stale_feed else '60s'
    else:
        state='Final' if current in done else 'Pending' if current else 'Upcoming'
        checked=timestamp(status['checked']).astimezone(central) if status.get('checked') else None
    block(scoreboard(gw=current or START,state=state,checked=checked,refresh=rate,
                     names=(HUMAN_NAME,AGENT_NAME),totals=(home,away),start=START,
                     include_live=include,has_results=bool(done)))
    if livegw:
        if stale_feed:
            st.warning('Live feed unavailable. '+('Showing the last successful update.' if snapshot else 'Showing saved reports only.')+' Retrying automatically.')
        elif snapshot['pending']:
            st.warning('Some player scores are delayed. An asterisk marks the last known points. Totals wait for any missing starters or counting substitutes.')
    if current:
        st.header(f'Current Gameweek (GW{current})',anchor=False)
        w=weeks[current]
        p=w['plan']
        r=w.get('result')
        u=w.get('human')
        labels=snapshot['labels'] if snapshot else matchday.opponents(w.get('fixtures',[]))
        def title(name,result):
            return name+(f" · {result['net']} pts" if result and result['net'] is not None else '')
        l,rhs=st.columns(2)
        with l:
            lineup=u or w.get('lineup')
            human_score=u or user
            st.subheader(title(HUMAN_NAME,human_score))
            if lineup:
                st.caption(squad_caption(lineup))
                draw(lineup['ids'],lineup['players'],lineup['cap'],lineup['vice'],human_score,labels)
            else:st.info('Waiting for your published lineup. No private team access is used.')
        with rhs:
            agent_score=r or agent
            st.subheader(title(AGENT_NAME,agent_score))
            st.caption(squad_caption(p))
            draw(p['xi']+p['bench'],p['players'],p['cap'],p['vice'],agent_score,labels)
        if r and u:
            diff=r['net']-u['net']
            st.subheader('Draw' if not diff else f'{AGENT_NAME if diff>0 else HUMAN_NAME} won by {abs(diff)}')
            for x,y in r['swaps']:st.write(f"Auto-sub · {p['players'][y]['name']} replaced {p['players'][x]['name']}")
    if status.get('scoring'): st.warning(status['scoring'])

    st.header(f'Gameweek Coming Up (GW{nextgw})' if nextgw else 'Season Summary',anchor=False)
    left,right=st.columns([1,1])
    with left:
        t=when(status.get('deadline')) if nextgw else 'Season complete'
        sub='Selections stay private until the deadline.' if nextgw else 'All deadlines have passed.'
        block(f'<div class="panel"><div class="small">{"GW"+str(nextgw)+" deadline" if nextgw else "Competition"}</div><div class="mainval">{t}</div><div class="detail">{sub}</div></div>')
    with right:
        last=status.get('checked')
        label,slot=review_status(status,datetime.now(timezone.utc))
        detail=f'{"Last published check" if status.get("snapshot") else "Last check"} · {when(last)}'
        if slot:
            target='Check due' if label=='Check overdue' else 'Next target'
            detail+=f'<br>{target} · {when(slot.isoformat())}'
        block(f'<div class="panel"><div class="small">Cloud manager</div><div class="mainval">{label}</div><div class="detail">{detail}</div></div>')
    if not weeks:
        block('<div class="panel"><div class="flex"><div class="small">Season timeline</div><span class="pill">'+str(END-START+1)+' gameweeks</span></div><div class="trail">'+''.join(f'<div class="round" style="{"color:white;background:#146752" if g==nextgw else ""}">{g}</div>' for g in range(START,END+1))+'</div><div class="detail">'+esc(status['message'])+'</div></div>')
        st.subheader('Opening round')
        st.write(f'{AGENT_NAME} start with £100.0m for 15 players. Both competition totals start at zero. Your earlier FPL points stay outside this comparison.')
        st.markdown(f'**At the deadline**  ·  The next cloud update reveals the picks and forecast for {AGENT_NAME}. Your squad appears when its public lineup is available.\n\n**After scoring closes**  ·  Both squads, net scores, transfer costs and the updated totals appear here.')
        st.link_button('View Fantasy Premier League ↗','https://fantasy.premierleague.com/')


dashboard()
