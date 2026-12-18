"""Public reads for VS Code issue titles. Excludes pull requests."""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO = "microsoft/vscode"
URL = f"https://api.github.com/repos/{REPO}/issues?state=all&per_page=100"


def parse_issues(payload):
    """Keep only GitHub issues. This endpoint also returns pull requests."""
    if not isinstance(payload, list):
        raise ValueError("GitHub did not return an issue list.")
    by_number = {}
    for item in payload:
        if not isinstance(item, dict) or "pull_request" in item:
            continue
        number, title = item.get("number"), item.get("title")
        if type(number) is int and number > 0 and isinstance(title, str) and title.strip():
            by_number[number] = title.strip()
    if not by_number:
        raise ValueError("This page had no usable issues. Try again later.")
    return sorted(by_number.items(), reverse=True)


def fetch():
    # One public, read-only request. No search text is sent to GitHub.
    request = Request(URL, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "IssueTwin-Student-Project",
        "X-GitHub-Api-Version": "2026-03-10",
    })
    with urlopen(request, timeout=12) as response:
        return parse_issues(json.load(response))



WORDS = re.compile(r"[a-z0-9]+")


def github_titles(keywords):
    """Fetch public issue titles only. Do not send the local description."""
    words = WORDS.findall(keywords.lower())
    if not words or len(words) > 6:
        raise ValueError("Enter one to six relevant words.")
    q = f"repo:{REPO} is:issue in:title " + " ".join(words)
    url = "https://api.github.com/search/issues?" + urlencode({"q": q, "per_page": 30})
    request = Request(url, headers={"Accept": "application/vnd.github+json",
        "User-Agent": "IssueTwin-Student-Project", "X-GitHub-Api-Version": "2026-03-10"})
    with urlopen(request, timeout=12) as response:
        data = json.load(response)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Unexpected search response.")
    items = [x for x in data["items"] if isinstance(x, dict)
             and x.get("repository_url") == f"https://api.github.com/repos/{REPO}"]
    return (parse_issues(items) if items else []), bool(data.get("incomplete_results"))
