"""The country page, rendered from the content YAML behind the approval gate.

The current position leads, then where it sits among the other countries, the
evidence, the votes, the lists it is on, a timeline and its military policy.
Earlier positions and longer evidence lists are folded. The script only adds
tooltips, so the page stands without it.

Data flows one way: build_site imports this module and passes plain data; this
module imports only `config` and reimplements the two tiny helpers it needs, so
there is no circular import.
"""
import html as _html
import json
from datetime import date as _date

from config import config

POS = config.PALETTE["positions"]

# Position families as lateral shelves, ordered by how much binding law each
# seeks (never a ranking of the states; the axis is the instrument sought).
FAMILY_ORDER = ["LBI-BAN", "LBI-OPEN", "REG-SOFT", "CCW-ONLY", "OPPOSE"]

# Full-hue marks carry white initials; ochre needs a deeper shade to reach
# 4.5:1 (#A9741F gives 4.03, #8F6119 gives 5.4).
MARK_HUE_OVERRIDE = {"REG-SOFT": ";--markhue:#8F6119"}

# ISO 3166-1 alpha-2 for the marks' two-letter labels. Truncating alpha-3
# misleads: UKR would read "UK" beside the United Kingdom's mark.
ALPHA2 = {
    "ARE": "AE", "ARG": "AR", "AUS": "AU", "AUT": "AT", "BDI": "BI", "BLR": "BY", "BRA": "BR",
    "CAN": "CA", "CHN": "CN", "CRI": "CR", "CZE": "CZ", "DEU": "DE", "DNK": "DK",
    "ECU": "EC", "EST": "EE", "FJI": "FJ", "FIN": "FI", "FRA": "FR", "GBR": "GB", "GTM": "GT",
    "IND": "IN", "IRN": "IR", "ISL": "IS", "ISR": "IL", "JPN": "JP", "KAZ": "KZ", "KOR": "KR",
    "LTU": "LT", "LVA": "LV", "MDG": "MG", "MLI": "ML", "NER": "NE", "NGA": "NG", "NIC": "NI", "NLD": "NL",
    "NOR": "NO", "PAN": "PA", "PHL": "PH", "POL": "PL", "PRK": "KP", "ROU": "RO", "RUS": "RU", "SAU": "SA",
    "SLE": "SL", "SLV": "SV", "SWE": "SE", "TUR": "TR", "UKR": "UA", "URY": "UY",
    "USA": "US",
}
# Every other member state takes its ISO alpha-2 code from the Natural
# Earth label points the world map already uses (unique by test).
ALPHA2.update({k: v["a2"] for k, v in json.loads(
    (config.REPO_ROOT / "data" / "source" / "ne_labels.json").read_text(encoding="utf-8")
)["states"].items() if k not in ALPHA2})


def esc(v):
    return _html.escape("" if v is None else str(v), quote=True)


def _approved(entry):
    return isinstance(entry, dict) and entry.get("approved") is True


def _shows(entry, preview):
    return preview or _approved(entry)


def iso(v):
    return "" if v is None else str(v)


_MONTHS = ["", "January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"]


def fmt_evidence_date(e):
    """Render an evidence date honouring optional date_precision, so an
    unestablished day never renders as a fact. Values: 'day' (default) keeps
    the ISO date; 'month' renders 'November 2024'; 'year' renders '2024'.
    A malformed date falls back to the raw string unchanged."""
    raw = iso(e.get("date"))
    prec = e.get("date_precision", "day")
    if prec == "day" or not raw:
        return raw
    parts = raw.split("-")
    try:
        if prec == "month" and len(parts) >= 2:
            return f"{_MONTHS[int(parts[1])]} {parts[0]}"
        if prec == "year" and parts:
            return parts[0]
    except (ValueError, IndexError):
        return raw
    return raw


# ---------------------------------------------------------------------------
# Where the position sits among the other countries
# ---------------------------------------------------------------------------

def _mark(c, me=False):
    # The two letters are only the mark; its name, on hover, focus and tap and
    # for a screen reader, is the country, its position and how sure that is.
    # The spoken name holds the two letters too, so speech input can use them.
    sure = config.CONFIDENCE_PLAIN[c["confidence"]]
    said = f"{config.POSITION_PLAIN[c['code']]}, {sure}"
    code2 = esc(ALPHA2.get(c["iso3"], c["iso3"][:2]))
    if me:
        return (f'<p class="pmark-me"><span class="pmark me" aria-hidden="true">{code2}</span> '
                f'{esc(c["name"])}</p>')
    return (f'<a class="pmark" href="{esc(c["iso3"])}.html" aria-label="{esc(c["name"])} ({code2}): {esc(said)}" '
            f'data-tip="{esc(c["name"])}: {esc(said)}">{code2}</a>')


