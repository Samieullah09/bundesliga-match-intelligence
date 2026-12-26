from html import escape

import streamlit as st


def crest(url, size=90):
    """Club badge image, or a football emoji if the badge is missing."""
    if isinstance(url, str) and url:
        return (f'<img src="{escape(url)}" style="height:{size}px;max-width:{size}px;object-fit:contain;'
                f'filter:drop-shadow(0 6px 10px rgba(0,0,0,.5))">')
    return f'<div style="font-size:{size // 2}px">⚽</div>'


def hero(title, subtitle, chips=()):
    """Big banner shown over the stadium."""
    chip_html = "".join(f'<span class="chip">{escape(c)}</span>' for c in chips)
    st.markdown('<div class="hero"><div class="hero-tag">AI POWERED FOOTBALL ANALYTICS</div>'
                f'<div class="hero-title">{title}</div><div class="hero-sub">{subtitle}</div>'
                f'<div>{chip_html}</div></div>', unsafe_allow_html=True)


def panel(title, body, sub=""):
    """Glass card with a title."""
    sub_html = f'<div class="panel-sub">{sub}</div>' if sub else ""
    st.markdown(f'<div class="panel"><div class="panel-title">{title}</div>{sub_html}{body}</div>',
                unsafe_allow_html=True)


def tiles(items):
    """Grid of small stat tiles. items = (icon, label, value, note)."""
    cells = "".join(
        f'<div class="tile"><div class="t-label">{i} {escape(label)}</div>'
        f'<div class="t-value">{value}</div><div class="t-note">{escape(note)}</div></div>'
        for i, label, value, note in items)
    return f'<div class="tiles">{cells}</div>'


def scorer_card(player, goals, note):
    """Highlight card for the top scorer."""
    return ('<div class="scorer"><div class="s-tag">TOP SCORER</div>'
            f'<div class="s-name">{escape(player)}</div>'
            f'<div class="s-goals">{goals}<span> goals</span></div>'
            f'<div class="s-note">{escape(note)}</div></div>')


def bar_row(icon, name, share, colour):
    """Badge, team name, coloured bar and percentage. share is between 0 and 1."""
    return (f'<div class="row">{crest(icon, 28)}<div class="name">{escape(name)}</div>'
            f'<div class="bar"><div class="fill" style="width:{share * 100:.1f}%;background:{colour}"></div></div>'
            f'<div class="pct">{share:.0%}</div></div>')


def list_row(icon, name, meta):
    """Badge, team name and a short text on the right."""
    return (f'<div class="row">{crest(icon, 28)}<div class="name">{escape(name)}</div>'
            f'<div class="meta">{escape(meta)}</div></div>')


def match_card(home, away, home_icon, away_icon, home_goals, away_goals, note):
    """Two badges with the final score between them."""
    return ('<div class="mcard"><div class="mteams">'
            f'<div>{crest(home_icon, 64)}<div class="mname">{escape(home)}</div></div>'
            f'<div class="mscore">{home_goals} - {away_goals}</div>'
            f'<div>{crest(away_icon, 64)}<div class="mname">{escape(away)}</div></div>'
            f'</div><div class="mnote">{escape(note)}</div></div>')


def table_rows(rows):
    """Mini league table. rows = (position, icon, team, goal difference, points)."""
    head = ('<div class="trow thead"><div>#</div><div></div><div>Team</div>'
            '<div class="tgd">GD</div><div class="tgd">Pts</div></div>')
    body = "".join(
        f'<div class="trow"><div class="pos">{int(pos)}</div>{crest(icon, 24)}'
        f'<div>{escape(team)}</div><div class="tgd">{int(gd):+d}</div>'
        f'<div class="tpts">{int(pts)}</div></div>' for pos, icon, team, gd, pts in rows)
    return head + body


def bar_part(share, colour):
    """One coloured part of the probability bar."""
    return (f'<div style="width:{share * 100:.1f}%;background:{colour};display:flex;'
            f'align-items:center;justify-content:center">{share:.0%}</div>')


def scoreboard(home, away, home_icon, away_icon, p_home, p_draw, p_away):
    """Two badges, VS, and a green / grey / blue probability bar."""
    html = (
        '<div class="card" style="text-align:center">'
        '<div style="display:flex;align-items:center;justify-content:space-around;gap:12px">'
        f'<div>{crest(home_icon)}<h3>{escape(home)}</h3></div>'
        '<div style="font-family:Orbitron,sans-serif;font-size:2.4rem;font-weight:900;color:#FBBF24;'
        'text-shadow:0 0 18px rgba(251,191,36,.8)">VS</div>'
        f'<div>{crest(away_icon)}<h3>{escape(away)}</h3></div>'
        '</div>'
        '<div style="display:flex;height:38px;border-radius:19px;overflow:hidden;margin-top:14px;'
        'font-weight:700;color:#06121f">'
        + bar_part(p_home, "#00E5A0") + bar_part(p_draw, "#94A3B8") + bar_part(p_away, "#38BDF8")
        + '</div>'
        '<div style="display:flex;justify-content:space-between;color:#AEB8D8;'
        'font-size:.85rem;margin-top:6px">'
        '<span>Home win</span><span>Draw</span><span>Away win</span></div>'
        '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def form_pills(results):
    """W / D / L circles, oldest result first."""
    colours = {"W": "#00E5A0", "D": "#FBBF24", "L": "#FB7185"}
    pills = "".join(
        f'<span style="display:inline-block;width:38px;height:38px;line-height:38px;margin:4px;'
        f'border-radius:50%;text-align:center;font-weight:800;color:#06121f;background:{colours[r]};'
        f'box-shadow:0 0 14px {colours[r]}">{r}</span>' for r in results)
    return f'<div>{pills}</div>'
# END OF FILE