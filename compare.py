"""IssueTwin. TripMate comparison and benchmark. Run python compare.py --check."""
import csv
import io
import sys
from html import escape

from db import DB, DEMO, demo, read
from search import tokens
from semantic import EXAMPLE, NAME, encode, load


# These demonstration queries are kept out of the 20-case comparison below.
EXAMPLES = {
    "Double charge": (EXAMPLE, 101),
    "Missing payment": ("My money disappeared when I connected back to the internet", 130),
    "Password reset": ("I forgot my password but never received a recovery email", 105),
    "PDF crash": ("The application closes when I download a PDF containing emojis", 103),
}

# One hand-written paraphrase per target. The searchable corpus contains titles only.
CASES = {
    106: "When someone leaves our group the old bills get divided differently.",
    107: "I have to sign in every single time I launch TripMate.",
    108: "Why is the picture of my bill turned 90 degrees after I attach it?",
    109: "After flying abroad yesterday's purchase shows up a day too early.",
    110: "I removed a holiday but a reload brings it right back.",
    111: "Dividing Rs 100 evenly between three friends leaves the sum one paisa short.",
    112: "I accidentally pressed save twice and now I have two copies of my holiday.",
    113: "The final entry is missing from the spreadsheet I exported as CSV.",
    114: "I paid everything off but still look overdue in red until I close and reopen the app.",
    115: "I cannot read how much I spent when the dark theme is enabled.",
    116: "Typing ANEEK instead of aneek finds nobody in my group.",
    117: "I corrected who covered dinner but everyone still owes the original person.",
    118: "An out of date invitation does nothing and gives me no explanation.",
    119: "A lengthy holiday title covers the pencil icon so I cannot edit.",
    120: "The app stops responding while I attach a high resolution photo of the bill.",
    121: "The graph for this month displays a dollar sign instead of rupees.",
    122: "Editing the memo on a bill wipes out our custom 60/40 allocation.",
    123: "Searching my current holidays also lists one I put in the archive.",
    124: "I paid my share yesterday and got a message asking me to pay again.",
    125: "I hit back while adding a bill and all my work vanished without a prompt.",
}
METHODS = ("Keyword", "Semantic", "Hybrid")


def reports():
    # Use the existing database. A clean clone can rebuild it from demo.csv.
    return read(DEMO) if DB.exists() else demo()


def rank(rows, scores):
    triples = [(n, t, float(s)) for (n, t), s in zip(rows, scores, strict=True)]
    return sorted(triples, key=lambda item: (-item[2], item[0]))


def compare(query, rows, similarities):
    """Use the same Jaccard and cosine formulas as search.py and semantic.py.

    Those helpers return only three results. Here we rank the whole collection
    before combining lists so a candidate below rank three still gets a vote.
    """
    words = tokens(query)
    jaccard = []
    for _, title in rows:
        other = tokens(title)
        jaccard.append(len(words & other) / max(1, len(words | other)))
    lexical = [hit for hit in rank(rows, jaccard) if hit[2] > 0]
    semantic = rank(rows, similarities)

    # Reciprocal rank fusion (RRF). Missing items contribute zero.
    combined = {n: 0.0 for n, _ in rows}
    for ranking in (lexical, semantic):
        for position, (n, _, _) in enumerate(ranking, start=1):
            combined[n] += 1 / (60 + position)
    hybrid = rank(rows, (combined[n] for n, _ in rows))
    return dict(zip(METHODS, (lexical, semantic, hybrid)))


def evaluate(rows, model, matrix):
    available = {n for n, _ in rows}
    if not CASES.keys() <= available:
        raise ValueError("The evaluation requires the original demo issues 106 through 125.")
    # Query vectors are created separately. Never append them to the issue matrix.
    similarities = encode(model, list(CASES.values())) @ matrix.T
    records = []
    for (expected, query), scores in zip(CASES.items(), similarities, strict=True):
        rankings = compare(query, rows, scores)
        record = {"Expected": expected, "Query": query}
        for name, ranking in rankings.items():
            ids = [n for n, _, _ in ranking]
            record[name] = ids.index(expected) + 1 if expected in ids else None
        records.append(record)
    return records


def summary(records):
    values = []
    for method in METHODS:
        entry = {"Method": method}
        for k in (1, 5):
            hits = sum(r[method] is not None and r[method] <= k for r in records)
            entry[f"Hit@{k}"] = f"{hits}/{len(records)} ({hits / len(records):.0%})"
        values.append(entry)
    return values


def csv_results(records):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(records[0]))
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue()