def spectrum(coded, self_iso):
    """One column per position, ordered by how much binding law it seeks. The
    page's own country leads its column, named; every other mark is a link."""
    columns = []
    for fam in FAMILY_ORDER:
        members = sorted((c for c in coded if c["code"] == fam), key=lambda c: c["name"])
        me = "".join(_mark(c, me=True) for c in members if c["iso3"] == self_iso)
        others = "".join(_mark(c) for c in members if c["iso3"] != self_iso)
        columns.append(
            f'<div class="fam" style="--famhue:{POS[fam]}{MARK_HUE_OVERRIDE.get(fam, "")}">'
            f'<p class="fam-h">{esc(config.POSITION_PLAIN[fam])}</p>{me}'
            + (f'<div class="pmarks">{others}</div>' if others else "")
            + ("" if members else '<p class="quiet">No country here yet</p>') + "</div>")
    return (
        '<div class="spectrum"><a class="skip" href="#evidence">Skip the country squares</a>'
        '<div class="spec-ax quiet"><span>Seeks the most binding law</span>'
        '<span>Seeks no new law</span></div>'
        f'<div class="fams">{"".join(columns)}</div></div>'
    )


# ---------------------------------------------------------------------------
# Votes: one square per member state, exactly 193 per grid
# ---------------------------------------------------------------------------

VOTE_LABEL = {"Y": "Yes", "N": "No", "A": "Abstained", "X": "Did not vote"}
VOTE_ON = {"Y": "voted Yes on", "N": "voted No on", "A": "abstained on",
           "X": "did not vote on"}


def named_vote(p, iso3):
    """N or A when the press release names the country; None when it does not.
    None is never a vote: the country may have voted Yes or not voted."""
    return next((v for v, states in p["named_votes"].items() if iso3 in states), None)


def long_date(d):
    y, m, day = iso(d).split("-")
    return f"{int(day)} {_MONTHS[int(m)]} {y}"


def pending_anchor(p):
    return "res-" + p["key"].replace("/", "-")


NOT_ON_RECORD = "not on this site's record yet"


def later_votes(iso3, pending, preview):
    """A resolution whose full roll call is not on record yet. A country the
    press release names shows its vote; every other country is told plainly
    that its vote is not on record, never that it did not vote or voted Yes."""
    out = []
    for p in pending:
        if not _shows(p, preview):
            continue
        t = p["tally"]
        v = named_vote(p, iso3)
        said = ("" if v else
                "This site does not have this country's vote on this resolution yet. The UN press "
                "release names only the countries that voted No or abstained, so it does not "
                "settle how this country voted. ")
        out.append(
            f'<div class="later-vote"><h3>{iso(p["adopted"])[:4]}: '
            f'{VOTE_LABEL[v] if v else NOT_ON_RECORD}</h3>'
            f'<p class="quiet"><a href="{esc(p["text_url"])}">Resolution {esc(p["symbol"])}</a>, '
            f'{esc(iso(p["adopted"]))}</p>'
            f'<p>{said}The count was {t["yes"]} Yes, {t["no"]} No and {t["abstain"]} abstained, from '
            f'<a href="{esc(p["named_votes_source"])}">UN press release {esc(p["named_votes_symbol"])}</a>. '
            f'<a href="../votes.html#{esc(pending_anchor(p))}">See the votes known so far</a></p></div>')
    return "".join(out)


def vote_grids(name, entry, votes):
    grids = []
    for key in config.LAWS_RESOLUTIONS:
        res = votes["resolutions"][key]
        n = {v: sum(1 for e in votes["states"].values() if e["votes"][key] == v) for v in "YNAX"}
        assert sum(n.values()) == 193, f"vote grid {key} has {sum(n.values())} squares, not 193"
        own = entry["votes"][key]
        cells = "".join(
            f'<i class="cell {v.lower()}{" me" if v == own and i == 0 else ""}"></i>'
            for v in "YNAX" for i in range(n[v]))
        label = ", ".join(f"{n[v]} {VOTE_LABEL[v]}" for v in "YNAX")
        grids.append(
            f'<div class="vote"><h3>{esc(res["date"][:4])}: {VOTE_LABEL[own]}</h3>'
            f'<p class="quiet"><a href="{esc(res["undl_link"])}">Resolution {esc(res["symbol"])}</a>, '
            f'{esc(res["date"])}</p>'
            f'<div class="grid" role="img" aria-label="{esc(label)}">{cells}</div>'
            f'<p class="quiet">{n["Y"]} of 193 countries voted Yes</p></div>')
    key = "".join(f'<span><i class="cell {v.lower()}"></i>{VOTE_LABEL[v]}</span>' for v in "YNAX")
    return (f'<div class="votes">{"".join(grids)}</div>'
            f'<p class="key">{key}<span><i class="cell me"></i>{esc(name)}</span></p>')


