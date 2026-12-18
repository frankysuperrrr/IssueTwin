"""Search a local index and optionally add public GitHub results."""
import sqlite3
from html import escape
from urllib.error import HTTPError

import streamlit as st

from compare import DESIGN, METHODS, STYLE, rank
from db import DB, demo, read, replace
from github_api import REPO, fetch, github_titles
from search import tokens
from semantic import NAME, encode, load


@st.cache_data(show_spinner=False, max_entries=3)
def index_titles(titles, model_name, _model):
    return encode(_model, list(titles))


def cards(method, ranked, limit):
    ink, tint, subtitle = DESIGN[method]
    parts = [f'<div style="--ink:{ink};--tint:{tint}">',
             f'<div class="it-method"><strong>{method}</strong><small>{subtitle}</small></div>']
    for rank, (number, title, score) in enumerate(ranked[:limit], 1):
        url = f"https://github.com/{REPO}/issues/{int(number)}"
        first = " it-first" if rank == 1 else ""
        parts.append(f'<div class="it-card{first}">'
                     f'<div class="it-meta"><span>{rank:02d} &nbsp; #{number}</span>'
                     f'<span>{score:.6f}</span></div>'
                     f'<div class="it-title">{escape(title)}</div>'
                     f'<a style="color:{ink};font-size:14px" href="{url}" target="_blank" '
                     f'rel="noopener noreferrer">Open #{number} on GitHub ↗</a></div>')
    if not ranked:
        parts.append('<div class="it-empty">No matching words.</div>')
    return "".join(parts) + "</div>"


# Preserve words like "not" and "without", which can change a symptom.
STOP = set("a an and are as at be by do does for from got has have i if in is it its me my of on or the this to was when whenever while with".split())


def terms(text):
    return tokens(text) - STOP


def shortlist(query, rows, similarities):
    """Conservative starting rule for title search, not a calibrated classifier."""
    q = terms(query)
    kept, overlaps, cosines = [], [], []
    for row, sim in zip(rows, similarities, strict=True):
        title = terms(row[1])
        common = q & title
        if not title or not q:
            continue
        # Keep an exact token set, at least two meaningful matches, a single
        # match with semantic support, or a strong meaning-only candidate.
        if (q == title or len(common) >= 2 or (common and sim >= 0.35) or sim >= 0.50):
            kept.append(row)
            overlaps.append(len(common) / len(q | title))
            cosines.append(sim)
    lexical = [r for r in rank(kept, overlaps) if r[2] > 0]
    semantic = rank(kept, cosines)
    points = {n: 0.0 for n, _ in kept}
    for ranking in (lexical, semantic):
        for position, (number, _, _) in enumerate(ranking, 1):
            points[number] += 1 / (60 + position)
    hybrid = rank(kept, [points[n] for n, _ in kept])
    return dict(zip(METHODS, (lexical, semantic, hybrid)))


def choose(description):
    st.session_state.issue_text = description


