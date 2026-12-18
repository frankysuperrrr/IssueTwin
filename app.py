"""Run with python -m streamlit run app.py."""
import re
from html import escape

import streamlit as st

import discussion as thread
from compare import STYLE, website
from github_api import REPO
from github_search import render
from semantic import load
from summary import summarize


def summary_for(packet):
    """Reuse this session's local model and recompute only after a fresh load."""
    if "brief" not in st.session_state:
        if "encoder" not in st.session_state:
            st.session_state.encoder = load()
        issue, comments, _ = packet
        st.session_state.brief = summarize(issue, comments, st.session_state.encoder)
    return st.session_state.brief


def display_summary(packet, url):
    _, comments, warning = packet
    st.subheader("AI summary")
    if warning:
        st.warning(warning)
    try:
        with st.spinner("Selecting passages with MiniLM…"):
            selected = summary_for(packet)
    except Exception as exc:
        # Keep the report and original comments available if model loading fails.
        st.warning(f"MiniLM is unavailable ({type(exc).__name__}). Read the sources below.")
        return
    blocks = []
    for p in selected:
        source = url + (f"#issuecomment-{p.comment}" if p.comment else "")
        label = "Original report" if not p.comment else "Original comment"
        if p.author:
            label += " · @" + p.author
        # Treat all GitHub content as untrusted text. Build our own source links.
        excerpt = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escape(p.text))
        blocks.append(f"""<section class="brief-item">
            <div class="brief-label">{p.kind}</div><div>{excerpt}</div>
            <a href="{source}" target="_blank" rel="noopener noreferrer">{escape(label)} ↗</a>
            </section>""")
    if blocks:
        st.html('<div class="brief-grid">' + "".join(blocks) + "</div>")
    if not any(p.kind != "Symptom" for p in selected):
        if not comments:
            st.info("No reply was available to summarize. No clear workaround was identified in the report.")
        else:
            st.info("No clear workaround or fix stood out. Check the full discussion below.")
    st.caption("MiniLM selected excerpts from this issue. Check each suggestion against your "
               "version and setup before trying it. A closed issue alone does not verify a fix.")


def display_thread(number, packet):
    issue, comments, _ = packet
    url = f"https://github.com/{REPO}/issues/{number}"
    title = escape(issue.get("title") or "Untitled issue")
    count = int(issue.get("comments") or 0)
    state = (issue.get("state") or "unknown").capitalize()
    reason = (issue.get("state_reason") or "").replace("_", " ")
    if reason:
        state += f" ({reason})"
    st.caption(f"#{number}   ·   {state}   ·   {len(comments)} of {thread.comment_count(count)} "
               f"loaded   ·   Updated {(issue.get('updated_at') or '')[:10]}")
    st.html(f'<h3 style="margin:0;padding:0;overflow-wrap:anywhere">{title}</h3>')
    display_summary(packet, url)

    # Keep the related reports next to the source, even on a very wide display.
    body = issue.get("body") or ""
    with st.container(horizontal=True):
        st.link_button(f"Open #{number} on GitHub ↗", url)
        for ref in thread.references(body, number):
            st.button(f"Load #{ref}", on_click=thread.follow_reference, args=(ref,),
                      help="This issue was mentioned in the original report.")
    with st.expander("Read the full report"):
        st.text(body or "No description supplied.")
    if comments:
        with st.expander(f"Browse {thread.comment_count(len(comments))}, newest first"):
            for comment in reversed(comments):
                thread.show_comment(comment, url, comment.get("body") or "No text supplied.")
    with st.expander("How does the summary work?"):
        st.write("IssueTwin looks for short passages about a symptom, workaround or fix. "
                 "It skips bot posts, quoted lines, code blocks and many unsuccessful attempts. "
                 "MiniLM compares each candidate with the issue title and a question about its "
                 "category. The strongest passage in each category keeps its source link.")
        st.write("Only this issue and up to its latest 100 comments are considered. "
                 "The English matching rules can miss details, disagreements and later corrections. "
                 "Read the surrounding text before using a command.")


BRIEF_STYLE = """
<style>
.brief-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:14px}
.brief-item{background:#e9faf5;color:#102e38;border:1px solid #95dac9;border-radius:14px;
 padding:19px 21px;display:flex;flex-direction:column;gap:11px;line-height:1.55;overflow-wrap:anywhere}
.brief-item:first-child:nth-last-child(n+2){background:#eff5ff;border-color:#b1caf3;color:#112c52}
.brief-item .brief-label{font-weight:700;font-size:14px;letter-spacing:.01em}
.brief-item a{font-size:14px;font-weight:550;text-decoration:underline;text-underline-offset:3px;
 color:#124c76!important;margin-top:auto;width:fit-content}
.brief-item code{background:#d4efe8;color:#113d41;padding:1px 5px;border-radius:4px;white-space:normal}
</style>
"""


def troubleshoot():
    st.set_page_config(page_title="IssueTwin · Troubleshoot", layout="wide")
    st.html(STYLE + BRIEF_STYLE)
    st.html(f"""<div class="it-banner"><div class="it-brand"><strong>IssueTwin</strong>
        <span>GitHub &nbsp; / &nbsp; {REPO}</span></div>
        <div class="it-heading">What helped with this issue?</div>
        <div class="it-caption">Read a short summary and check the original discussion.</div></div>""")
    options = dict(thread.suggestions())
    choice = None
    if options:
        st.caption("From your last search")
        st.text(st.session_state.last_query)
        choice = st.selectbox("Select a matching report", [None, *options], key="match",
                              format_func=lambda n: "Enter a number below" if n is None
                              else f"#{n}  {options[n]}")
    key = f"id-{choice}"
    current = st.session_state.get("thread", (307824,))[0]
    st.session_state.setdefault(key, str(choice or current))
    with st.form("inspect"):
        value = st.text_input("VS Code issue number or link", key=key,
                              max_chars=160, disabled=bool(choice))
        with st.container(horizontal=True):
            submitted = st.form_submit_button("Load discussion", type="primary")
            refresh = st.form_submit_button("Refresh from GitHub")
    st.caption("This lookup sends the issue number to GitHub. MiniLM runs on the app server. "
               "Complete results are cached for 10 minutes.")
    following = st.session_state.pop("load_reference", False)
    if submitted or refresh or following:
        st.session_state.pop("thread", None)
        st.session_state.pop("brief", None)
        try:
            number = choice or thread.issue_id(value)
            if refresh:
                thread.cached_thread.clear(number)
            with st.spinner("Reading the issue and its comments…"):
                packet = thread.cached_thread(number)
            if packet[2]:
                thread.cached_thread.clear(number)
            st.session_state.thread = number, packet
        except (OSError, ValueError) as err:
            st.error(thread.error_message(err))
    if "thread" in st.session_state:
        number, packet = st.session_state.thread
        if not choice or number == choice:
            display_thread(number, packet)


if __name__ == "__main__":
    st.navigation([st.Page(render, title="GitHub issues", default=True),
                   st.Page(troubleshoot, title="Troubleshoot", url_path="discussion"),
                   st.Page(website, title="TripMate demo and benchmark", url_path="tripmate")],
                  position="top").run()