# ---------------------------------------------------------------------------
# Lists: pledges, and resolutions, papers and statements
# ---------------------------------------------------------------------------

def _listed(name, date, src):
    link = f'<a href="{esc(src)}">{esc(name)}</a>' if src else esc(name)
    return f'<li>{link} <span class="quiet">{esc(date)}</span></li>'


def _role(rec, iso3):
    """How a country is on a list: "" as a party, a note as an observer that
    associated itself with the text, None when it is not on it."""
    if iso3 in (rec.get("members") or []):
        return ""
    return ", joined as an observer" if iso3 in (rec.get("associates") or []) else None


def signing(iso3, endorsements, sponsorships, preview=False):
    endorsements = [i for i in endorsements if _shows(i, preview)]
    sponsorships = [r for r in sponsorships if _shows(r, preview)]
    on, off = [], []
    for inst in endorsements:
        rows = {r.get("iso3"): r for r in (inst.get("states") or []) if isinstance(r, dict)}
        if (rows.get(iso3) or {}).get("status") == "endorsed":
            on.append(_listed(inst.get("name", ""), iso(inst.get("date")), inst.get("list_source_url")))
        elif rows:
            off.append(f'<li>{esc(inst.get("name", ""))} <span class="quiet">Not on the list</span></li>')
        else:
            off.append(f'<li>{esc(inst.get("name", ""))} '
                       '<span class="quiet">This site has not found an official list of names</span></li>')
    joined = [_listed(r.get("name", ""), iso(r.get("date")) + role, r.get("url"))
              for r in sponsorships for role in [_role(r, iso3)] if role is not None]
    if not joined:
        joined = ['<li class="quiet">None on this site\'s record yet</li>']
    return (
        '<div class="lists"><div><h3>Pledges on military AI</h3>'
        f'<ul class="rows">{"".join(on + off)}</ul></div>'
        '<div><h3>Resolutions co-sponsored, joint papers and statements</h3>'
        f'<ul class="rows">{"".join(joined)}</ul></div></div>'
    )


# ---------------------------------------------------------------------------
# Timeline: every dated act, one lane per kind
# ---------------------------------------------------------------------------

CAD_START = _date(2013, 1, 1)
CAD_END = _date(2027, 1, 1)  # after UPDATED_THROUGH, so no mark is drawn at a false date
LANES = ("Papers and statements", "Pledges", "Joint documents", "Votes")


def _xp(d):
    span = (CAD_END - CAD_START).days
    return max(0.0, min(100.0, (d - CAD_START).days / span * 100))


# The narrowest track, in pixels, in each of the page's three layouts: wide,
# medium and phone. Marks that would touch at that width are piled up.
TRACK_WIDTHS = {"a": 830, "b": 520, "c": 264}
MARK_PX = 24.5  # a mark's click size, and a little for rounding


def _levels(places, width):
    """The level of each mark, given their places in percent from left to
    right: the lowest level where it clears the mark before it. Only the
    height changes, so every mark stays at its true date."""
    ends, out = [], []
    for x in places:
        px = x / 100 * width
        level = next((i for i, end in enumerate(ends) if px - end >= MARK_PX), len(ends))
        ends[level:level + 1] = [px]
        out.append(level)
    return out


def _track(acts):
    places = [round(_xp(d), 2) for d, _, _ in acts]
    levels = {k: _levels(places, w) for k, w in TRACK_WIDTHS.items()}

    def style(values):
        return "".join(f";--{k}:{v}" for k, v in values.items() if v)

    marks = "".join(
        f'<a class="tmark" href="{esc(src or "#")}" '
        f'style="left:{x:.2f}%{style({k: v[i] for k, v in levels.items()})}" '
        f'aria-label="{esc(info)}" data-tip="{esc(info)}"></a>'
        for i, (x, (_, info, src)) in enumerate(zip(places, acts)))
    tall = style({f"most-{k}": max(v, default=0) for k, v in levels.items()})[1:]
    return f'<div class="track"{f" style={chr(34)}{tall}{chr(34)}" if tall else ""}>{marks}</div>'


def _pdate(s):
    try:
        y, m, dd = str(s)[:10].split("-")
        return _date(int(y), int(m), int(dd))
    except Exception:
        return None