def check():
    rows = reports()
    model = load()
    matrix = encode(model, [title for _, title in rows])
    print("Issue matrix", matrix.shape)
    for label, (query, target) in EXAMPLES.items():
        result = compare(query, rows, matrix @ encode(model, [query])[0])
        print(label, "target", target)
        for name, hits in result.items():
            print(name, [n for n, _, _ in hits[:5]])
    for item in summary(evaluate(rows, model, matrix)):
        print(item)


# The same layout is used for every method. Escape every report title.
STYLE = """
<style>
.it-banner,.it-card,.it-method,.it-empty{box-sizing:border-box;font-family:inherit}
.it-banner{background:linear-gradient(112deg,#0d234c,#123977);color:#fff;
 padding:24px 30px;border-radius:17px;margin:0 0 4px}
.it-brand{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;
 gap:12px;font-size:14px;color:#d5e5ff}
.it-brand strong{position:relative;padding-left:37px;font-size:21px;color:#fff;letter-spacing:-.6px}
.it-brand strong:before,.it-brand strong:after{content:"";border:3px solid #81ebd4;
 border-radius:50%;position:absolute;width:19px;height:19px;top:5px;left:0;box-sizing:border-box}
.it-brand strong:after{left:10px;border-color:white}
.it-heading{font-weight:650;font-size:clamp(23px,3.8vw,37px);letter-spacing:-1px;
 margin:20px 0 5px;line-height:1.17}
.it-caption{font-size:15px;color:#d5e5ff}
.it-method{margin:2px 0 12px;border-top:3px solid var(--ink);padding-top:10px}
.it-method strong{font-size:19px;font-weight:650}
.it-method small{display:block;opacity:.78;margin-top:2px;font-size:13px}
.it-card,.it-empty{font-size:15px;background:#fff;color:#142644;border:1px solid #d8e0eb;
 border-radius:12px;padding:15px;margin-bottom:10px;overflow-wrap:anywhere}
.it-card:first-of-type{box-shadow:0 2px 4px #192b4b08}
.it-card.it-first{background:var(--tint);border-color:var(--ink)}
.it-meta{display:flex;justify-content:space-between;gap:8px;align-items:center;
 font:600 13px ui-monospace,Consolas,monospace;color:var(--ink);flex-wrap:wrap}
.it-title{margin:10px 0 6px;font-weight:600;line-height:1.4}
.it-note{font-size:13px;color:#4b617d;line-height:1.4}
.it-empty{color:#4b617d;border-style:dashed}
</style>
"""
DESIGN = {
    "Keyword": ("#2355b5", "#f0f5ff", "Jaccard · shared words"),
    "Semantic": ("#006b60", "#e8faf4", "MiniLM · cosine similarity"),
    "Hybrid": ("#6943ae", "#f6f1ff", "Reciprocal rank fusion"),
}


def result_column(name, rankings, query, limit):
    ink, tint, subtitle = DESIGN[name]
    parts = [f'<div style="--ink:{ink};--tint:{tint}">',
             f'<div class="it-method"><strong>{name}</strong><small>{subtitle}</small></div>']
    for pos, (number, title, score) in enumerate(rankings[name][:limit], 1):
        evidence = sorted(tokens(query) & tokens(title))
        if name == "Hybrid":
            sources = []
            for method in ("Keyword", "Semantic"):
                place = next((i for i, hit in enumerate(rankings[method], 1)
                              if hit[0] == number), None)
                sources.append(f"{method} " + (f"rank {place}" if place else "unranked"))
            note = " · ".join(sources)
        else:
            note = "Shared words · " + ", ".join(evidence) if evidence else "No shared words"
        first = " it-first" if pos == 1 else ""
        value = f"{score:.5f}" if name == "Hybrid" else f"{score:.3f}"
        parts.append(f'<div class="it-card{first}">'
                     f'<div class="it-meta"><span>{pos:02d} &nbsp; #{number}</span>'
                     f'<span>{value}</span></div><div class="it-title">{escape(title)}</div>'
                     f'<div class="it-note">{escape(note)}</div></div>')
    if len(rankings[name]) < limit:
        parts.append('<div class="it-empty">No other reports share words with this query.</div>'
                     if rankings[name] else '<div class="it-empty">No shared words found.</div>')
    return "".join(parts) + "</div>"


