import unittest
from unittest.mock import Mock, patch

from m43.import_scores import FLAG_NAME, REVIEW_COLUMNS, completed_rows, submit, verify_trace_mapping


class HumanReviewTests(unittest.TestCase):
    def test_blank_review_produces_no_scores(self):
        with patch("m43.import_scores.worksheet_cells", return_value=[{"B": ("s", "case-one")}]):
            self.assertEqual(completed_rows(None, {"case-one"}), [])

    def test_numeric_zero_is_a_score_and_invalid_rows_fail(self):
        row = {"B": ("s", "case-one"), **{column: ("n", "0") for column in REVIEW_COLUMNS},
               "I": ("s", "No")}
        with patch("m43.import_scores.worksheet_cells", return_value=[row]):
            self.assertEqual(completed_rows(None, {"case-one"}),
                             [("case-one", {name: 0 for name in (*REVIEW_COLUMNS.values(), FLAG_NAME)})])
            with self.assertRaisesRegex(ValueError, "omits cases"):
                completed_rows(None, {"case-one", "case-two"})
            row["E"] = ("n", "6")
            with self.assertRaisesRegex(ValueError, "0 to 5"):
                completed_rows(None, {"case-one"})
            row["E"] = ("n", "0")
            row["I"] = ("s", "Yes")
            with self.assertRaisesRegex(ValueError, "explain the critical error"):
                completed_rows(None, {"case-one"})

    def test_annotations_have_separate_names_and_stable_ids(self):
        client = Mock()
        client.call.return_value = {"message": "Accepted"}
        configs = {name: name + "-cfg" for name in (*REVIEW_COLUMNS.values(), FLAG_NAME)}
        with patch("m43.import_scores.score_configs", return_value=configs):
            scores = {name: 0 for name in configs}
            values = [("case-one", scores)]
            submit(client, values, {"case-one": "example-trace"}, "test-reviewer", "2026-12-06T00:00:00+00:00")
            first = client.call.call_args.args[1]
            submit(client, values, {"case-one": "example-trace"}, "test-reviewer", "2026-12-06T00:00:00+00:00")
            second = client.call.call_args.args[1]
        self.assertEqual(first, second)
        self.assertEqual(len(first), 5)
        for score in first:
            self.assertEqual(score["source"], "ANNOTATION")
            self.assertEqual(score["traceId"], "example-trace")
            self.assertTrue(score["name"].startswith("m43_human_"))
            self.assertNotIn("comment", score)

    def test_trace_mapping_rejects_case_substitution(self):
        row = {"traceId": "trace-one", "parentObservationId": None, "metadata": {"m43_case_id": "other-case"}}
        with patch("m43.import_scores.pages", return_value=[row]):
            with self.assertRaisesRegex(ValueError, "does not belong"):
                verify_trace_mapping(Mock(), [("case-one", {})], {"case-one": "trace-one"}, "start")
