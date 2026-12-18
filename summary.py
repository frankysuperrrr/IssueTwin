"""Extract and rank short, source-linked passages from public reports."""
import re
from typing import NamedTuple

from semantic import encode


class Passage(NamedTuple):
    kind: str
    text: str
    comment: int = 0   # 0 means the original issue body
    author: str = ""


# Patterns nominate candidates. A closed issue by itself is never evidence of a fix.
WORKAROUND = re.compile(
    r"\b(?:work[ -]?around|temporary fix|worked for me|as a stopgap|"
    r"i (?:got|managed to get) (?:it|this) working by|you can get around this by)\b", re.I)
CHANGE = re.compile(
    r"\b(?:fixed (?:by|in|with|for me)|resolved (?:by|in|with)|"
    r"(?:fixed|solved) (?:it|this|the issue)|the fix (?:is|was) (?:in|to))\b", re.I)
NEGATIVE = re.compile(
    r"\b(?:no|not|never|without|unfortunately|unsuccessful|failed|fails|"
    r"cannot|can['’]t|doesn['’]t|didn['’]t|isn['’]t|wasn['’]t|won['’]t|"
    r"still (?:broken|happens|occurs|persists)|looking for|anyone|perhaps|might|"
    r"will be|should be|would be|could be|do not|avoid|unsafe|reverted)\b", re.I)
SYMPTOM = re.compile(
    r"\b(?:crash(?:es|ed)?|hangs?|froze|freezes?|stops?|disappears?|"
    r"missing|unable|fails?|failed|error|stuck|unresponsive|cannot|"
    r"does not|doesn['’]t|can['’]t|skipped|unexpectedly)\b", re.I)
HEADINGS = {
    "actual behavior": "actual", "actual behaviour": "actual",
    "actual result": "actual", "what happened": "actual",
    "observed behavior": "actual", "workaround": "workaround",
    "temporary workaround": "workaround", "expected behavior": "skip",
    "expected behaviour": "skip", "expected result": "skip",
    "steps to reproduce": "skip", "environment": "skip",
}
PROMPTS = {
    "Symptom": "What went wrong when the reporter used the application?",
    "Reported workaround": "What temporary steps helped someone get around this problem?",
    "Reported fix": "What change or version fixed the problem?",
}


def passages(item, is_report=False):
    """Read complete short lines. Skip bots, code blocks, quotes and questions."""
    user = item.get("user") or {}
    if user.get("type") == "Bot" or (user.get("login") or "").endswith("[bot]"):
        return
    cid = 0 if is_report else int(item["id"])
    body = re.sub(r"<!--.*?-->", "", item.get("body") or "", flags=re.S)
    fence, section = "", ""
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith(("```", "~~~")):
            if not fence or line.startswith(fence):
                fence = "" if fence else line[:3]
            continue
        if fence or not line or line.startswith((">", "![", "http://", "https://")):
            continue
        header = line.strip("#* :").lower()
        if header in HEADINGS or re.match(r"^#{1,6}\s", line):
            section = HEADINGS.get(header, "")
            continue

        text = re.sub(r"^[-*+]\s+", "", line).strip()
        if not 12 <= len(text) <= 420 or "?" in text or text.startswith("🤖"):
            continue

        # Require actionable wording. Skip caveats and unsuccessful attempts.
        if section == "workaround" or WORKAROUND.search(text):
            kind = "Reported workaround"
        elif CHANGE.search(text):
            kind = "Reported fix"
        elif is_report and (section == "actual" or (section != "skip" and SYMPTOM.search(text))):
            kind = "Symptom"
        else:
            continue
        if kind != "Symptom" and (NEGATIVE.search(text) or len(text.split()) < 3):
            continue
        yield Passage(kind, text, cid, user.get("login") or "")


def summarize(issue, comments, model):
    """Keep at most one passage per category. Rank with normalized embeddings."""
    # Bound inference work, looking at the newest replies first.
    pool = list(passages(issue, is_report=True))[:24]
    for comment in reversed(comments):
        pool.extend(list(passages(comment))[:3])
        if len(pool) >= 100:
            break
    if not pool:
        return []
    title = issue.get("title") or "Software issue"
    vectors = encode(model, [title, *PROMPTS.values(), *(p.text for p in pool)])
    candidates = vectors[1 + len(PROMPTS):]
    relevance = candidates @ vectors[0]
    result = []
    for i, kind in enumerate(PROMPTS, start=1):
        # A weighted ranking heuristic, not a probability of correctness.
        scores = 0.65 * relevance + 0.35 * (candidates @ vectors[i])
        ids = [j for j, p in enumerate(pool) if p.kind == kind]
        if ids:
            best = max(ids, key=lambda j: scores[j])
            result.append(pool[best])
    return result