def timeline(iso3, name, entry, votes, cs, endorsements, sponsorships, preview,
             pending=()):
    """Every dated act on record as a square in its lane, linked to its
    source. Countries with few acts show few marks."""
    lanes = [[], [], [], []]
    res = votes["resolutions"]
    for key in config.LAWS_RESOLUTIONS:
        v = entry["votes"][key]
        if v != "X":
            lanes[3].append((_pdate(res[key]["date"]),
                             f"{name} {VOTE_ON[v]} resolution {res[key]['symbol']}, {res[key]['date']}",
                             res[key]["undl_link"]))
    for p in pending:
        v = named_vote(p, iso3)
        if v and _shows(p, preview):
            lanes[3].append((_pdate(p["adopted"]),
                             f"{name} {VOTE_ON[v]} resolution {p['symbol']}, {iso(p['adopted'])}",
                             p["named_votes_source"]))
    for inst in endorsements:
        rows = {r.get("iso3"): r for r in (inst.get("states") or []) if isinstance(r, dict)}
        if _shows(inst, preview) and (rows.get(iso3) or {}).get("status") == "endorsed":
            lanes[1].append((_pdate(inst.get("date")),
                             f"{name} endorsed the {inst.get('name', '')}, {iso(inst.get('date'))}",
                             inst.get("list_source_url")))
    for rec in sponsorships:
        role = _role(rec, iso3)
        if _shows(rec, preview) and role is not None:
            lanes[2].append((_pdate(rec.get("date")),
                             f"{name} is on this list: {rec.get('name', '')}, {iso(rec.get('date'))}{role}",
                             rec.get("url")))
    seen = set()
    for coding in cs.get("position_codings", []):
        if not _shows(coding, preview):
            continue
        for e in coding.get("evidence") or []:
            key = (str(e.get("date")), e.get("source"))
            if key not in seen:
                seen.add(key)
                lanes[0].append((_pdate(e.get("date")),
                                 f"{e.get('claim') or e.get('description') or ''} "
                                 f"({fmt_evidence_date(e)})".strip(), e.get("url")))
    if not any(lanes):
        return ""
    rows = []
    for label, acts in zip(LANES, lanes):
        track = _track(sorted((a for a in acts if a[0]), key=lambda a: a[0]))
        rows.append(f'<div class="lane"><span>{label}</span>{track}</div>')
    years = "".join(f'<span style="left:{_xp(_date(y, 1, 1)):.2f}%">{y}</span>'
                    for y in range(2014, 2027, 4))
    return (f'<div class="timeline">{"".join(rows)}'
            f'<div class="lane" aria-hidden="true"><span></span><div class="years">{years}</div></div></div>')


# ---------------------------------------------------------------------------
# Military policy
# ---------------------------------------------------------------------------

def _draft(entry, preview):
    return ' <span class="draft-chip">DRAFT</span>' if preview and not _approved(entry) else ""


def by_government(cs, eras, preview):
    """Each published policy under the government that was in office on its
    date. Context only: it says nothing about why a policy changed."""
    dated = sorted((min(iso(e["date"]) for e in p["evidence"]), p["title"])
                   for p in (cs.get("doctrine") or {}).get("entries") or []
                   if _shows(p, preview) and p.get("evidence"))
    rows = []
    for era in eras:
        start, end = iso(era["start"]), iso(era["end"]) if era.get("end") else ""
        span = f"{start[:4]} to {end[:4]}" if end else f"since {start[:4]}"
        held = "".join(f'<span class="quiet">{esc(d)}, {esc(title)}</span>'
                       for d, title in dated if start <= d and (not end or d < end))
        rows.append(f'<li>{esc(era["label"])}, {span}{held}</li>')
    return more("Show the policies by administration", "Hide the policies by administration",
                "<p>The administrations are for context only. One with nothing under it means that this "
                "site lists no policy dated to it, not that it had none.</p>"
                f'<ul class="rows">{"".join(rows)}</ul>') if rows and dated else ""


def doctrine(cs, sources, preview, updated_through, eras=()):
    d = cs.get("doctrine")
    if not (d and _shows(d, preview)):
        return f'<p>Military policy not yet reviewed by this site, as of {esc(updated_through)}.</p>'
    if d.get("status") == "no_policy_identified":
        phrase = config.DOCTRINE_ABSENCE_PHRASE.format(as_of=iso(d.get("as_of")))
        return (f'<p>{esc(phrase[0].upper() + phrase[1:])}. This is not a finding that there is no policy.</p>'
                f'{_para(d.get("search_note"))}')
    parts = []
    for entry in d.get("entries") or []:
        if not _shows(entry, preview):
            continue
        title = esc(entry.get("title", ""))
        if entry.get("url"):
            title = f'<a href="{esc(entry["url"])}">{title}</a>'
        archived = (f'<p class="quiet"><a href="{esc(entry["archived"])}">Archived copy</a></p>'
                    if entry.get("archived") else "")
        parts.append(f'<h3>{title}{_draft(entry, preview)}</h3>{archived}'
                     f'{_para(entry.get("note"))}{evidence_list(entry.get("evidence") or [], sources)}')
    for n in d.get("context") or []:
        if n.get("note") and _shows(n, preview):
            parts.append(_para(n["note"]))
    if not parts:
        return doctrine({}, sources, preview, updated_through)
    return "".join(parts) + by_government(cs, eras, preview)


