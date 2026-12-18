"""Run with python -m unittest -v test_compare."""
import unittest

from streamlit.testing.v1 import AppTest

from compare import CASES, EXAMPLES, compare, encode, load, reports, result_column
from search import keyword
from semantic import semantic


class SearchTests(unittest.TestCase):
    def test_full_rankings_preserve_the_original_top_three(self):
        rows = reports()
        model = load()
        matrix = encode(model, [title for _, title in rows])
        for query in list(CASES.values()) + [text for text, _ in EXAMPLES.values()]:
            with self.subTest(query=query):
                result = compare(query, rows, matrix @ encode(model, [query])[0])
                self.assertEqual(result["Keyword"][:3], keyword(query, rows))
                self.assertEqual(result["Semantic"][:3], semantic(query, rows, model, matrix))
                self.assertEqual(len({n for n, _, _ in result["Hybrid"]}), len(rows))

    def test_no_shared_words_and_escaped_text(self):
        result = compare("xyz", [(2, "<a>"), (1, "other")], [0.5, 0.5])
        self.assertEqual(result["Keyword"], [])
        self.assertEqual([n for n, _, _ in result["Hybrid"]], [1, 2])
        self.assertIn("&lt;a&gt;", result_column("Semantic", result, "xyz", 3))

    def test_streamlit(self):
        app = AppTest.from_file("compare.py", default_timeout=90).run()
        self.assertFalse(app.exception)
        self.assertIn("#101", app.caption[0].value)
        app.button[2].click().run()
        self.assertIn("#130", app.caption[0].value)
        app.radio[1].set_value(5).run()
        app.text_input[0].set_value("  ")
        app.button[0].click().run()
        self.assertTrue(app.info)
        app.radio[0].set_value("Benchmark").run()
        self.assertEqual(len(app.dataframe[1].value), 20)
        app.radio[0].set_value("Reports").run()
        app.text_input[0].set_value("#130").run()
        self.assertEqual(len(app.dataframe[0].value), 1)
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
