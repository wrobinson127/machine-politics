"""Build the static site from the derived votes data and the content layer.

Two modes:
- deploy (default): writes site/ and HARD-EXCLUDES every content entry that
  is not approved: true. A manifest records what rendered; CI asserts zero
  unapproved entries in the deploy artifact.
- --preview: writes .scratch/preview/ (gitignored, localhost only) rendering
  unapproved entries behind an unmistakable DRAFT banner.

Every page is fully server-rendered: no content is gated on
JavaScript. Output is deterministic; rebuilding without input changes
produces byte-identical files.
"""

import argparse
import csv
import gzip
import hashlib
import html
import io
import json
from collections import Counter
import re
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import config
from tools import dossier_render
from tools import viz

VOTE_WORDS = dossier_render.VOTE_LABEL


def esc(value):
    return html.escape(str(value), quote=True)


SMALL_WORDS = {"of", "and", "the", "for", "in", "on", "at", "de", "da", "do"}

# Names whose conventional English rendering the generic title-caser cannot
# reach. Curated display_name fields in content files still win over these.
DISPLAY_NAME_OVERRIDES = {
    "TÜRKİYE": "Türkiye",
    "CÔTE D'IVOIRE": "Côte d'Ivoire",
    "COTE D'IVOIRE": "Côte d'Ivoire",  # the LAWS rows carry the unaccented form
}


def display_from_un_name(un_name):
    if un_name in DISPLAY_NAME_OVERRIDES:
        return DISPLAY_NAME_OVERRIDES[un_name]
    un_name = un_name.replace("İ", "I")  # Unicode lowercasing artifact guard
    return _titlecase_un_name(un_name)


def _titlecase_un_name(un_name):
    """UN names arrive uppercase; render them in book title case with small
    words and possessives handled ("DEMOCRATIC PEOPLE'S REPUBLIC OF KOREA"
    -> "Democratic People's Republic of Korea"). Curated display names in
    content files always win over this fallback."""
    words = []
    for i, raw in enumerate(un_name.lower().split()):
        core = raw.strip("()")
        if i > 0 and core in SMALL_WORDS:
            words.append(raw)
            continue
        fixed = raw[0].upper() + raw[1:] if raw[0].isalpha() else (
            raw[0] + raw[1].upper() + raw[2:] if len(raw) > 1 else raw
        )
        for mark in ("'", "’", "-"):
            if mark in fixed:
                fixed = mark.join(
                    (p if p in ("s", "d") and mark != "-" else (p[:1].upper() + p[1:] if p else p))
                    for p in fixed.split(mark)
                )
        words.append(fixed)
    return " ".join(words)


def as_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def iso(value):
    return as_date(value).isoformat()


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_votes():
    with gzip.open(config.VOTES_DERIVED_JSON, "rt", encoding="utf-8") as f:
        return json.load(f)


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_content():
    rubric = load_yaml(config.RUBRIC_YAML)
    sources = {s["id"]: s for s in load_yaml(config.SOURCES_YAML).get("sources", [])}
    states = {}
    if config.STATES_DIR.exists():
        for path in sorted(config.STATES_DIR.glob("*.yaml")):
            states[path.stem] = load_yaml(path)
    return rubric, sources, states


def parse_front_matter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def _warn_missing(path):
    """These files are expected. Absent them the build still succeeds and
    silently drops a whole layer (the tour, the instrument rosters), which
    reads as a clean build of a site that quietly lost its homepage
    narrative. Say so on stderr rather than degrade in silence."""
    print(f"WARNING: expected content file missing, layer will be empty: {path}",
          file=sys.stderr)


def load_endorsements():
    path = config.CONTENT_DIR / "endorsements.yaml"
    if not path.exists():
        _warn_missing(path)
        return []
    return load_yaml(path).get("instruments") or []


def load_sponsorships():
    path = config.CONTENT_DIR / "sponsorships.yaml"
    if not path.exists():
        _warn_missing(path)
        return []
    return load_yaml(path).get("records") or []


def load_search_notes(preview):
    """Where the site looked for each country with no stated position, and
    what it did not read. One approval flag covers the file."""
    path = config.CONTENT_DIR / "search_notes.yaml"
    if not path.exists():
        _warn_missing(path)
        return {}
    data = load_yaml(path)
    return (data.get("countries") or {}) if preview or is_approved(data) else {}


def load_conference():
    path = config.CONTENT_DIR / "conference.yaml"
    return load_yaml(path) if path.exists() else None


def load_eras(iso3):
    """Government eras are context data (invariant 14): factual labels and
    dates, no approval gate because nothing in them is a claim about a
    position. The validator enforces the no-causal-copy rule."""
    path = config.CONTENT_DIR / "eras" / f"{iso3}.yaml"
    return (load_yaml(path).get("eras") or []) if path.exists() else []


def state_display_name(iso3, votes, content_states):
    cs = content_states.get(iso3, {})
    entry = votes["states"].get(iso3)
    if entry is None:
        return None  # non-member: no board row, no vote record
    return cs.get("display_name") or display_from_un_name(entry["un_name"])


def load_pending_votes(preview, manifest=None):
    """Resolutions adopted after the UN dataset was downloaded, whose full
    roll call is not on record (content/votes_pending.yaml). Gated entry by
    entry; they never enter the vote data or any figure drawn from it."""
    path = config.CONTENT_DIR / "votes_pending.yaml"
    entries = (load_yaml(path) or {}).get("pending") or [] if path.exists() else []
    if manifest is not None:
        for p in entries:
            manifest["entries"].append({
                "state": None, "kind": f"pending_vote:{p['key']}",
                "approved": is_approved(p),
                "rendered": bool(preview or is_approved(p))})
    return [p for p in entries if preview or is_approved(p)]


def load_pages():
    pages = {}
    pages_dir = config.CONTENT_DIR / "pages"
    if pages_dir.exists():
        for path in sorted(pages_dir.glob("*.md")):
            meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
            pages[path.stem] = {"meta": meta, "body": body}
    return pages


def _md_inline(text):
    text = esc(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)

    def link(m):
        label, url = m.group(1), m.group(2)
        # http(s) and relative paths only; anything else stays plain text
        if re.match(r"^(https?://|[A-Za-z0-9_./#-]+$)", url) and not url.lower().startswith("javascript"):
            return f'<a href="{url}">{label}</a>'
        return label

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


def md_to_html(md):
    """Deliberately small markdown subset: h2/h3, paragraphs, bold, links,
    flat lists. Prose pages need nothing more, and no dependency."""
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    out = []
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = block.strip().splitlines()
        if block.startswith("### "):
            out.append(f"<h3>{_md_inline(block[4:].strip())}</h3>")
        elif block.startswith("## "):
            out.append(f"<h2>{_md_inline(block[3:].strip())}</h2>")
        elif all(ln.lstrip().startswith("- ") for ln in lines):
            items = "".join(f"<li>{_md_inline(ln.lstrip()[2:])}</li>" for ln in lines)
            out.append(f"<ul>{items}</ul>")
        else:
            out.append(f"<p>{_md_inline(' '.join(ln.strip() for ln in lines))}</p>")
    return "\n".join(out)


def doctrine_coverage_table(content_states, preview):
    """The national-policy coverage list as a table, derived from the state
    files rather than written out.

    A hand-written list of which states have doctrine is the staleness failure
    this repo keeps meeting: it reads as current and silently stops being so
    the moment a review lands. Generating it means the page cannot disagree
    with the records it describes.

    Gated doctrine is absent entirely rather than listed as pending, because
    its status is itself an unapproved claim.
    """
    rows = []
    for iso3, cs in sorted(content_states.items()):
        doctrine = cs.get("doctrine") or {}
        status = doctrine.get("status")
        if status not in ("policy_identified", "no_policy_identified"):
            continue
        if not (preview or is_approved(doctrine)):
            continue
        name = cs.get("display_name") or iso3
        if status == "policy_identified":
            titles = [e.get("title") for e in (doctrine.get("entries") or [])
                      if preview or is_approved(e)]
            detail = "; ".join(t for t in titles if t)
            finding = "Published policy"
        else:
            detail = (f"Reviewed {iso(doctrine['as_of'])}"
                      if doctrine.get("as_of") else "Reviewed")
            finding = "None identified"
        rows.append((iso3, name, finding, detail))

    if not rows:
        return ""
    body = "\n".join(
        f'<tr><th scope="row"><a href="state/{esc(iso3)}.html">{esc(name)}</a></th>'
        f"<td>{esc(finding)}</td><td>{esc(detail)}</td></tr>"
        for iso3, name, finding, detail in rows
    )
    return (
'<table><thead><tr><th scope="col">Country</th><th scope="col">Finding</th>'
        '<th scope="col">Record</th></tr></thead>'
        f"<tbody>{body}</tbody></table>"
    )


def prose_page(key, pages, fallback_lines, preview, manifest, blocks=None):
    """A prose page renders only when approved (invariant 1 covers analyst
    sentences); otherwise the factual shell stands in.

    `blocks` maps a {{marker}} in the markdown to generated HTML, so a page can
    carry a table the markdown subset cannot express without the prose having
    to restate data that lives in the content files.
    """
    entry = pages.get(key)
    title = (entry or {}).get("meta", {}).get("title", key.capitalize())
    if entry:
        approved = is_approved(entry["meta"])
        manifest["entries"].append(
            {"state": None, "kind": f"page:{key}", "approved": approved,
             "rendered": bool(preview or approved)}
        )
        if preview or approved:
            chip = (
                '<span class="draft-chip">DRAFT</span>'
                if preview and not approved
                else ""
            )
            body = f"<h1>{esc(title)}{chip}</h1>\n" + _render_with_blocks(
                entry["body"], blocks or {})
            return page(title, '<article class="prose-page">' + body + '</article>', current=f"{key}.html", preview=preview)
    return shell_page(title, f"{key}.html", fallback_lines, preview)