# ---------------------------------------------------------------------------
# Evidence and positions
# ---------------------------------------------------------------------------

LANGUAGES = {"ar": "Arabic", "es": "Spanish", "fr": "French", "ru": "Russian", "zh": "Chinese"}
SHOW_FIRST = 2


def _evi(e, sources):
    src = sources.get(e.get("source")) or {}
    title = esc(src.get("title", e.get("source", "")))
    url = e.get("url") or src.get("url")
    cite = f'<a href="{esc(url)}">{title}</a>' if url else title
    cite += f', {esc(fmt_evidence_date(e))}'
    lang = e.get("lang", "en")
    if e.get("quote") and lang != "en":
        cite += f', {esc(e.get("translation"))} translation from {LANGUAGES[lang]}'
    lead = _para(e.get("claim")) + ("" if e.get("quote") else _para(e.get("description")))
    quote = f'<blockquote>“{esc(e["quote"])}”</blockquote>' if e.get("quote") else ""
    return f'<li>{lead}{quote}<p class="quiet">{cite}</p></li>'


def more(closed, opened, body):
    """A native disclosure whose label says what it does in each state."""
    return (f'<details class="more"><summary><span class="when-closed">{esc(closed)}</span>'
            f'<span class="when-open">{esc(opened)}</span></summary>{body}</details>')


def evidence_parts(evidence, sources, show=SHOW_FIRST):
    """The first pieces of evidence, and a disclosure with the rest."""
    items = [_evi(e, sources) for e in evidence]
    if not items:
        return "", ""
    # One left over is not worth a control.
    if show and len(items) > show + 1:
        rest = len(items) - show
        return (f'<ul class="evidence">{"".join(items[:show])}</ul>',
                more(f"Show {rest} more pieces of evidence", f"Hide {rest} pieces of evidence",
                       f'<ul class="evidence">{"".join(items[show:])}</ul>'))
    return f'<ul class="evidence">{"".join(items)}</ul>', ""


def evidence_list(evidence, sources, show=SHOW_FIRST):
    return "".join(evidence_parts(evidence, sources, show))


def _para(text):
    """A reader-facing note of an approved entry; empty when there is none."""
    text = " ".join(str(text or "").split())
    return f"<p>{esc(text)}</p>" if text else ""


def _codings(cs, preview):
    """Shown codings, oldest first: the last one is the current position."""
    return sorted((c for c in cs.get("position_codings", []) if _shows(c, preview)),
                  key=lambda c: iso(c.get("as_of")))


def _when(c):
    """'Stated directly, since 2022-08-09'; for NONE, a search date rather
    than a start."""
    if c["code"] == "NONE":
        return f"Searched {iso(c.get('as_of'))}"
    sure = config.CONFIDENCE_PLAIN[c["confidence"]]
    return f"{sure[0].upper() + sure[1:]}, since {iso(c.get('as_of'))}"


def _swatch(code):
    hue = POS.get(code)
    return (f'<i class="swatch{config.POSITION_TEXTURES[code]}" '
            + (f'style="--fill:{hue}" ' if hue else "") + 'aria-hidden="true"></i>')


NO_DOCUMENTS = "This site has no primary documents on record for this country yet."


def where_looked(note):
    """What was searched for a country with no stated position, and each
    statement known to be unread. The page never implies a full review."""
    items = "".join(
        f'<li>{esc(e["text"])}'
        + (f' <a href="{esc(e["url"])}">{esc(e["source"])}</a>.' if e.get("url") else "") + "</li>"
        for e in note.get("not_read") or [])
    return (f'<p>{esc(note["looked"])}</p>'
            + (f'<h3>What this site has not read</h3><ul class="rows">{items}</ul>' if items else ""))


def _bare(c):
    return c["code"] == "NONE" and not c.get("evidence")


def head(iso3, name, cs, preview):
    codings = _codings(cs, preview)
    if codings:
        c = codings[-1]
        # A finding of no position is one sentence, so it is said here and the
        # page has no evidence section.
        gloss = (f'{esc(" ".join(c["rationale"].split()))} {esc(_when(c))}. ' if _bare(c)
                 else f'{esc(config.POSITION_CATEGORIES[c["code"]])}. {esc(_when(c))}. ')
        said = (f'<p class="c-pos">{_swatch(c["code"])}{esc(config.POSITION_PLAIN[c["code"]])}'
                f'{_draft(c, preview)}</p>'
                f'<p>{gloss}')
    else:
        said = '<p class="c-pos">Not yet reviewed</p><p>'
    return (f'<header class="c-head"><h1>{esc(name)}</h1>{said}'
            f'<a href="../index.html?view=map&amp;country={esc(iso3)}#viz-world">Show on the map</a></p></header>')