def render():
    st.set_page_config(page_title="IssueTwin · GitHub search", layout="wide")
    st.html(STYLE)
    st.html(f"""<div class="it-banner"><div class="it-brand"><strong>IssueTwin</strong>
        <span>GitHub &nbsp; / &nbsp; {REPO}</span></div>
        <div class="it-heading">Has someone reported this in VS Code?</div>
        <div class="it-caption">Check recent issues first. Widen the search if nothing fits.</div></div>""")
    if not DB.exists():
        demo()
    recent = read(REPO)[::-1]
    if not recent:
        st.info("Start with Refresh recent issues, or open TripMate demo and benchmark for a built-in example.")
    with st.expander(f"Browse or refresh the {len(recent)} saved GitHub titles", expanded=not recent):
        if st.button("Refresh recent issues"):
            try:
                replace(REPO, fetch())
                st.rerun()
            except (OSError, ValueError, sqlite3.Error) as err:
                st.warning(f"Refresh failed ({type(err).__name__}). Existing titles are unchanged.")
        if recent:
            st.selectbox("Saved title", [title for _, title in recent], key="pick")
            st.button("Try this title", on_click=lambda: choose(st.session_state.pick))

    with st.form("local", border=False):
        box, action = st.columns([5, 1], vertical_alignment="bottom")
        with box:
            text = st.text_input("Describe the issue", key="issue_text", max_chars=350,
                                 placeholder="What happened and what were you doing?")
        with action:
            st.form_submit_button("Search", type="primary", width="stretch")
    with st.container(horizontal=True):
        for label, example in [("Terminal", "The integrated terminal freezes when I run a command"),
                               ("Git clone", "Git clone is failing on Windows 11"),
                               ("Full screen", "F11 does not switch to fullscreen in the agents window"),
                               ("Suggestions", "Autocomplete suggestions disappear while typing"),
                               ("Extensions", "An extension stopped loading after the update")]:
            st.button(label, on_click=choose, args=(example,))
    query = text.strip()
    if not terms(query):
        st.info("Select an example or describe a specific symptom in English.")
        return

    # Extra results belong to this query and session only. Keep SQLite and the
    # benchmark untouched so searching one subject cannot replace saved titles.
    if st.session_state.get("last_query") != query:
        st.session_state.last_query = query
        st.session_state.extra = []
        st.session_state.partial = False
        st.session_state.public_terms = ""
    examples = "terminal freeze" if "terminal" in terms(query) else "git clone"
    with st.form("widen"):
        st.write("**Search beyond the saved titles**")
        st.caption("Only these keywords go to GitHub when you click Search GitHub. "
                   "Use public keywords only. Up to 30 additional titles are compared on the app server.")
        box, action = st.columns([4, 1], vertical_alignment="bottom")
        with box:
            keywords = st.text_input("Public keywords", key="public_terms", max_chars=80,
                                     placeholder=f"Example: {examples}")
        with action:
            requested = st.form_submit_button("Search GitHub", width="stretch")
    if requested:
        try:
            if not terms(keywords):
                raise ValueError("Include a specific term such as terminal.")
            with st.spinner("Searching public VS Code issue titles…"):
                extra, partial = github_titles(keywords)
            st.session_state.extra = extra
            st.session_state.partial = partial
            if not extra:
                st.info("GitHub returned no titles for those words. Try fewer terms.")
        except (OSError, ValueError) as err:
            detail = f"HTTP {err.code}" if isinstance(err, HTTPError) else str(err)
            st.warning(f"Could not fetch more issues ({detail}). Previous results remain available.")
    extra = st.session_state.extra
    if st.session_state.partial:
        st.warning("GitHub returned an incomplete result set.")
    rows = list({**dict(recent), **dict(extra)}.items())
    st.caption(f"Searching {len(rows)} unique titles · {len(recent)} saved · {len(rows) - len(recent)} added")
    if not rows:
        st.info("Refresh the recent issues or search GitHub above.")
        return
    try:
        with st.spinner("Comparing titles with MiniLM…"):
            if "encoder" not in st.session_state:
                st.session_state.encoder = load()
            model = st.session_state.encoder
            matrix = index_titles(tuple(t for _, t in rows), NAME, model)
            sims = matrix @ encode(model, [query])[0]
    except Exception as err:
        st.error(f"MiniLM could not run ({type(err).__name__}). Check semantic.py in this environment.")
        return
    results = shortlist(query, rows, sims)
    if not results["Semantic"]:
        st.info("No close title match in this set. Try a shorter phrase in Search GitHub above. "
                "A related issue may exist elsewhere.")
    else:
        limit = st.radio("Results per method", [3, 5], format_func=lambda k:f"Top {k}", horizontal=True)
        for col, method in zip(st.columns(3), METHODS):
            with col:
                st.html(cards(method, results[method], limit))
    with st.expander("How the shortlist works"):
        st.write("We ignore common filler words and empty titles. We keep an exact word set, two shared "
                 "terms, one shared term with cosine at least 0.35, or cosine at least 0.50. "
                 "These experimental rules can miss duplicates and let unrelated reports through. "
                 "Review the source before deciding. The TripMate benchmark still tests the original methods.")