def _conference_entry_html(ev, preview):
    chip = ('<span class="draft-chip">DRAFT</span>'
            if preview and not is_approved(ev) else "")
    links = "".join(
        f'<li><a href="{esc(l["url"])}">{esc(l["label"])}</a>'
        + (f' (<a href="{esc(l["archived"])}">archived copy</a>)'
           if l.get("archived") else "") + "</li>"
        for l in ev.get("links") or []
    )
    who = ""
    if ev.get("state"):
        who = (f'<p><a href="state/{esc(ev["state"])}.html">'
               f'{esc(ev.get("state_name") or ev["state"])}</a></p>')
    return (
        f'<li class="cf-entry" id="{esc(ev["id"])}">'
        f'<h3>{esc(ev["title"])}{chip}</h3>{who}'
        f'<p class="quiet">{esc(iso(ev["date"]))}</p>'
        f'{md_to_html(str(ev["text"]).strip())}'
        f"<ul>{links}</ul></li>"
    )


def conference_page(conference, content_states, votes, preview, manifest):
    """The Review Conference page: the outcome, then what the conference
    started from, each conference day and what followed, folded. Entries are
    link-only facts (date, what happened, the official document), each
    approval-gated on its own; the page shell renders only when its own copy
    is approved. A day with no entries says that this site has added none,
    never that nothing happened."""
    approved_page = is_approved(conference)
    manifest["entries"].append({"state": None, "kind": "conference_page",
                                "approved": approved_page,
                                "rendered": bool(preview or approved_page)})
    events = []
    for ev in conference.get("events") or []:
        ok = is_approved(ev)
        manifest["entries"].append({"state": ev.get("state"),
                                    "kind": f"conference:{ev.get('id')}",
                                    "approved": ok, "rendered": bool(preview or ok)})
        if preview or ok:
            ev = dict(ev)
            if ev.get("state"):
                cs = content_states.get(ev["state"], {})
                un = votes["states"].get(ev["state"], {}).get("un_name", ev["state"])
                ev["state_name"] = cs.get("display_name") or display_from_un_name(un)
            events.append(ev)
    events.sort(key=lambda e: (iso(e["date"]), e["id"]))
    start, end = config.REVCON_DATES
    chip = ('<span class="draft-chip">DRAFT</span>'
            if preview and not approved_page else "")

    def fold(anchor, title, entries):
        body = ('<ol class="cf-list">' + "".join(_conference_entry_html(e, preview) for e in entries)
                + "</ol>") if entries else (
            '<p>This site has not added entries for this day yet.</p>')
        n = f"{len(entries)} {'entry' if len(entries) == 1 else 'entries'}" if entries else ""
        return _fold(anchor, esc(title), n, body)

    folds = []
    before = [e for e in events if iso(e["date"]) < start]
    if before:
        folds.append(fold("before", conference.get("before_heading", "Before the conference"), before))
    d0 = as_date(start)
    during = [e for e in events if start <= iso(e["date"]) <= end]
    waiting = "" if during else (
        f'<p>Daily entries begin on {d0.day} {d0.strftime("%B")}, '
        "the first day of the conference.</p>")
    for i in range((as_date(end) - d0).days + 1 if during else 0):
        day = d0 + timedelta(days=i)
        folds.append(fold(f"day-{day.isoformat()}",
                          f"{day.strftime('%A')} {day.day} {day.strftime('%B')}",
                          [e for e in events if iso(e["date"]) == day.isoformat()]))
    after = [e for e in events if iso(e["date"]) > end]
    if after:
        folds.append(fold("after", conference.get("after_heading", "After the conference"), after))
    body = (
        f'<h1>{esc(conference.get("title", "The Review Conference"))}{chip}</h1>\n'
        + md_to_html(str(conference.get("intro", "")).strip())
        + f'<div class="folds">{"".join(folds)}</div>{waiting}'
    )
    return page(conference.get("title", "The Review Conference"), '<article class="prose-page">' + body + '</article>',
                current="conference.html", preview=preview,
                description=conference.get("description", ""))


UNREAD_PHRASE = "this site has not yet reviewed them"