def why(cs, sources, preview, updated_through):
    """The reasoning and sources behind the current position, then one row
    that opens the rest of the sources and the earlier positions."""
    codings = _codings(cs, preview)
    if not codings:
        return (f"<p>This site has not yet reviewed this country's statements, as of "
                f"{esc(updated_through)}. {NO_DOCUMENTS} Its votes through 2025 are complete.</p>")
    c = codings[-1]
    shown, rest = evidence_parts(c.get("evidence") or [], sources)
    folds = rest + earlier(cs, sources, preview)
    return (_para(c.get("rationale")) + _para(c.get("scope_note")) + _para(c.get("provisional_note"))
            + shown + (f'<div class="mores">{folds}</div>' if folds else ""))


def _evidence_key(e):
    return e.get("source"), e.get("quote") or e.get("description")


def earlier(cs, sources, preview):
    """Past positions and the dated changes between them, newest first. A
    source already quoted under a position is not quoted again under the
    change that it dates."""
    codings = _codings(cs, preview)
    quoted = {_evidence_key(e) for c in codings for e in c.get("evidence") or []}
    claimed = {e.get("claim") for c in codings for e in c.get("evidence") or []}
    items = []
    for c in codings[:-1]:
        items.append((iso(c.get("as_of")), 0,
                      f'<h3>{esc(config.POSITION_PLAIN[c["code"]])}{_draft(c, preview)}</h3>'
                      f'<p class="quiet">{esc(_when(c))}</p>'
                      f'<p>{esc(config.POSITION_CATEGORIES[c["code"]])}.</p>'
                      + _para(c.get("rationale")) + _para(c.get("scope_note"))
                      + _para(c.get("provisional_note"))
                      + evidence_list(c.get("evidence") or [], sources, show=0)))
    for s in cs.get("shift_events", []) or []:
        if not _shows(s, preview):
            continue
        fresh = [e if _evidence_key(e) not in quoted else {**e, "quote": None, "description": None}
                 for e in s.get("evidence") or []
                 if _evidence_key(e) not in quoted or e.get("claim") not in claimed]
        items.append((iso(s.get("date")), 1,
                      f'<h3>Changed from “{esc(config.POSITION_PLAIN[s["from"]])}” to '
                      f'“{esc(config.POSITION_PLAIN[s["to"]])}”{_draft(s, preview)}</h3>'
                      f'<p class="quiet">{esc(iso(s.get("date")))}</p>'
                      + _para(s.get("rationale")) + evidence_list(fresh, sources, show=0)))
    if not items:
        return ""
    items.sort(key=lambda i: i[:2], reverse=True)
    body = "".join(f'<section class="was">{html}</section>' for _, _, html in items)
    return more("Show earlier positions", "Hide earlier positions", body)


# ---------------------------------------------------------------------------
# The page body
# ---------------------------------------------------------------------------

def _publisher_links(body, cs, sources):
    """Evidence can link a reproduction or a direct file. The publisher's own
    page is then linked too, once, beside the first citation of that source."""
    for sid, src in sources.items():
        url, title = src.get("url"), f'{esc(src.get("title", ""))}</a>, '
        if url and f'"{esc(url)}"' not in body and title in body and sid in _cited(cs):
            i = body.index("</p>", body.index(title))
            body = f'{body[:i]}, <a href="{esc(url)}">publisher\'s page</a>{body[i:]}'
    return body


def _cited(cs):
    """Ids of the sources that this country's evidence cites."""
    groups = [*(cs.get("position_codings") or []), *(cs.get("shift_events") or []),
              *((cs.get("doctrine") or {}).get("entries") or [])]
    return {e.get("source") for g in groups for e in g.get("evidence") or []}


