"""Fetch a public discussion, validate links and pass search candidates to the UI."""
import json
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import streamlit as st

from db import DB, read
from github_api import REPO
from github_search import index_titles, shortlist
from semantic import NAME, encode


def issue_id(value):
    """Accept only an issue number or a URL in this exact repository."""
    prefix = re.escape(f"https://github.com/{REPO}/issues/")
    match = re.fullmatch(rf"(?:#|{prefix})?([1-9][0-9]{{0,8}})/?(?:#issuecomment-[0-9]+)?",
                         value.strip(), re.I)
    if not match:
        raise ValueError("Enter a VS Code issue number such as 323771 or its GitHub issue link.")
    return int(match[1])


def request_json(path):
    request = Request("https://api.github.com/repos/" + REPO + "/issues/" + path,
                      headers={"Accept": "application/vnd.github+json",
                               "User-Agent": "IssueTwin-Student-Project",
                               "X-GitHub-Api-Version": "2026-03-10"})
    with urlopen(request, timeout=12) as response:
        return json.load(response)


def fetch_issue(number):
    item = request_json(str(number))
    if not isinstance(item, dict) or item.get("number") != number or (
            item.get("repository_url") != f"https://api.github.com/repos/{REPO}"):
        raise ValueError("The issue could not be verified in this repository.")
    if "pull_request" in item:
        raise ValueError("That number points to a pull request. Select an issue instead.")
    return item


def fetch_comments(number, count):
    """Limit large threads to their latest 100 comments using at most two pages."""
    latest = max(1, (count + 99) // 100)
    selected = {}
    for page in range(latest, max(0, latest - 2), -1):
        items = request_json(f"{number}/comments?per_page=100&page={page}")
        if not isinstance(items, list):
            raise ValueError("Unexpected comments response.")
        for item in items:
            if not isinstance(item, dict):
                continue
            # Only form links from a positive numeric ID in this discussion.
            key = str(item.get("id", ""))
            if re.fullmatch(r"[1-9][0-9]{0,19}", key):
                selected[int(key)] = item
        if len(selected) >= 100:
            break
    return [selected[k] for k in sorted(selected)[-100:]]


def error_message(err):
    if isinstance(err, HTTPError):
        if err.code in (403, 429):
            return "GitHub limited this request. Wait before retrying."
        if err.code == 404:
            return "That public VS Code issue was not found."
        return f"GitHub returned HTTP {err.code}. Try again later."
    if isinstance(err, ValueError):
        return str(err)
    return "Unable to reach GitHub. Check your connection and try again."


def retrieve(number):
    item = fetch_issue(number)
    count = int(item.get("comments") or 0)
    try:
        comments = fetch_comments(number, count) if count else []
        warning = ""
        if len(comments) < min(count, 100):
            warning = (f"GitHub lists {comment_count(count)}. IssueTwin loaded "
                       f"{len(comments)}. Use Refresh from GitHub or open the original "
                       "report to check the discussion.")
    except (OSError, ValueError) as err:
        comments, warning = [], "Comments could not be loaded. " + error_message(err)
    return item, comments, warning


def comment_count(count):
    return f"{count} comment" if count == 1 else f"{count} comments"


@st.cache_data(ttl=600, max_entries=24, show_spinner=False)
def cached_thread(number):
    return retrieve(number)


def show_comment(comment, url, text):
    author = (comment.get("user") or {}).get("login", "Deleted account")
    date = (comment.get("created_at") or "")[:10]
    with st.container(border=True):
        st.text(f"@{author}  ·  {date}")
        st.text(text)
        link = f"{url}#issuecomment-{int(comment['id'])}"
        st.link_button("Read original comment ↗", link)


def references(body, current):
    """Look for VS Code references in the report. Do not follow arbitrary URLs."""
    text = re.sub(r"<!--.*?-->|~~~.*?~~~|```.*?```|`[^`\n]+`", "", body or "", flags=re.S)
    prefix = re.escape(f"https://github.com/{REPO}/issues/")
    pattern = rf"(?:{prefix}|(?<![\w./-])#)([1-9][0-9]{{0,8}})\b"
    numbers = (int(n) for n in re.findall(pattern, text, flags=re.I))
    return list(dict.fromkeys(n for n in numbers if n != current))[:3]


def follow_reference(number):
    """A button click is the only action that requests a related report."""
    st.session_state["match"] = None
    st.session_state["id-None"] = str(number)
    st.session_state["load_reference"] = True


def suggestions():
    """Reuse the previous search locally, including the extra public titles."""
    query = st.session_state.get("last_query", "")
    model = st.session_state.get("encoder")
    if not query or model is None or not DB.exists():
        return []
    rows = list({**dict(read(REPO)), **dict(st.session_state.get("extra", []))}.items())
    if not rows:
        return []
    index = index_titles(tuple(t for _, t in rows), NAME, model)
    rankings = shortlist(query, rows, index @ encode(model, [query])[0])
    choices = {}
    for method in ("Semantic", "Hybrid", "Keyword"):
        for n, title, _ in rankings[method][:3]:
            choices.setdefault(n, title)
    return list(choices.items())
