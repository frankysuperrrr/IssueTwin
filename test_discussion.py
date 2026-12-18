"""Regression checks. These tests never call GitHub."""
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from discussion import cached_thread, fetch_comments, issue_id, references, retrieve
from github_api import REPO, parse_issues
from github_search import shortlist
from summary import passages, summarize


def reply(n, text, kind="User"):
    return {"id": n, "user": {"type": kind, "login": "tester"}, "body": text}


def fixture(path):
    number = int(path.split("/")[0])
    if "/" in path:
        return [] if number == 12 else [reply(55, "Workaround: clone from the terminal.")]
    return {"number": number, "repository_url": f"https://api.github.com/repos/{REPO}",
            "state": "closed", "comments": 1, "title": "Clone dialog missing",
            "body": "## Actual Behavior\nThe folder dialog disappears during cloning.\nSee #13."}


class DiscussionTests(unittest.TestCase):
    def test_repo_scope(self):
        self.assertEqual(issue_id("https://github.com/microsoft/vscode/issues/12"), 12)
        for candidate in ["0", "../2", "https://github.com/other/repo/issues/9"]:
            with self.assertRaises(ValueError):
                issue_id(candidate)
        self.assertEqual(references("See #12, #13, #13 and other/repo#14.", 12), [13])

    def test_remove_pull_requests_and_duplicates(self):
        records = [{"number": 1, "title": "Keep"}, {"number": 1, "title": "Keep"},
                   {"number": 2, "title": "PR", "pull_request": {}}]
        self.assertEqual(parse_issues(records), [(1, "Keep")])

    def test_no_plausible_match(self):
        ranking = shortlist("editor crash", [(1, "Adjust font size")], [0.1])
        self.assertTrue(all(not hits for hits in ranking.values()))

    def test_missing_comments_warn(self):
        with patch("discussion.request_json", side_effect=fixture):
            issue, comments, warning = retrieve(12)
        self.assertEqual(comments, [])
        self.assertIn("loaded 0", warning)
        self.assertEqual(summarize({"state": issue["state"], "body": ""}, [], None), [])

    def test_paging_retains_latest_100(self):
        pages = [[reply("101", "new")], [reply(i, "old") for i in range(1, 101)]]
        with patch("discussion.request_json", side_effect=pages):
            comments = fetch_comments(21, 101)
        self.assertEqual([int(c["id"]) for c in comments], list(range(2, 102)))

    def test_negative_statements_and_bots(self):
        for text in ["There is no workaround yet.", "Is this fixed in version 3?",
                     "This workaround did not work.", "> Fixed in version three."]:
            self.assertFalse(list(passages(reply(1, text))))
        self.assertFalse(list(passages(reply(2, "Fixed in version 3.", "Bot"))))

    def test_switching_issues_clears_the_previous_summary(self):
        cached_thread.clear()
        with patch("discussion.request_json", side_effect=fixture):
            ui = AppTest.from_string("from app import troubleshoot; troubleshoot()",
                                     default_timeout=90).run()
            ui.text_input[0].set_value("12")
            ui.button[0].click().run()
            self.assertTrue(ui.warning)
            next(b for b in ui.button if b.label == "Load #13").click().run()
            self.assertFalse(ui.exception)
            self.assertEqual(ui.session_state["brief"][-1].comment, 55)
            ui.text_input[0].set_value("12")
            ui.button[0].click().run()
            self.assertTrue(all(p.kind == "Symptom" for p in ui.session_state["brief"]))
        cached_thread.clear()


if __name__ == "__main__":
    unittest.main()