def state_body(iso3, name, entry, votes, cs, sources, endorsements, sponsorships,
               coded, preview, updated_through, eras=(), pending=(), search_note=None):
    def section(anchor, title, body):
        return f'<section id="{anchor}"><h2>{esc(title)}</h2>{body}</section>'

    # The chart runs from the most binding law to no new law. A country with
    # no stated position, or whose words point both ways, has no place on it.
    on_scale = any(c["iso3"] == iso3 and c["code"] in FAMILY_ORDER for c in coded)
    gap = "".join("<p>This site does not have its vote on the December 2026 resolution yet.</p>"
                  for p in pending if _shows(p, preview) and not named_vote(p, iso3))
    codings = _codings(cs, preview)
    acts = timeline(iso3, name, entry, votes, cs, endorsements, sponsorships, preview, pending)
    parts = [
        head(iso3, name, cs, preview),
        spectrum(coded, iso3) if on_scale else "",
        "" if codings and _bare(codings[-1]) and len(codings) == 1 else
        section("evidence", "Evidence for this position" if codings else "Position",
                why(cs, sources, preview, updated_through)),
        section("searched", "Where this site looked", where_looked(search_note))
        if search_note and codings and codings[-1]["code"] == "NONE" else "",
        section("votes", "Votes", vote_grids(name, entry, votes) + later_votes(iso3, pending, preview)),
        section("signed", "Pledges, resolutions and papers",
                "<p>Being on a list is a fact. Not being on one is not opposition.</p>"
                + signing(iso3, endorsements, sponsorships, preview)),
        section("timeline", "Timeline", gap + acts) if acts else "",
        section("policy", "Military policy", doctrine(cs, sources, preview, updated_through, eras)),
    ]
    body = _publisher_links("\n".join(p for p in parts if p), cs, sources)
    return (f'<div class="country">{body}</div>'
            '<div id="tip" class="tip" aria-hidden="true" hidden></div>')


def coded_states(content_states, votes, preview):
    """Every country with a shown position, for the chart of all of them."""
    out = []
    for iso3, cs in content_states.items():
        codings = _codings(cs, preview)
        if not codings:
            continue
        entry = votes["states"].get(iso3)
        name = cs.get("display_name") or (entry["un_name"].title() if entry else iso3)
        out.append({"iso3": iso3, "name": name, "code": codings[-1]["code"],
                    "confidence": codings[-1]["confidence"]})
    out.sort(key=lambda c: c["iso3"])
    return out


# ---------------------------------------------------------------------------
# The page's own styles and script
# ---------------------------------------------------------------------------

def dossier_css():
    return DOSSIER_CSS


def dossier_js():
    return DOSSIER_JS


DOSSIER_CSS = """/* The country page. Generated by tools/dossier_render.py. */
.c-head{margin-bottom:36px}
.c-head h1{font-size:clamp(2.6rem,6vw,4.5rem);line-height:1;margin:0 0 4px}
.c-pos{font-family:var(--font-display);font-size:clamp(1.4rem,2.6vw,1.9rem);line-height:1.2;margin:0 0 12px}
.c-pos .swatch{width:.72em;height:.72em;margin-right:.45em}
.c-head p:last-child{margin:0}
.country section[id]{margin-top:72px}
.country section[id]>h2{margin:0 0 4px}
.country section[id]>h2+p{margin-top:0}
.country h3{margin:0 0 4px}
.country h3+p{margin-top:0}
/* Where the position sits */
.spectrum{position:relative}
.spec-ax{display:flex;justify-content:space-between;margin-bottom:8px}
.fams{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:24px}
.fam-h{font-family:var(--font-display);font-size:1rem;line-height:1.25;min-height:2.5em;margin:0 0 8px}
.pmarks{display:flex;flex-wrap:wrap;gap:4px}
/* Other countries take a tint of the hue with ink letters (8.9:1 or better);
   the page's own takes the full hue with white letters. */
.pmark{width:1.625rem;height:1.625rem;display:grid;place-content:center;font-size:.72rem;font-weight:600;
  color:var(--ink);text-decoration:none;background:color-mix(in srgb,var(--famhue) 32%,var(--ground))}
a.pmark:hover,a.pmark:focus-visible{background:var(--ink);color:var(--ground)}
.pmark.me{flex:none;width:2.5rem;height:2.5rem;font-size:.95rem;background:var(--markhue,var(--famhue));color:#fff}
.pmark-me{display:flex;align-items:center;gap:8px;margin:0 0 8px;font-weight:600;line-height:1.2}
/* Evidence: two columns that pack by height */
.evidence{list-style:none;padding:0;margin:24px 0 0;columns:2;column-gap:48px}
.evidence li{break-inside:avoid;padding-bottom:28px}
.evidence p{margin:0}
.evidence blockquote{font-family:var(--font-display);font-size:1.12rem;line-height:1.45;margin:6px 0 6px 24px}
.was{margin-top:40px}
.was p{margin:0 0 8px}
/* Votes */
.votes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:40px;margin-top:20px}
.votes p,.later-vote p{margin:0}
.vote .grid{display:grid;grid-template-columns:repeat(20,1fr);gap:3px;margin:14px 0 10px}
.vote .cell{display:block;width:auto;height:auto;aspect-ratio:1}
.cell.me{position:relative;outline:2.5px solid var(--ink);outline-offset:1.5px;z-index:1}
.key .cell.me{width:9px;height:9px;margin:2px}
.later-vote{margin-top:32px}
.later-vote p+p{margin-top:8px}
/* Lists */
.lists{display:grid;grid-template-columns:1fr 1fr;gap:48px;margin-top:20px}
.rows{list-style:none;padding:0;margin:0}
.rows li{padding:7px 0;line-height:1.4}
.rows .quiet{display:block}
/* Timeline */
.timeline{margin-top:20px}
.lane{display:grid;grid-template-columns:11rem 1fr;align-items:end;font-size:.9rem}
.lane>span:not(:empty){line-height:40px}
/* Marks closer than their click size are piled up from the line, each still at
   its true date. --a, --b and --c are the levels in the wide, medium and phone
   layouts; a level that is not given is 0. */
.track{--row:40px;--level:var(--most-a,0);position:relative;height:calc(var(--row) + var(--level)*24px);
  background:linear-gradient(var(--rule),var(--rule)) 0 calc(100% - var(--row)/2)/100% 1px no-repeat}
.tmark{--level:var(--a,0);position:absolute;bottom:calc(var(--row)/2 - 12px + var(--level)*24px);width:24px;height:24px;transform:translateX(-50%);display:grid;place-content:center}
@media (max-width:68.75em){.track{--level:var(--most-b,0)}.tmark{--level:var(--b,0)}}
.tmark::before{content:"";width:11px;height:11px;background:var(--ink);box-shadow:0 0 0 1.5px var(--ground)}
.tmark:hover,.tmark:focus-visible{z-index:2}
.tmark:hover::before,.tmark:focus-visible::before{width:17px;height:17px}
.years{position:relative;height:1.4em;font-size:.85rem;color:var(--ink-soft)}
.years span{position:absolute;transform:translateX(-50%)}
/* Tooltip beside the mark */
.tip{position:absolute;z-index:40;max-width:min(20rem,calc(100vw - 24px));background:var(--ink);color:var(--ground);
  padding:8px 12px;font-size:.85rem;line-height:1.4}
@media (max-width:47.5em){
  .country section[id]{margin-top:56px}
  .fams{grid-template-columns:1fr;gap:20px}.fam-h{min-height:0}
  .spec-ax{display:none}
  .pmark:not(.me){width:2rem;height:2rem}
  .evidence{columns:1}
  .votes,.lists{grid-template-columns:1fr;gap:32px}
  .lane{grid-template-columns:1fr}.lane>span:not(:empty){line-height:inherit}
  .track{--row:32px;--level:var(--most-c,0);margin-inline:12px}.tmark{--level:var(--c,0)}.years{margin-inline:12px}
}
@media (forced-colors:active){
  .cell.me{outline-color:CanvasText}
  .tmark::before{forced-color-adjust:none;background:CanvasText;box-shadow:0 0 0 1.5px Canvas}
}
"""