def _name_list(names):
    names = sorted(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def statements_read_sentence(states, sources):
    """What the readings rest on, counted from the state files: which states
    have no reading, whose reading rests only on papers written with other
    states, and whose own statements the state page says are unread. It never
    claims a statement was read because a file is silent about it."""
    shown = {iso3: [c for c in cs.get("position_codings") or [] if is_approved(c)]
             for iso3, cs in states.items()}
    cited = {iso3: {e["source"] for c in cs for e in c.get("evidence") or []}
             for iso3, cs in shown.items()}
    uses = Counter(s for used in cited.values() for s in used)

    def joint(source):
        return uses[source] > 1 and sources[source]["type"] == "working_paper"

    def name(iso3):
        return states[iso3].get("display_name") or iso3

    none = [name(i) for i, c in shown.items() if not c]
    only_joint = [name(i) for i, used in cited.items() if used and all(map(joint, used))]
    unread = [name(i) for i, cs in shown.items()
              if any(UNREAD_PHRASE in " ".join(str(c.get("rationale") or "").split())
                     for c in cs)]
    total = len(states)
    out = (f"this site has published a finding for {total - len(none)} of the "
           f"{total} member states")
    out += f", all but {_name_list(none)}." if none else "."
    if only_joint:
        out += (f" For {len(only_joint)} of them the reading rests only on papers "
                f"written with other countries: {_name_list(only_joint)}.")
    if unread:
        out += f" The own statements of {_name_list(unread)} have not been read yet."
    return out


def archived_copies_sentence(states, endorsements, sponsorships):
    """Which approved policy and signing sources lack an archived copy."""
    missing = [i["name"] for i in endorsements
               if is_approved(i) and not i.get("list_source_archived")]
    missing += [r["name"] for r in sponsorships
                if is_approved(r) and not r.get("archived")]
    for cs in states.values():
        d = cs.get("doctrine") or {}
        if is_approved(d):
            missing += [e["title"] for e in d.get("entries") or []
                        if is_approved(e) and not e.get("archived")]
    if not missing:
        return "Every policy and signing source carries both its live link and an archived copy."
    return ("Every policy and signing source carries its live link and an archived copy, "
            f"except {len(missing)} with no archived copy yet: {'; '.join(missing)}.")


def _render_with_blocks(md, blocks):
    """Render markdown, substituting {{name}} markers with generated HTML.

    An unknown marker raises rather than rendering: a literal {{doctrine-
    coverage}} shipped to readers is the silent-failure shape this project has
    hit before, and it should stop the build instead of reaching a page.
    """
    def inline(m):
        if m.group(1) not in blocks:
            raise SystemExit(f"prose page references unknown block {m.group(0)}")
        return blocks[m.group(1)]

    # A marker inside a sentence takes plain text; one alone on its line, HTML.
    md = re.sub(r"(?!^\{\{[a-z0-9-]+\}\}$)\{\{([a-z0-9-]+)\}\}", inline, md, flags=re.M)
    parts = re.split(r"^\{\{([a-z0-9-]+)\}\}$", md, flags=re.M)
    out = [md_to_html(parts[0])] if parts[0].strip() else []
    for i in range(1, len(parts), 2):
        name, rest = parts[i], parts[i + 1]
        if name not in blocks:
            raise SystemExit(
                f"prose page references unknown block {{{{{name}}}}}; "
                f"known blocks: {sorted(blocks) or 'none'}")
        out.append(blocks[name])
        if rest.strip():
            out.append(md_to_html(rest))
    return "\n".join(out)


def is_approved(entry):
    return entry.get("approved") is True


# ---------------------------------------------------------------------------
# Page shell
# ---------------------------------------------------------------------------

NAV = [
    ("index.html", "Map"),
    ("votes.html", "Votes"),
    ("states.html", "Countries"),
    # The Review Conference page joins the header only in a build where it
    # renders (approved, or preview). build() sets this before any page is
    # written, so no page links a conference page the build did not produce.
    ("conference.html", "Conference"),
    ("methodology.html", "Method"),
]
METHOD_PAGES = [("methodology.html", "Methodology"), ("rubric.html", "Rubric"),
                ("corrections.html", "Corrections"), ("about.html", "About")]
SIGNED_TITLE = "Who has signed what"
FOOT_PAGES = [("instruments.html", SIGNED_TITLE), *METHOD_PAGES]
# Pages with no header link of their own, and the link that stands for them.
NAV_PARENT = {"state": "states.html", "instruments.html": "votes.html",
              "rubric.html": "methodology.html", "corrections.html": "methodology.html",
              "about.html": "methodology.html"}

_conference_live = False


def nav_items():
    return [i for i in NAV if i[0] != "conference.html" or _conference_live]


# ---------------------------------------------------------------------------
# Asset versioning.
#
# The stylesheets and scripts are served from stable paths, so a browser or CDN
# that has cached one will keep serving it after a deploy. That is not a
# theoretical risk: during the color-vision work a stale site.css made a
# working board render with transparent bands twice, and it looked exactly like
# a bug in the build. On a live site the same thing hands returning readers a
# page whose markup and stylesheet disagree.
#
# So every locally served asset is linked with a short content hash. Same bytes
# means same URL, which keeps the build deterministic and the CI freshness gate
# meaningful; changed bytes means a new URL, which no cache can answer from
# stale storage. Hashes are filled in during build() after the assets are
# written and before any page is rendered.
#
# Not covered: the font files, which are referenced from inside tokens.css by
# name. A stale font is the same font, so it costs nothing.
# ---------------------------------------------------------------------------

_ASSET_HASHES = {}


def _record_asset_hashes(out):
    """Hash every asset the pages link, keyed by its site-relative path."""
    _ASSET_HASHES.clear()
    out = Path(out)
    for rel in ("css/tokens.css", "css/site.css", "css/dossier.css",
                "js/site.js", "js/dossier.js", "js/viz.js",
                "assets/favicon.svg"):
        path = out / rel
        if path.exists():
            # Hash the normalised text, not the raw bytes. Every generated
            # asset is written with newline="\n", but site.css is copied from
            # the source tree, so on Windows it carries CRLF while a CI
            # checkout has LF. Hashing bytes made the same stylesheet produce
            # two different URLs by platform and broke the freshness gate.
            text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            _ASSET_HASHES[rel] = digest[:10]


def asset(prefix, rel):
    """Link an asset at `rel` with its content hash, so a deploy invalidates
    any cached copy. Falls back to the bare path if the asset was not hashed,
    which keeps preview builds and tests working."""
    digest = _ASSET_HASHES.get(rel)
    return f"{prefix}{rel}?v={digest}" if digest else f"{prefix}{rel}"


AUTHOR_URL = "https://www.walker-robinson.com"


def subnav_html(current):
    """The pages about how the site works link to each other."""
    return ('<nav class="subnav" aria-label="How this site works">' + "".join(
        f'<a href="{href}"' + (' aria-current="page"' if href == current else "")
        + f">{esc(label)}</a>" for href, label in METHOD_PAGES) + "</nav>")


def page(title, body, *, current, depth=0, preview=False, description="",
         absolute=False, extra_scripts="", extra_head="", og_path=None):
    # Pages serves 404.html from any missing path, so its asset links must
    # be root-absolute; every real page stays relative and previewable
    prefix = "/" if absolute else "../" * depth
    if extra_scripts:
        extra_scripts = extra_scripts + "\n"
    if extra_head:
        extra_head = extra_head + "\n"

    def mark(href):
        if href == current:
            return ' aria-current="page"'
        # A page that is reached through a header link keeps that link marked.
        return ' aria-current="true"' if NAV_PARENT.get(current) == href else ""

    nav = "\n".join(f'      <a href="{prefix}{href}"{mark(href)}>{esc(label)}</a>'
                    for href, label in nav_items())
    foot_links = "".join(
        f'<a href="{prefix}{href}">{esc(label)}</a>' for href, label in FOOT_PAGES)
    banner = (
        '<div class="draft-banner" role="status">DRAFT PREVIEW: unapproved '
        "working copy, not published, not citable</div>\n"
        if preview
        else ""
    )
    if current in dict(METHOD_PAGES):
        body = subnav_html(current) + "\n" + body
    desc = description or ('Where every country stands on autonomous weapons: '
                           'recorded votes, official statements, and national '
                           'policy, tracked as they shift over time.')
    og_desc = description or ('Where every country stands on autonomous weapons, '
                              'tracked as positions shift over time.')
    # Absolute URL for canonical + og:url. Country pages pass og_path explicitly
    # (their `current` is a parent page); others derive it from `current`.
    _path = og_path if og_path is not None else (current or "")
    canonical = f"https://{config.SITE_DOMAIN}/{_path}"
    og_title = f"{esc(title)}, {esc(config.SITE_NAME)}"
    og_image = f"https://{config.SITE_DOMAIN}/assets/og-card.png"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{og_title}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(config.SITE_NAME)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:title" content="{og_title}">
<meta property="og:description" content="{esc(og_desc)}">
<meta property="og:image" content="{og_image}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{og_title}">
<meta name="twitter:description" content="{esc(og_desc)}">
<meta name="twitter:image" content="{og_image}">
<script>document.documentElement.className = "js";</script>
<link rel="preload" href="{prefix}assets/fonts/newsreader-var.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset(prefix, 'css/tokens.css')}">
<link rel="stylesheet" href="{asset(prefix, 'css/site.css')}">
<link rel="icon" href="{asset(prefix, 'assets/favicon.svg')}" type="image/svg+xml">
<link rel="icon" href="{prefix}favicon.ico" sizes="48x48">
<link rel="icon" href="{prefix}assets/favicon-192.png" type="image/png" sizes="192x192">
{extra_head}</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
{banner}<header class="masthead">
  <div class="shell masthead-inner">
    <div class="title-block">
      <a class="wordmark" href="{prefix}index.html">{esc(config.SITE_NAME)}</a>
      <a class="byline" href="{AUTHOR_URL}">By Walker Robinson</a>
    </div>
    <button class="menu-button" type="button" aria-expanded="false" aria-controls="site-nav">Menu</button>
    <nav class="primary" id="site-nav" aria-label="Site">
{nav}
      <a class="menu-byline" href="{AUTHOR_URL}">By Walker Robinson</a>
    </nav>
  </div>
</header>
<main class="shell" id="main">
{body}
</main>
<footer class="colophon">
  <div class="shell">
    <nav class="foot-links" aria-label="More pages">{foot_links}</nav>
    <p>Download the positions: <a href="{prefix}data/positions.csv">CSV</a>, <a href="{prefix}data/positions.json">JSON</a>. CC BY 4.0.</p>
    <ul>
      <li>Last full review of positions {esc(config.POSITIONS_REVIEWED)}</li>
      <li>Latest position update {esc(config.POSITIONS_UPDATED)}</li>
      <li>Conference log through {esc(config.CONFERENCE_LOG_THROUGH)}</li>
      <li>Every position links to a dated source</li>
    </ul>
    <p>Vote data from the UN General Assembly voting dataset. © United Nations, 2026, <a href="https://digitallibrary.un.org">digitallibrary.un.org</a>. Reuse terms in <a href="https://github.com/wrobinson127/machine-politics">the repository</a>.</p>
  </div>
</footer>
<script src="{asset(prefix, 'js/site.js')}" defer></script>
{extra_scripts}</body>
</html>
"""


# ---------------------------------------------------------------------------
# Positions
# ---------------------------------------------------------------------------


def band_style(code):
    """Every substantive position carries both a hue and a texture, so the
    category survives color-vision deficiency (see config.POSITION_TEXTURES).
    AMBIG is texture only, over paper, because it has no hue."""
    texture = config.POSITION_TEXTURES.get(code, "")
    color = config.PALETTE["positions"][code]
    # The hue rides on a custom property rather than the background shorthand
    # so the texture class can set background-image without being clobbered:
    # an inline shorthand resets background-image to none and outranks the
    # stylesheet, which would silently drop every texture.
    return (f"--fill:{color}" if color else ""), texture


def legend_html():
    """What each position means, for the table of countries."""
    items = [f"<dt>{_swatch(code)}{esc(config.POSITION_PLAIN[code])}</dt><dd>{esc(desc)}</dd>"
             for code, desc in config.POSITION_CATEGORIES.items()]
    items.append(f'<dt>{_swatch("")}Not yet reviewed</dt>'
                 "<dd>This site has not read this country's statements yet</dd>")
    return f'<dl class="meanings">{"".join(items)}</dl>'


def current_position(cs, preview):
    """The country's position today: the latest
    substantive reading, else NONE if the record was reviewed and nothing
    found, else None (not yet reviewed). Same approval filter as every page."""
    codings = [c for c in cs.get("position_codings", []) if preview or is_approved(c)]
    substantive = sorted((c for c in codings if c["code"] != "NONE"),
                         key=lambda c: iso(c["as_of"]))
    if substantive:
        return substantive[-1]
    none = [c for c in codings if c["code"] == "NONE"]
    return max(none, key=lambda c: iso(c["as_of"])) if none else None


# ---------------------------------------------------------------------------
# Home page: the map, the paths, and every country in a table
# ---------------------------------------------------------------------------

# The headline is taken from text the analyst has already approved for the
# live site. New claim-bearing prose does not belong in this file; it goes through
# content/ and the approval gate.
OPENER_HEADLINE = "Where every country stands on autonomous weapons"

D3_VERSION = "7.8.5"
D3_SRI = "sha512-M7nHCiNUOwFt6Us3r8alutZLm9qMt4s9951uo8jqO4UwJ1hziseL6O3ndFyigx6+LREfZqnhHxYjKRJ8ZQ69DQ=="
TOPOJSON_VERSION = "3.0.2"
TOPOJSON_SRI = "sha512-4UKI/XKm3xrvJ6pZS5oTRvIQGIzZFoXR71rRBb1y2N+PbwAsKa5tPl2J6WvbEvwN3TxQCm8hMzsl/pO+82iRlg=="

# Plain labels the figures use until the analyst approves content/viz.yaml.
# Counts and names only: chart furniture, never a claim.
VIZ_FALLBACK = {
    "strands_heading": "Votes and positions", "states_heading": "Every country",
    "captions": {
        "globe": "Color: the position this site has read, {reviewed} countries. Pale: not yet reviewed.",
        "map": "Color: the position this site has read, {reviewed} countries. Small countries are drawn as squares.",
        "vote": "{year}: {Y} Yes, {N} No, {A} abstained, {X} did not vote.",
        "movers": "Highlighted: {movers} countries that changed a recorded vote.",
        "position": "{stated} with a stated position, {none} where this site found none, {nr} not yet reviewed.",
        "matrix": "Rows: position. Columns: {vote2025} vote.",
        "strands": "{n} countries. Left to right: the 2023, 2024 and 2025 votes, then position.",
        "strands_movers": "{n} countries that changed a recorded vote.",
        "assembly": "One seat per country, ordered by vote.",
        "assembly_moved": "{moved} changed their vote from the year before.",
        "assembly_position": "Seats colored by position.",
    },
}


def load_viz_copy(preview, manifest=None):
    path = config.CONTENT_DIR / "viz.yaml"
    copy = load_yaml(path) if path.exists() else None
    ok = bool(copy and (preview or is_approved(copy)))
    if manifest is not None and copy is not None:
        manifest["entries"].append({"state": None, "kind": "viz_copy",
                                    "approved": is_approved(copy), "rendered": ok})
    if not ok:
        return VIZ_FALLBACK
    out = {k: " ".join(str(copy.get(k) or "").split()) for k in VIZ_FALLBACK if k != "captions"}
    out["captions"] = {k: " ".join(str((copy.get("captions") or {}).get(k) or v).split())
                       for k, v in VIZ_FALLBACK["captions"].items()}
    return out


def load_findings(preview, manifest=None):
    """Finding titles, the home number's label and figure source lines
    (content/findings.yaml). Claim-bearing: None until approved, so the
    deploy build keeps the plain headings and shows no number or source."""
    path = config.CONTENT_DIR / "findings.yaml"
    copy = load_yaml(path) if path.exists() else None
    ok = bool(copy and (preview or is_approved(copy)))
    if manifest is not None and copy is not None:
        manifest["entries"].append({"state": None, "kind": "findings_copy",
                                    "approved": is_approved(copy), "rendered": ok})
    if not ok:
        return None
    return {k: (" ".join(str(v).split()) if not isinstance(v, dict) else
                {ik: " ".join(str(iv).split()) for ik, iv in v.items()})
            for k, v in copy.items() if k != "approved"}


def finding_stats(votes, rows):
    """Every number a finding title can carry, computed from the vote data
    and the rendered readings. Nothing here is typed by hand."""
    keys = list(config.LAWS_RESOLUTIONS)
    states = list(votes["states"].values())
    last, prev = keys[-1], keys[-2]
    return {
        "lbiban": sum(1 for r in rows if r["p"] == "LBI-BAN"),
        "none": sum(1 for r in rows if r["p"] == "NONE"),
        "straight": sum(1 for e in states if all(e["votes"][k] == "Y" for k in keys)),
        # The assembly's "changed their vote" count: a non-vote either year
        # is not a change of vote.
        "moved2025": sum(1 for e in states
                         if e["votes"][last] != e["votes"][prev]
                         and "X" not in (e["votes"][last], e["votes"][prev])),
        "yes2025": votes["resolutions"][last]["tally"]["yes"],
        "reviewed": config.POSITIONS_REVIEWED,
        "changed": config.POSITIONS_UPDATED,
    }


def apply_findings(copy, findings, stats):
    """Fold approved finding copy into the figure copy: the Strands title,
    the matrix caption and the source lines, numbers filled at build time."""
    copy = {**copy, "captions": dict(copy["captions"]), "source_vp": ""}
    if findings:
        copy["strands_heading"] = findings["strands_heading"].format_map(stats)
        # The finding leads the caption; the axis sentence after it still
        # teaches the unit.
        copy["captions"]["matrix"] = (findings["matrix_caption"].format_map(stats)
                                      + " " + copy["captions"]["matrix"])
        # The Strands title now states the count; the caption drops its repeat.
        copy["captions"]["strands"] = findings["strands_caption"].format_map(stats)
        copy["source_vp"] = findings["source_votes_positions"].format_map(stats)
    return copy


def viz_scripts():
    return (
        f'<script defer src="https://cdnjs.cloudflare.com/ajax/libs/d3/{D3_VERSION}/d3.min.js" '
        f'integrity="{D3_SRI}" crossorigin="anonymous"></script>\n'
        f'<script defer src="https://cdnjs.cloudflare.com/ajax/libs/topojson/{TOPOJSON_VERSION}/topojson.min.js" '
        f'integrity="{TOPOJSON_SRI}" crossorigin="anonymous"></script>\n'
        f'<script defer src="{asset("", "js/viz.js")}"></script>'
    )


def viz_textures_svg():
    """SVG patterns for the position textures, shared by every inline SVG on
    the page (the static map, the assembly, Strands). Hue paired with texture:
    no category depends on color alone."""
    pos = config.PALETTE["positions"]
    tex = "rgba(255,255,255,.45)"
    return (
        '<pattern id="tx-half" width="1" height="1" patternContentUnits="objectBoundingBox"><path d="M0,0H1L0,1Z" fill="#BDB6A8"/></pattern>'
        f'<pattern id="tx-open" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="{pos["LBI-OPEN"]}"/><rect y="4" width="6" height="1.4" fill="{tex}"/></pattern>'
        f'<pattern id="tx-soft" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="7" height="7" fill="{pos["REG-SOFT"]}"/><rect x="5.5" width="1.4" height="7" fill="{tex}"/><rect y="5.5" width="7" height="1.4" fill="{tex}"/></pattern>'
        f'<pattern id="tx-ccw" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)"><rect width="6" height="6" fill="{pos["CCW-ONLY"]}"/><rect x="4.4" width="1.6" height="6" fill="{tex}"/></pattern>'
        f'<pattern id="tx-oppose" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="{pos["OPPOSE"]}"/><circle cx="3" cy="3" r="1.15" fill="{tex}"/></pattern>'
        f'<pattern id="tx-ambig" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="{config.PALETTE["ground"]}"/><rect x="4.4" width="1.6" height="6" fill="rgba(26,26,26,.55)"/></pattern>'
    )


def _swatch(code):
    if not code:
        return '<i class="swatch swatch-empty" aria-hidden="true"></i>'
    style, texture = band_style(code)
    return (f'<i class="swatch{texture}"' + (f' style="{style}"' if style else "")
            + ' aria-hidden="true"></i>')


def _year_segments():
    res = load_votes()["resolutions"]
    years = [res[k]["date"][:4] for k in config.LAWS_RESOLUTIONS]
    return _segments("year", "Year of the vote", [(y, y) for y in years], years[-1])


def _segments(name, label, options, chosen):
    """A row of choices; the chosen one is pressed."""
    return (f'<div class="seg" role="group" aria-label="{esc(label)}">' + "".join(
        f'<button type="button" data-{name}="{esc(k)}" aria-pressed="{str(k == chosen).lower()}">'
        f"{esc(text)}</button>" for k, text in options) + "</div>")


def finder_html(rows, *, label="Find a country", listed=True):
    """One search box. It opens the country's page; without the script it
    opens the table of countries, filtered by the name."""
    options = "".join(f'<option value="{esc(r["n"])}"></option>'
                      for r in sorted(rows, key=lambda r: r["n"])) if listed else ""
    return (f'<form class="find" action="states.html" method="get" role="search">'
            f'<label for="find">{esc(label)}</label>'
            f'<input id="find" name="q" type="search" autocomplete="off" list="find-list">'
            f'<datalist id="find-list">{options}</datalist>'
            '<button class="main" type="submit">Open country</button>'
            '<p role="status"></p></form>')


def viz_payload(votes, content_states, preview, copy):
    rows = viz.payload(
        votes, content_states, preview, current_position,
        lambda iso3, entry, cs: cs.get("display_name") or display_from_un_name(entry["un_name"]),
        iso,
    )
    keys = list(config.LAWS_RESOLUTIONS)
    pack = {
        "rows": rows,
        "captions": copy["captions"],
        "plain": dict(config.POSITION_PLAIN),
        "conf": dict(config.CONFIDENCE_PLAIN),
        "years": [votes["resolutions"][k]["date"][:4] for k in keys],
        "view": [viz.VIEW_W, viz.VIEW_H],
        "flatScale": viz.FLAT_SCALE,
        "swatch": {k: _swatch(k) for k in [*config.POSITION_CATEGORIES, ""]},
    }
    # </script> cannot appear inside the JSON: escape the slash.
    data = json.dumps(pack, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    return rows, f'<script type="application/json" id="viz-data">{data}</script>'


def _vote_cell(v):
    return (f'<td class="vt"><i class="cell {v.lower()}" aria-hidden="true"></i>'
            f'<span>{esc(VOTE_WORDS[v])}</span></td>')


def states_table_html(rows, coverage_line, copy, level="h1"):
    order = {c: i for i, c in enumerate([*config.POSITION_CATEGORIES, ""])}
    body = []
    for r in sorted(rows, key=lambda r: r["n"]):
        pos = (f'{_swatch(r["p"])}{esc(config.POSITION_PLAIN[r["p"]])}' if r["p"]
               else f'{_swatch("")}Not yet reviewed')
        # A reading that the country did not state directly says so here.
        if r["c"] and r["c"] != "EXPLICIT" and r["p"] not in ("AMBIG", "NONE"):
            pos += f' <span class="sure quiet">{esc(config.CONFIDENCE_PLAIN[r["c"]])}</span>'
        since = (f"searched {esc(r['s'])}" if r["p"] == "NONE"
                 else f"since {esc(r['s'])}" if r["p"] else "")
        body.append(
            f'<tr data-name="{esc(r["n"])}" data-v2025="{"YANX".index(r["v"][2])}" '
            f'data-pos="{order[r["p"]]:02d}">'
            f'<th scope="row"><a href="state/{r["i"]}.html">{esc(r["n"])}</a></th>'
            + "".join(_vote_cell(v) for v in r["v"])
            + f'<td class="pos">{pos}</td><td class="since quiet">{since}</td></tr>'
        )
    res = load_votes()["resolutions"]
    head = [f'{res[k]["date"][:4]} vote' for k in config.LAWS_RESOLUTIONS]
    key = "".join(f'<span><i class="cell {v.lower()}"></i>{VOTE_WORDS[v]}</span>' for v in "YNAX")
    return f"""
<div class="states" id="states">
  <{level}>{esc(copy["states_heading"])}</{level}>
  <p>{esc(coverage_line)}</p>
  <div class="states-tools find">
    <label for="states-find">Find a country</label>
    <input id="states-find" type="search" autocomplete="off">
    <span class="states-status quiet" role="status"></span>
  </div>
  {dossier_render.more("Show what each position means", "Hide what each position means", legend_html())}
  <p class="key">{key}</p>
  <table class="states-table">
    <thead><tr>
      <th scope="col" aria-sort="ascending"><button type="button" data-sort="name">Country</button></th>
      <th scope="col">{head[0]}</th><th scope="col">{head[1]}</th>
      <th scope="col"><button type="button" data-sort="v2025">{head[2]}</button></th>
      <th scope="col"><button type="button" data-sort="pos">Position</button></th>
      <th scope="col" class="since"><span class="sr-only">Date of the position</span></th>
    </tr></thead>
    <tbody>
{chr(10).join(body)}
    </tbody>
  </table>
  <button type="button" class="states-all" hidden>Show all {len(rows)} countries</button>
</div>"""


def _position_key():
    return "".join(
        f"<span>{_swatch(k)}{esc(config.POSITION_PLAIN[k] if k else 'Not yet reviewed')}</span>"
        for k in [*config.POSITION_CATEGORIES, ""])


def world_figure_html(rows, copy):
    reviewed = sum(1 for r in rows if r["p"])
    first = copy["captions"]["map"].replace("{reviewed}", str(reviewed))
    views = [("globe", "Globe"), ("map", "Flat map"), ("vote", "Votes"),
             ("position", "Positions"), ("matrix", "Votes and positions")]
    return f"""
<figure class="viz" id="viz-world">
  <div class="viz-controls">
    <div class="needs-js">{_segments("view", "View", views, "map")}</div>
    {finder_html(rows)}
  </div>
  <div class="viz-controls vote-tools needs-js" hidden>
    {_year_segments()}
    <label class="check"><input class="viz-movers" type="checkbox"> Highlight the countries that changed a vote</label>
  </div>
  <div class="viz-key key">{_position_key()}</div>
  <p class="viz-caption" aria-live="polite">{esc(first)}</p>
  <div class="viz-stage">{viz.static_map_svg(rows)}</div>
  <p class="viz-sources quiet">{esc(copy.get("source_vp", ""))} {MAP_CREDIT}</p>
</figure>"""


def strands_figure_html(copy):
    return f"""
<section id="paths">
  <h2>{esc(copy["strands_heading"])}</h2>
  <figure class="viz" id="viz-strands">
    <p class="viz-caption" aria-live="polite"></p>
    <label class="check needs-js"><input class="viz-movers" type="checkbox"> Show only the countries that changed a vote</label>
    <div class="viz-stage"></div>
    <div class="viz-key key"></div>
    <noscript><p>This chart needs JavaScript. The <a href="states.html">table of countries</a> has the same votes and positions.</p></noscript>
  </figure>
  <p id="states"><a class="button" href="states.html">See every country in a table</a></p>
</section>"""


def index_page(votes, content_states, preview, manifest=None):
    copy = load_viz_copy(preview, manifest)
    rows, _ = viz_payload(votes, content_states, preview, copy)
    findings = load_findings(preview, manifest)
    stats = finding_stats(votes, rows)
    copy = apply_findings(copy, findings, stats)
    rows, data_tag = viz_payload(votes, content_states, preview, copy)
    hero_num = (f'<p class="hero-num">{stats["lbiban"]} {esc(findings["hero_label"])}</p>'
                if findings else "")
    body = f"""
<svg class="viz-defs" width="0" height="0" aria-hidden="true"><defs>{viz_textures_svg()}</defs></svg>
<h1>{esc(OPENER_HEADLINE)}</h1>
{hero_num}
{world_figure_html(rows, copy)}
{strands_figure_html(copy)}
{data_tag}
"""
    return page(
        "Where every country stands",
        body,
        current="index.html",
        preview=preview,
        extra_scripts=viz_scripts(),
        extra_head=dataset_jsonld(),
        og_path="",
        description="Where every country stands on autonomous weapons, tracked as positions shift over time.",
    )


def states_page(votes, content_states, preview):
    """Every country in one sortable, filterable table. ?q= filters it and
    ?sort= orders it, so a view can be shared."""
    copy = load_viz_copy(preview)
    rows, _ = viz_payload(votes, content_states, preview, copy)
    n_reviewed = sum(1 for r in rows if r["p"])
    coverage_line = (f"Votes through 2025 cover all {len(rows)} UN member states. "
                     f"Positions have been reviewed for {n_reviewed} of them so far.")
    return page(
        copy["states_heading"], states_table_html(rows, coverage_line, copy),
        current="states.html", preview=preview,
        extra_scripts=f'<script defer src="{asset("", "js/viz.js")}"></script>',
        description="Every UN member state: its votes on the 2023, 2024 and 2025 autonomous weapons resolutions and the position this site has read.",
    )


def assembly_figure_html(copy):
    return f"""
<svg class="viz-defs" width="0" height="0" aria-hidden="true"><defs>{viz_textures_svg()}</defs></svg>
<figure class="viz" id="viz-assembly">
  <div class="viz-controls needs-js">
    {_year_segments()}
    {_segments("colour", "Color", [("vote", "Color by vote"), ("position", "Color by position")], "vote")}
    <div class="find"><label for="find-seat">Find a country</label>
    <input id="find-seat" type="search" autocomplete="off"><p role="status"></p></div>
  </div>
  <p class="viz-caption" aria-live="polite"></p>
  <div class="viz-stage"></div>
  <div class="viz-key key"></div>
  <noscript><p>This chart needs JavaScript. The lists below name every country's vote.</p></noscript>
  <p class="viz-sources quiet">{esc(copy.get("source_vp", ""))}</p>
</figure>"""

# ---------------------------------------------------------------------------
# Votes page
# ---------------------------------------------------------------------------

def _voters_fold(did, names, count):
    """A long group of voters, folded behind its size."""
    group = f"the {count} countries that {did}"
    return dossier_render.more(f"Show {group}", f"Hide {group}", f"<p>{names}</p>")


def _roster(label, names):
    return f"<h3>{esc(label)}</h3><p>{names or 'None'}</p>"


def pending_vote_section(p, votes, content_states, findings, preview):
    """One adopted resolution without its roll call: what the UN press release
    names, and what is not known, said as not known."""
    t = p["tally"]
    outside = 193 - sum(t.values())
    title = (findings["resolution_heading"].format_map(
        {"year": iso(p["adopted"])[:4], **t}) if findings else p["symbol"])
    release = (f'<a href="{esc(p["named_votes_source"])}">UN press release '
               f'{esc(p["named_votes_symbol"])}</a>')
    para = p.get("paragraph_shown")
    para_html = ""
    if para:
        yes, no, abstain = p["paragraph_votes"][para["key"]]
        para_html = (
            f'<p>{esc(para["lead"])} “{esc(para["quote"])}”. {esc(para["scope"])} '
            f'On that paragraph alone, {yes} countries voted in favor, {no} against and {abstain} abstained. '
            f'Those three numbers come from the <a href="{esc(p["tally_source"])}">UN\'s automatic '
            'transcript</a> of the meeting, which is not an official record.</p>')
    return f"""
<section class="res" id="{esc(dossier_render.pending_anchor(p))}">
  <h2>{esc(title)}{draft_chip(preview, p)}</h2>
  <p><a href="{esc(p["text_url"])}">Resolution {esc(p["symbol"])}</a>, {esc(p["title"])}, adopted {esc(iso(p["adopted"]))}</p>
  <p>This site can't show how every country voted yet. The {release} gives the count and the countries that voted No or abstained, but not the ones that voted Yes. Its count also leaves out {outside} of the 193 member states, and it doesn't say which.</p>
  <div class="roster">
  {_roster("No", _named_links(p["named_votes"]["N"], votes, content_states))}
  {_roster("Abstained", _named_links(p["named_votes"]["A"], votes, content_states))}
  </div>
  {para_html}
</section>
"""


def _short_title(title):
    """The UN dataset ends each title with " : resolution / adopted by the
    General Assembly", which the sentence around it already says."""
    return title.split(" : ")[0]


def votes_page(votes, content_states, preview, manifest=None):
    pending = load_pending_votes(preview, manifest)
    copy = load_viz_copy(preview)
    rows, _ = viz_payload(votes, content_states, preview, copy)
    findings = load_findings(preview)
    copy = apply_findings(copy, findings, finding_stats(votes, rows))
    _, data_tag = viz_payload(votes, content_states, preview, copy)
    sections = []
    for key, res in votes["resolutions"].items():
        groups = {v: [i for i, e in votes["states"].items() if e["votes"][key] == v] for v in "YNAX"}
        tally = res["tally"]
        title = (findings["resolution_heading"].format_map({
            "year": res["date"][:4], "yes": tally["yes"], "no": tally["no"],
            "abstain": tally["abstain"]}) if findings else res["symbol"])
        named = {v: _named_links(groups[v], votes, content_states) for v in "YNAX"}
        sections.append(f"""
<section class="res" id="res-{esc(key.replace("/", "-"))}">
  <h2>{esc(title)}</h2>
  <p><a href="{esc(res["undl_link"])}">Resolution {esc(res["symbol"])}</a>, {esc(_short_title(res["title"]))}, adopted {esc(res["date"])}</p>
  <div class="roster">
  {_roster("No", named["N"])}
  {_roster("Abstained", named["A"])}
  </div>
  <div class="mores">{_voters_fold("voted Yes", named["Y"], len(groups["Y"]))}{_voters_fold("did not vote", named["X"], len(groups["X"]))}</div>
</section>
""")
    later = "".join(
        f'<p>The General Assembly adopted a fourth resolution, {esc(p["symbol"])}, on '
        f'{dossier_render.long_date(p["adopted"])}. This site does not have every '
        "country's vote on it yet, so the chart below stops at 2025. "
        f'<a href="#{esc(dossier_render.pending_anchor(p))}">The count and the votes '
        'known so far</a> are at the end of this page.</p>\n' for p in pending)
    sections += [pending_vote_section(p, votes, content_states, findings, preview)
                 for p in pending]
    body = f"""
<h1>Recorded votes</h1>
<p>Three UN General Assembly resolutions on lethal autonomous weapons, 2023 to 2025, with every country's vote.</p>
{later}{assembly_figure_html(copy)}
{chr(10).join(sections)}
<p><a class="button" href="instruments.html">See who has signed what</a></p>
{data_tag}
"""
    return page("Votes", body, current="votes.html", preview=preview,
                extra_scripts=viz_scripts())


# ---------------------------------------------------------------------------
# Country pages
# ---------------------------------------------------------------------------


def draft_chip(preview, entry):
    return (
        '<span class="draft-chip">DRAFT</span>'
        if preview and not is_approved(entry)
        else ""
    )


def state_page(iso3, entry, votes, cs, sources, preview, manifest, eras=None,
               endorsements=None, sponsorships=None, coded=None, pending=(), search_note=None):
    """One country. tools/dossier_render.py holds the render; this wires the
    data and the manifest accounting."""
    endorsements = endorsements or []
    sponsorships = sponsorships or []
    if coded is None:
        coded = dossier_render.coded_states({iso3: cs}, votes, preview)
    name = cs.get("display_name") or display_from_un_name(entry["un_name"])
    for kind in ("position_codings", "shift_events"):
        for item in cs.get(kind, []):
            manifest["entries"].append(
                {"state": iso3, "kind": kind, "approved": is_approved(item),
                 "rendered": bool(preview or is_approved(item))}
            )
    if cs.get("doctrine"):
        manifest["entries"].append(
            {"state": iso3, "kind": "doctrine", "approved": is_approved(cs["doctrine"]),
             "rendered": bool(preview or is_approved(cs["doctrine"]))}
        )
    body = dossier_render.state_body(
        iso3, name, entry, votes, cs, sources, endorsements, sponsorships,
        coded, preview, config.UPDATED_THROUGH, eras=eras or [], pending=pending,
        search_note=search_note)
    return page(
        name, body, current="state", depth=1, preview=preview,
        og_path=f"state/{iso3}.html",
        description=f"{name}: recorded votes, position, pledges and papers signed, and national policy on autonomous weapons systems.",
        extra_head=f'<link rel="stylesheet" href="{asset("../", "css/dossier.css")}">',
        extra_scripts=f'<script src="{asset("../", "js/dossier.js")}" defer></script>',
    )


# ---------------------------------------------------------------------------
# Who has signed what: endorsement and co-sponsorship lists
# ---------------------------------------------------------------------------

COUNTRIES_TOPOJSON = config.DATA_SOURCE_DIR / "countries-110m.json"
ISO_NUMERIC_TABLE = config.DATA_DERIVED_DIR / "iso_numeric_alpha3.json"
MAP_CREDIT = "Shapes: Natural Earth via world-atlas (public domain). Equal Earth projection."


def _endorsed_rows(inst):
    return [r for r in inst.get("states") or []
            if isinstance(r, dict) and r.get("status") == "endorsed"]


def _named_links(iso3s, votes, content_states):
    named = sorted(
        (state_display_name(iso3, votes, content_states), iso3) for iso3 in iso3s
    )
    return ", ".join(
        f'<a href="state/{iso3}.html">{esc(name)}</a>' for name, iso3 in named
    )


def _flow(text):
    return esc(" ".join(str(text).split()))


def _name_notes(people):
    """Names that need a note of their own, each with its note."""
    return '<ul class="names">' + "".join(
        f'<li>{esc(name)}<br><span class="quiet">{_flow(note)}</span></li>'
        for name, note in people) + "</ul>"


def _fold(anchor, title, meta, body):
    """One row of a list of folded items; the whole row opens it."""
    return (f'<details id="{esc(anchor)}"><summary><span class="fold-t">{title}</span>'
            f'<span class="quiet">{esc(meta)}</span></summary><div class="fold-b">{body}</div></details>')


def endorsement_section(inst, votes, content_states, preview):
    # An instrument with a count but no names has an announcement, not a list.
    what = "Official list" if _endorsed_rows(inst) else "Official announcement"
    links = f'<a href="{esc(inst["list_source_url"])}">{what}</a>, as of {esc(iso(inst["list_as_of"]))}'
    if inst.get("list_source_archived"):
        links += f' (<a href="{esc(inst["list_source_archived"])}">archived copy</a>)'
    note = f' {_sentence(_flow(inst["date_note"]))}.' if inst.get("date_note") else ""
    parts = [f'<p>{links}.{note}</p>']
    rows = _endorsed_rows(inst)
    members = [r["iso3"] for r in rows if r["iso3"] in votes["states"]]
    others = [r for r in rows if r["iso3"] not in votes["states"]]
    if members:
        parts.append(f"<p>{_named_links(members, votes, content_states)}</p>")
    if others:
        parts.append("<h3>On the list, not UN member states</h3>" + _name_notes(
            (r.get("name_as_listed", r["iso3"]), r.get("non_member_note", "")) for r in others))
    if not rows and inst.get("display_note"):
        parts.append(f"<p>{_flow(inst['display_note'])}</p>")
    documented = [r for r in inst.get("states") or []
                  if isinstance(r, dict) and r.get("status") == "documented_non_endorsement"]
    if documented:
        parts.append("<h3>Attended and did not sign, by an official source</h3>" + _name_notes(
            (state_display_name(r["iso3"], votes, content_states)
             or r.get("name_as_listed", r["iso3"]), r.get("note", "")) for r in documented))
    meta = (f"{iso(inst['date'])}, {len(rows)} on the list" if rows
            else f"{iso(inst['date'])}, no list of names")
    return _fold(inst["id"], esc(inst["name"]) + draft_chip(preview, inst), meta, "".join(parts))


def sponsorship_section(rec, votes, content_states, preview):
    links = f'<a href="{esc(rec["url"])}">Document</a>'
    if rec.get("archived"):
        links += f' (<a href="{esc(rec["archived"])}">archived copy</a>)'
    members = rec.get("members") or []
    parts = [f"<p>{links}</p><p>{_named_links(members, votes, content_states)}</p>"]
    associates = rec.get("associates") or []
    if associates:
        parts.append("<h3>Associated with it as observers</h3><p>"
                     + _named_links(associates, votes, content_states) + "</p>")
    non_members = rec.get("non_members") or []
    if non_members:
        parts.append("<h3>Took part, not UN member states</h3>" + _name_notes(
            (nm.get("name_as_listed", nm.get("iso3", "")), nm.get("note", "")) for nm in non_members))
    count = f"{len(members)} countries" + (f" and {len(associates)} observers" if associates else "")
    return _fold(rec["instrument_id"], esc(rec["name"]) + draft_chip(preview, rec),
                 f"{iso(rec['date'])}, {count}", "".join(parts))


def instruments_grid(r_inst, r_rec, votes, content_states, labels=None):
    """Every country against every document with a named list: a filled mark
    where the country is on the official list, blank where it is not. Blank is
    never drawn as opposition. Documents published only as a count get no
    column (their own entry says why). Each column heading opens its document."""
    labels = labels or {}
    cols = []
    for inst in r_inst:
        rows = _endorsed_rows(inst)
        if rows:
            cols.append((inst["id"], inst["name"], iso(inst["date"]),
                         {r["iso3"] for r in rows}))
    for rec in r_rec:
        cols.append((rec["instrument_id"], rec["name"], iso(rec["date"]),
                     set(rec.get("members") or []) | set(rec.get("associates") or [])))
    if not cols:
        return ""
    head = "".join(
        f'<th scope="col"><a href="#{esc(cid)}">{esc(labels.get(cid) or name)}</a>'
        f'<span>{esc(date[:7])}</span></th>'
        for cid, name, date, _ in cols)
    body = []
    for name, iso3 in sorted((state_display_name(i, votes, content_states), i)
                             for i in votes["states"]):
        cells = "".join(
            '<td class="ig-c"><i class="ig-on" aria-hidden="true"></i>'
            '<span class="sr-only">listed</span></td>' if iso3 in listed
            else '<td class="ig-c"></td>'
            for _, _, _, listed in cols)
        body.append(f'<tr><th scope="row"><a href="state/{iso3}.html">{esc(name)}</a></th>{cells}</tr>')
    return f"""
<div class="ig-scroll" id="instrument-grid" tabindex="0" role="region" aria-label="Countries and the documents that list them">
<table class="ig-table">
<thead><tr><th scope="col">Country</th>{head}</tr></thead>
<tbody>
{chr(10).join(body)}
</tbody>
</table>
</div>
"""


def instruments_page(votes, content_states, endorsements, sponsorships,
                     preview, manifest):
    for inst in endorsements:
        manifest["entries"].append({
            "state": None,
            "kind": f"endorsement_instrument:{inst.get('id')}",
            "approved": is_approved(inst),
            "rendered": bool(preview or is_approved(inst)),
        })
    for rec in sponsorships:
        manifest["entries"].append({
            "state": None,
            "kind": f"sponsorship_record:{rec.get('instrument_id')}",
            "approved": is_approved(rec),
            "rendered": bool(preview or is_approved(rec)),
        })
    r_inst = [i for i in endorsements if preview or is_approved(i)]
    r_rec = [r for r in sponsorships if preview or is_approved(r)]
    if not r_inst and not r_rec:
        # The factual shell (prose-page pattern): the record is in review,
        # and the deploy artifact says so without leaking a single row.
        return shell_page(
            SIGNED_TITLE, "instruments.html",
            [
                "The lists of who signed each pledge and who co-sponsored each "
                "resolution appear here once the analyst of record approves them.",
                'Recorded votes are complete on the '
                '<a href="votes.html">votes page</a>.',
            ],
            preview,
        )
    labels = (load_findings(preview) or {}).get("instrument_labels") or {}
    folds = [endorsement_section(i, votes, content_states, preview) for i in r_inst] + [
        sponsorship_section(r, votes, content_states, preview) for r in r_rec]
    body = f"""
<h1>{SIGNED_TITLE}</h1>
<p>Every pledge, resolution, joint paper and statement this site tracks, with the countries on each official list. Not being on a list is not opposition.</p>
<a class="skip" href="#documents">Skip the table</a>
{instruments_grid(r_inst, r_rec, votes, content_states, labels)}
<section id="documents">
<h2>The documents</h2>
<div class="folds">{chr(10).join(folds)}</div>
</section>
"""
    return page(
        SIGNED_TITLE, body, current="instruments.html", preview=preview,
        description="Which countries signed each pledge on military AI, and which co-sponsored each resolution, paper and statement on autonomous weapons.",
    )


def world_topology():
    """world-atlas 1:110m with each country's ISO alpha-3 in its properties,
    so the globe can match shapes to states without a lookup at runtime."""
    topo = json.loads(COUNTRIES_TOPOJSON.read_text(encoding="utf-8"))
    table = json.loads(ISO_NUMERIC_TABLE.read_text(encoding="utf-8"))
    for g in topo["objects"]["countries"]["geometries"]:
        g["properties"] = {"i": table.get(str(g.get("id")), "")}
    return json.dumps(topo, separators=(",", ":"), sort_keys=True)

# ---------------------------------------------------------------------------
# Rubric and prose shells
# ---------------------------------------------------------------------------

def _sentence(text):
    return text[:1].upper() + text[1:]


def rubric_page(rubric, preview, states=None):
    if not (preview or is_approved(rubric)):
        body = f"""
<h1>The rubric</h1>
<p>The published rubric appears here once the analyst of record approves
it. As of {esc(config.UPDATED_THROUGH)}, the positions are in analyst review.</p>
"""
        return page("Rubric", '<article class="prose-page">' + body + '</article>', current="rubric.html", preview=preview)
    a, b = rubric.get("axis_a") or {}, rubric.get("axis_b") or {}
    cats = [f"<h3>{_swatch(code)}{esc(cat.get('label', ''))}</h3><p>{esc(cat.get('description', ''))}</p>"
            for code, cat in (a.get("categories") or {}).items()]
    tiers = [f"<h3>{esc(_sentence(config.CONFIDENCE_PLAIN[tier]))}</h3><p>{esc(text)}</p>"
             for tier, text in (b.get("tiers") or {}).items()]
    # The authorship rule decides how a whole bloc of countries is coded, so
    # every prose field in the block renders, in file order. An allowlist of
    # key names once dropped a load-bearing clause without a word.
    auth = rubric.get("instrument_authorship") or {}
    auth_html = ""
    if auth:
        auth_html = (f'<section id="instrument-authorship"><h2>{esc(auth.get("name", "Co-writing a draft treaty"))}</h2>'
                     + "".join(f"<p>{esc(v)}</p>" for k, v in auth.items()
                               if k != "name" and isinstance(v, str))
                     + "</section>")
    # Worked examples are the "re-derive it yourself" promise made concrete,
    # so each one links to the country page carrying the evidence.
    examples = []
    for ex in rubric.get("worked_examples") or []:
        iso3 = str(ex.get("state", ""))
        name = (states or {}).get(iso3, {}).get("display_name") or iso3
        head = (f'<a href="state/{esc(iso3)}.html">{esc(name)}</a>'
                if iso3 else "")
        examples.append(f"<h3>{head}</h3><p>{esc(ex.get('why', ''))}</p>")
    examples_html = ""
    if examples:
        examples_html = (
            '<section><h2>Worked examples</h2><p>Each of these is a reading you can check yourself. Follow the link and read the documents it rests on.</p>'
            + chr(10).join(examples) + "</section>"
        )
    # The one place where the codes in the data files meet their names.
    codes = "".join(f'<tr><th scope="row"><code>{esc(k)}</code></th><td>{esc(_sentence(v))}</td></tr>'
                    for k, v in [*config.POSITION_PLAIN.items(), *config.CONFIDENCE_PLAIN.items()])
    chip = '<span class="draft-chip">DRAFT</span>' if preview and not is_approved(rubric) else ""
    body = f"""
<h1>The rubric{chip}</h1>
<p>{esc(a.get("rules", ""))}</p>
<section><h2>What does the country want?</h2>
{chr(10).join(cats)}</section>
<section><h2>How sure is this site?</h2>
<p>{esc(b.get("rules", ""))}</p>
{chr(10).join(tiers)}</section>
{auth_html}
{examples_html}
<section id="codes"><h2>Codes in the data files</h2>
<table><thead><tr><th scope="col">Code</th><th scope="col">Name on this site</th></tr></thead><tbody>{codes}</tbody></table></section>
"""
    return page("Rubric", '<article class="prose-page">' + body + '</article>', current="rubric.html", preview=preview)


def shell_page(title, current, lines, preview):
    body = f"<h1>{esc(title)}</h1>\n" + "\n".join(f"<p>{line}</p>" for line in lines)
    return page(title, '<article class="prose-page">' + body + '</article>', current=current, preview=preview)


# ---------------------------------------------------------------------------
# Assets
# ---------------------------------------------------------------------------


FONT_FACES = """\
@font-face {
  font-family: "Newsreader";
  src: url("../assets/fonts/newsreader-var.woff2") format("woff2");
  font-weight: 400 700;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: "Newsreader";
  src: url("../assets/fonts/newsreader-italic-var.woff2") format("woff2");
  font-weight: 400 700;
  font-style: italic;
  font-display: swap;
}
"""


def tokens_css():
    pos_vars = "\n".join(
        f"  --pos-{code.lower().replace('-', '')}: {color};"
        for code, color in config.PALETTE["positions"].items()
        if color
    )
    return f"""{FONT_FACES}:root {{
  --ground: {config.PALETTE["ground"]};
  --ground-raise: #F1EDE4;
  --ink: {config.PALETTE["ink"]};
  --ink-soft: #55524C;
  --rule: #D9D3C6;
  --rule-faint: #E8E3D8;
  --integrity-red: {config.PALETTE["integrity_red"]};
{pos_vars}
  --font-display: "Newsreader", Georgia, "Times New Roman", serif;
  --font-data: system-ui, -apple-system, "Segoe UI", sans-serif;
}}
"""


def favicon_svg():
    """Ledger mark: three bands, one visibly broken. The break is the story."""
    ink = config.PALETTE["ink"]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" fill="{config.PALETTE["ground"]}"/>
<rect x="5" y="8" width="22" height="3.5" rx="1" fill="{ink}"/>
<rect x="5" y="14.5" width="12" height="3.5" rx="1" fill="{ink}"/>
<rect x="20" y="14.5" width="7" height="3.5" rx="1" fill="{ink}" fill-opacity="0.45"/>
<rect x="5" y="21" width="22" height="3.5" rx="1" fill="{ink}"/>
</svg>
"""


SITE_JS = """// Every page is complete without JavaScript. This opens the menu
// on a phone, and opens the folded item that an address points at.
(function () {
  "use strict";
  var button = document.querySelector(".menu-button"), nav = document.getElementById("site-nav");
  function menu(open) { nav.classList.toggle("open", open); button.setAttribute("aria-expanded", String(open)); }
  button.addEventListener("click", function () { menu(!nav.classList.contains("open")); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && nav.classList.contains("open")) { menu(false); button.focus(); }
  });
  function openTarget() {
    var el = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!el) return;
    for (var d = el.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
    el.scrollIntoView();
  }
  window.addEventListener("hashchange", openTarget);
  if (location.hash) openTarget();
})();
"""


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build(out_dir, preview=False):
    out = Path(out_dir)
    votes = load_votes()
    rubric, sources, content_states = load_content()
    manifest = {"mode": "preview" if preview else "deploy", "entries": []}
    global _conference_live
    conference = load_conference()
    _conference_live = bool(conference and (preview or is_approved(conference)))

    (out / "state").mkdir(parents=True, exist_ok=True)
    (out / "css").mkdir(exist_ok=True)
    (out / "js").mkdir(exist_ok=True)
    (out / "assets").mkdir(exist_ok=True)

    (out / "css" / "tokens.css").write_text(tokens_css(), encoding="utf-8", newline="\n")
    src_css = config.SITE_DIR / "css" / "site.css"
    if src_css.resolve() != (out / "css" / "site.css").resolve():
        shutil.copyfile(src_css, out / "css" / "site.css")
    src_fonts = config.SITE_DIR / "assets" / "fonts"
    if src_fonts.exists() and src_fonts.resolve() != (out / "assets" / "fonts").resolve():
        shutil.copytree(src_fonts, out / "assets" / "fonts", dirs_exist_ok=True)
    (out / "js" / "site.js").write_text(SITE_JS, encoding="utf-8", newline="\n")
    (out / "css" / "dossier.css").write_text(dossier_render.dossier_css(), encoding="utf-8", newline="\n")
    (out / "js" / "dossier.js").write_text(dossier_render.dossier_js(), encoding="utf-8", newline="\n")
    (out / "assets" / "favicon.svg").write_text(favicon_svg(), encoding="utf-8", newline="\n")

    # The figures: viz.js is a source file (like site.css), the topology is
    # world-atlas 1:110m with each shape tagged by ISO alpha-3.
    src_viz = config.SITE_DIR / "js" / "viz.js"
    if src_viz.resolve() != (out / "js" / "viz.js").resolve():
        shutil.copyfile(src_viz, out / "js" / "viz.js")
    (out / "assets" / "world.json").write_text(world_topology(), encoding="utf-8", newline="\n")
    endorsements = load_endorsements()
    sponsorships = load_sponsorships()
    for retired in ("board.js", "instruments.js"):
        (out / "js" / retired).unlink(missing_ok=True)

    # Every asset a page can link now exists on disk. Hash them before
    # rendering any page, so the links carry the version of the bytes actually
    # shipped. Conditional assets are written above for this reason: a page
    # rendered before its script exists would link an unversioned path.
    _record_asset_hashes(out)

    (out / "index.html").write_text(
        index_page(votes, content_states, preview, manifest),
        encoding="utf-8", newline="\n",
    )
    (out / "votes.html").write_text(
        votes_page(votes, content_states, preview, manifest), encoding="utf-8", newline="\n"
    )
    (out / "states.html").write_text(
        states_page(votes, content_states, preview), encoding="utf-8", newline="\n"
    )
    conf_path = out / "conference.html"
    if _conference_live:
        conf_path.write_text(
            conference_page(conference, content_states, votes, preview, manifest),
            encoding="utf-8", newline="\n")
    else:
        if conference:
            # Still recorded in the manifest, so the gate is auditable.
            conference_page(conference, content_states, votes, preview, manifest)
        if conf_path.exists():
            conf_path.unlink()
    (out / "instruments.html").write_text(
        instruments_page(votes, content_states, endorsements, sponsorships,
                         preview, manifest),
        encoding="utf-8", newline="\n",
    )
    (out / "rubric.html").write_text(
        rubric_page(rubric, preview, content_states), encoding="utf-8", newline="\n")
    pages = load_pages()
    (out / "methodology.html").write_text(
        prose_page(
            "methodology", pages,
            [
                "The full methodology write-up publishes after analyst approval.",
                "Until then: every coding on this site traces to a quoted, dated, "
                "linked primary source, and nothing renders without the analyst "
                "of record approving it. The site takes no position on whether "
                "autonomous weapons should be banned or regulated. It records "
                "who says what.",
            ],
            preview, manifest,
            blocks={"doctrine-coverage":
                    doctrine_coverage_table(content_states, preview),
                    "statements-read": statements_read_sentence(content_states, sources),
                    "archived-copies": archived_copies_sentence(
                        content_states, endorsements, sponsorships)},
        ),
        encoding="utf-8", newline="\n",
    )
    (out / "about.html").write_text(
        prose_page(
            "about", pages,
            [
                "Machine Politics records where every country stands on autonomous "
                "weapons: recorded votes, official statements, and national policy, "
                "tracked as they shift over time.",
                "The site takes no position on whether autonomous weapons should be "
                "banned or regulated. It records who says what.",
            ],
            preview, manifest,
        ),
        encoding="utf-8", newline="\n",
    )
    (out / "corrections.html").write_text(
        prose_page(
            "corrections", pages,
            [
                "The corrections policy publishes with the methodology. Data-"
                "integrity notices, and only they, render in red on this site.",
            ],
            preview, manifest,
        ),
        encoding="utf-8", newline="\n",
    )

    (out / "404.html").write_text(
        page(
            "Not on the record",
            "<h1>Not on the record.</h1>\n"
            "<p>No page exists at this address. Nothing was removed; corrections "
            "and superseded material stay visible by policy.</p>\n"
            '<p><a href="/states.html">See every country in a table</a></p>',
            current="", preview=preview, absolute=True,
        ),
        encoding="utf-8", newline="\n",
    )

    # Same gate as the instruments page: an unapproved list never reaches a
    # state page (found 2026-12-22; the manifest had said "not rendered").
    endorsements = [i for i in load_endorsements() if preview or is_approved(i)]
    sponsorships = [r for r in load_sponsorships() if preview or is_approved(r)]
    pending = load_pending_votes(preview)
    search_notes = load_search_notes(preview)
    coded = dossier_render.coded_states(content_states, votes, preview)
    for iso3, entry in votes["states"].items():
        cs = content_states.get(iso3, {})
        (out / "state" / f"{iso3}.html").write_text(
            state_page(iso3, entry, votes, cs, sources, preview, manifest,
                       eras=load_eras(iso3), endorsements=endorsements,
                       sponsorships=sponsorships, coded=coded, pending=pending,
                       search_note=search_notes.get(iso3)),
            encoding="utf-8", newline="\n",
        )

    write_discovery_files(out, votes, content_states, preview)

    manifest["unapproved_rendered"] = sum(
        1 for e in manifest["entries"] if e["rendered"] and not e["approved"]
    )
    (out / "build_manifest.json").write_text(
        json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8", newline="\n"
    )
    assert_deploy_clean(manifest, preview)
    return manifest


SITE_URL = f"https://{config.SITE_DOMAIN}/"
STATIC_PAGES = ["", "states.html", "votes.html", "instruments.html", "rubric.html",
                "methodology.html", "about.html", "corrections.html"]


def dataset_jsonld():
    """schema.org Dataset for the home page, so search engines and agents can
    cite the record. The text reuses the approved site description."""
    data = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": config.SITE_NAME,
        "description": ("Where every country stands on autonomous weapons: recorded "
                        "votes, official statements, and national policy, tracked "
                        "as they shift over time."),
        "url": SITE_URL,
        "creator": {"@type": "Person", "name": "Walker Robinson",
                    "url": "https://walker-robinson.com"},
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "isAccessibleForFree": True,
        "spatialCoverage": "UN member states",
        "dateModified": config.UPDATED_THROUGH,
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": SITE_URL + "data/positions.csv"},
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": SITE_URL + "data/positions.json"},
        ],
    }
    return ('<script type="application/ld+json">'
            + json.dumps(data, ensure_ascii=False, sort_keys=True) + "</script>")


def position_rows(votes, content_states, preview):
    """Every position reading that renders, one row per reading, oldest first
    per state. Votes are left out: they are UN data under the UN's own terms,
    and the repository's data/ directory carries them."""
    rows = []
    for iso3 in sorted(votes["states"]):
        cs = content_states.get(iso3, {})
        name = cs.get("display_name") or display_from_un_name(votes["states"][iso3]["un_name"])
        codings = sorted((c for c in cs.get("position_codings", [])
                          if preview or is_approved(c)), key=lambda c: iso(c["as_of"]))
        current = current_position(cs, preview)
        for c in codings:
            rows.append({
                "iso3": iso3,
                "state": name,
                "code": c["code"],
                "position": config.POSITION_PLAIN[c["code"]],
                "confidence": c.get("confidence") or "",
                "as_of": iso(c["as_of"]),
                "current": c is current,
                "page": f"{SITE_URL}state/{iso3}.html",
                "sources": " ".join(dict.fromkeys(
                    e["url"] for e in c.get("evidence") or [] if e.get("url"))),
            })
    return rows