def website():
    import streamlit as st

    st.set_page_config(page_title="IssueTwin · Issue search", layout="wide")
    st.html(STYLE)
    rows = reports()
    if not rows:
        st.warning("The demo collection is empty. Run python db.py to load the sample reports.")
        st.stop()

    st.html(f"""<div class="it-banner">
        <div class="it-brand"><strong>IssueTwin</strong>
        <span>TripMate &nbsp; / &nbsp; {len(rows)} synthetic reports</span></div>
        <div class="it-heading">Has someone reported this issue?</div>
        <div class="it-caption">Compare possible duplicates and check what happened in each report.</div>
        </div>""")

    # Each session owns its model. Rebuild vectors only if the ordered titles change.
    @st.cache_data(show_spinner=False, max_entries=4)
    def index(titles, model_name, _model):
        return encode(_model, list(titles))

    @st.cache_data(show_spinner=False, max_entries=4)
    def benchmark(data, cases, model_name, _model, _matrix):
        return evaluate(data, _model, _matrix)

    def get_model():
        try:
            with st.spinner("Preparing MiniLM and the issue index…"):
                if "encoder" not in st.session_state:
                    st.session_state.encoder = load()
                model = st.session_state.encoder
                matrix = index(tuple(t for _, t in rows), NAME, model)
                return model, matrix
        except Exception as err:
            st.error(f"MiniLM could not start ({type(err).__name__}). "
                     "Check your connection and run semantic.py with this same Python environment.")
            st.stop()

    mode = st.radio("View", ["Search", "Benchmark", "Reports"], horizontal=True,
                    label_visibility="collapsed")
    if mode == "Reports":
        st.subheader("TripMate issue titles")
        term = st.text_input("Filter by number or title").strip().casefold().lstrip("#")
        selected = [{"Issue": f"#{n}", "Title": title} for n, title in rows
                    if term in str(n) or term in title.casefold()]
        if selected:
            st.dataframe(selected, hide_index=True, width="stretch")
        else:
            st.info("No titles match this filter.")
        return

    if mode == "Benchmark":
        st.subheader("How often did the intended report appear?")
        st.write(f"{len(CASES)} hand-written queries, one expected title each, searched against "
                 f"{len(rows)} synthetic reports. The four example buttons use separate issues.")
        st.caption("Hit@1 counts first-place matches. Hit@5 counts any match in the first five.")
        model, matrix = get_model()
        try:
            with st.spinner("Ranking the test queries…"):
                records = benchmark(rows, CASES, NAME, model, matrix)
        except ValueError as err:
            st.warning(str(err))
            return
        st.dataframe(summary(records), hide_index=True, width="stretch")
        st.caption("All test queries have a known match. This small test cannot measure false "
                   "alarms on brand-new problems or predict performance on GitHub.")
        st.download_button("Download ranks as CSV", csv_results(records),
                           "issuetwin-ranks.csv", "text/csv")
        with st.expander("Inspect all test queries"):
            st.write("Each method column shows the position of the expected issue. A blank means it was unranked.")
            st.dataframe(records, hide_index=True, width="stretch")
        return

    def choose(text):
        st.session_state.description = text

    if "description" not in st.session_state:
        choose(EXAMPLE)
    with st.form("issue-search", border=False):
        entry, action = st.columns([5, 1], vertical_alignment="bottom")
        with entry:
            typed = st.text_input("Describe an issue", key="description", max_chars=350,
                                  placeholder="What went wrong? Include the symptom and trigger.")
        with action:
            st.form_submit_button("Search", type="primary", width="stretch")
    with st.container(horizontal=True):
        for label, (text, _) in EXAMPLES.items():
            st.button(label, on_click=choose, args=(text,))
    query = typed.strip()
    if not tokens(query):
        st.info("Type an English description or choose an example above.")
        return

    model, matrix = get_model()
    scores = matrix @ encode(model, [query])[0]
    rankings = compare(query, rows, scores)
    target = next((n for text, n in EXAMPLES.values() if query == text), None)
    if target is not None:
        st.caption(f"Example target  ·  #{target}  ·  {dict(rows).get(target, 'Unavailable')}")
    limit = st.radio("Results per method", [3, 5], horizontal=True,
                     format_func=lambda k: f"Top {k}", label_visibility="collapsed")
    for column, name in zip(st.columns(3), METHODS):
        with column:
            st.html(result_column(name, rankings, query, limit))
    st.caption("Compare ranks across methods. Scores have different scales and do not represent probabilities.")
    with st.expander("How do the three searches work?"):
        st.write("Keyword counts shared words and divides by all distinct words. Zero-overlap titles are omitted.")
        st.write("Semantic compares the direction of the query's 384 numbers with each title vector. "
                 "Shared words are displayed for inspection and do not explain the model's decision.")
        st.write("Hybrid adds 1 / (60 + rank) for each list where a report appears. "
                 "A weak keyword match can move a worse report to the top.")
        st.write("Even an unrelated query can have a closest vector. Verify each suggestion yourself.")


if __name__ == "__main__":
    if "--check" in sys.argv:
        check()
    else:
        website()