DOSSIER_JS = """// The country page: a tooltip beside each mark. Every mark is a link and
// carries the same words as its accessible name, so nothing depends on this.
(function () {
  "use strict";
  var tip = document.getElementById("tip"), shown = null, touch = false, closing = 0;
  if (!tip) return;
  function show(el) {
    clearTimeout(closing);
    shown = el; tip.textContent = el.dataset.tip; tip.hidden = false;
    var r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight, vw = document.documentElement.clientWidth;
    var y = r.top - h - 8;
    if (y < 72) y = r.bottom + 8;
    tip.style.left = Math.max(12, Math.min(vw - w - 12, r.left + r.width / 2 - w / 2)) + window.scrollX + "px";
    tip.style.top = y + window.scrollY + "px";
  }
  function hide() { clearTimeout(closing); shown = null; tip.hidden = true; }
  // Leaves time to move the pointer onto the tooltip, which then stays open.
  function hideSoon() { clearTimeout(closing); closing = setTimeout(hide, 300); }
  tip.addEventListener("pointerenter", function () { clearTimeout(closing); });
  tip.addEventListener("pointerleave", function (e) { if (e.pointerType !== "touch") hideSoon(); });
  document.addEventListener("pointerdown", function (e) { touch = e.pointerType === "touch"; }, true);
  document.querySelectorAll("[data-tip]").forEach(function (el) {
    el.addEventListener("pointerenter", function (e) { if (e.pointerType !== "touch") show(el); });
    el.addEventListener("pointerleave", function (e) { if (e.pointerType !== "touch") hideSoon(); });
    el.addEventListener("focus", function () { if (!touch) show(el); });
    el.addEventListener("blur", hide);
    // On a touch screen the first tap names the mark and the second opens it.
    el.addEventListener("click", function (e) { if (touch && shown !== el) { e.preventDefault(); show(el); } });
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  document.addEventListener("click", function (e) { if (!e.target.closest("[data-tip], #tip")) hide(); });
})();
"""