def write_discovery_files(out, votes, content_states, preview):
    """sitemap.xml, robots.txt, the IndexNow key, llms.txt and the CC BY position download.
    Deterministic, with no build timestamps, so the freshness gate holds."""
    out = Path(out)
    pages = list(STATIC_PAGES)
    if (out / "conference.html").exists():
        pages.insert(1, "conference.html")
    pages += [f"state/{iso3}.html" for iso3 in sorted(votes["states"])]
    urls = "".join(
        f"  <url><loc>{SITE_URL}{p}</loc><lastmod>{config.UPDATED_THROUGH}</lastmod></url>\n"
        for p in pages)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + urls + "</urlset>\n", encoding="utf-8", newline="\n")
    (out / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\n",
        encoding="utf-8", newline="\n")
    # IndexNow key file: lets Bing and other IndexNow engines verify that
    # submissions for this host come from its owner.
    (out / f"{config.INDEXNOW_KEY}.txt").write_text(config.INDEXNOW_KEY, encoding="utf-8", newline="\n")

    rows = position_rows(votes, content_states, preview)
    (out / "data").mkdir(exist_ok=True)
    cols = ["iso3", "state", "code", "position", "confidence", "as_of", "current",
            "page", "sources"]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**r, "current": "yes" if r["current"] else "no"})
    (out / "data" / "positions.csv").write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    payload = {
        "name": f"{config.SITE_NAME}: position readings",
        "license": "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/",
        "credit": f"{config.SITE_NAME}, Walker Robinson, {SITE_URL}",
        "updated_through": config.UPDATED_THROUGH,
        "note": ("Positions as read by this site from each country's own words. "
                 "A country with no row has not been reviewed yet. Vote data is "
                 "not included; it is UN data under the UN's terms."),
        "codes": config.POSITION_CATEGORIES,
        "rows": rows,
    }
    (out / "data" / "positions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")

    listing = "\n".join(f"- [{label}]({SITE_URL}{href})" for href, label in [*nav_items(), *FOOT_PAGES]
                        if href not in ("index.html", "methodology.html", "states.html"))
    (out / "llms.txt").write_text(
        f"# {config.SITE_NAME}\n\n"
        "> Where every country stands on autonomous weapons: recorded votes, "
        "official statements, and national policy, tracked as they shift over "
        "time. Every position links to a dated source.\n\n"
        "The site takes no position on whether autonomous weapons should be "
        "banned or regulated. It records who says what.\n\n"
        f"## Pages\n\n- [Home: world map and vote paths]({SITE_URL})\n"
        f"- [The table of countries]({SITE_URL}states.html)\n"
        f"- [Methodology]({SITE_URL}methodology.html)\n"
        + listing + "\n"
        f"- Country pages: {SITE_URL}state/ISO3.html (ISO 3166-1 alpha-3 code, for example USA)\n\n"
        "## Data\n\n"
        f"- [Positions, CSV]({SITE_URL}data/positions.csv) (CC BY 4.0)\n"
        f"- [Positions, JSON]({SITE_URL}data/positions.json) (CC BY 4.0)\n"
        "- Votes: https://github.com/wrobinson127/machine-politics (UN terms, non-commercial)\n",
        encoding="utf-8", newline="\n")


def assert_deploy_clean(manifest, preview):
    """A deploy artifact carrying unapproved content is a refusal, not a
    warning (invariant 1)."""
    if not preview and manifest["unapproved_rendered"]:
        raise SystemExit("deploy build rendered unapproved content; refusing")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true",
                        help="render unapproved content behind a DRAFT banner "
                             "into .scratch/preview/ (never deployed)")
    parser.add_argument("--out", default=None, help="override output directory")
    args = parser.parse_args()
    if args.out:
        out = Path(args.out)
    elif args.preview:
        out = config.REPO_ROOT / ".scratch" / "preview"
    else:
        out = config.SITE_DIR
    manifest = build(out, preview=args.preview)
    print(
        f"built {manifest['mode']} site at {out}: "
        f"{len(list((Path(out) / 'state').glob('*.html')))} state pages, "
        f"{manifest['unapproved_rendered']} unapproved entries rendered"
    )


if __name__ == "__main__":
    main()
