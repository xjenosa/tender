import os
import sys
import csv
import tempfile
import unittest

import tests

sys.path.insert(0, os.path.join(tests.REPO_ROOT, "evaluation"))

import merge_labels
import scoring

BASE = [{"ref": f"r{i}", "title": f"Listing {i}", "jenis": "Barang", "label": "", "note": ""} for i in range(1, 6)]


class KappaTest(unittest.TestCase):
    def test_cohen_matches_a_worked_example(self):
        a = [1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
        b = [1, 1, 1, 0, 0, 1, 0, 0, 0, 0]
        self.assertAlmostEqual(scoring.cohen_kappa(list(zip(a, b))), 0.4)

    def test_cohen_is_one_for_identical_labels_and_zero_for_chance_agreement(self):
        self.assertEqual(scoring.cohen_kappa([(1, 1), (0, 0), (1, 1), (0, 0)]), 1.0)
        self.assertAlmostEqual(scoring.cohen_kappa([(1, 1), (1, 0), (0, 1), (0, 0)]), 0.0)

    def test_cohen_is_undefined_when_everyone_says_the_same_thing(self):
        self.assertIsNone(scoring.cohen_kappa([(0, 0), (0, 0)]))
        self.assertIsNone(scoring.cohen_kappa([]))

    def test_fleiss_matches_a_worked_example(self):
        rows = [[1, 1, 1], [0, 0, 0], [1, 1, 0], [1, 0, 0]]
        self.assertAlmostEqual(scoring.fleiss_kappa(rows), 1 / 3)

    def test_fleiss_is_undefined_without_two_raters_or_with_one_category(self):
        self.assertIsNone(scoring.fleiss_kappa([[1], [0]]))
        self.assertIsNone(scoring.fleiss_kappa([[0, 0, 0], [0, 0, 0]]))
        self.assertIsNone(scoring.fleiss_kappa([]))


class MergeTest(unittest.TestCase):
    def merged(self, **copies):
        rows, summary = merge_labels.merge(BASE, copies)
        return {r["ref"]: r for r in rows}, summary

    def test_a_row_everyone_answered_the_same_takes_that_label(self):
        rows, summary = self.merged(max={"r1": "1"}, ken={"r1": "1"}, vansh={"r1": "1"}, paul={"r1": "1"})
        self.assertEqual(rows["r1"]["label"], "1")
        self.assertEqual(summary["unanimous"]["1"], 1)

    def test_unsure_counts_as_an_answer_and_can_be_unanimous(self):
        rows, summary = self.merged(max={"r1": "?"}, ken={"r1": "?"})
        self.assertEqual((rows["r1"]["label"], summary["unanimous"]["?"]), ("?", 1))

    def test_a_disagreement_is_left_unlabelled_and_the_votes_go_in_the_note(self):
        rows, summary = self.merged(max={"r1": "1"}, ken={"r1": "0"}, vansh={"r1": "0"}, paul={"r1": "0"})
        self.assertEqual(rows["r1"]["label"], "")
        self.assertEqual(rows["r1"]["note"],
                         "labellers disagree: max=1 ken=0 vansh=0 paul=0 (most say 0, 3 of 4)")
        self.assertEqual(len(summary["disagreements"]), 1)

    def test_a_two_two_split_is_called_tied(self):
        rows, _ = self.merged(max={"r1": "1"}, ken={"r1": "1"}, vansh={"r1": "0"}, paul={"r1": "0"})
        self.assertTrue(rows["r1"]["note"].endswith("(tied)"))

    def test_a_blank_vote_makes_the_row_incomplete_even_if_the_rest_agree(self):
        rows, summary = self.merged(max={"r1": "1"}, ken={"r1": "1"}, vansh={"r1": ""}, paul={})
        self.assertEqual(rows["r1"]["label"], "")
        self.assertEqual(rows["r1"]["note"], "incomplete: max=1 ken=1 vansh=blank paul=blank")
        self.assertIn("r1", [row["ref"] for row, _votes in summary["incomplete"]])

    def test_a_row_a_copy_never_had_is_incomplete_and_extra_rows_are_ignored(self):
        rows, _ = self.merged(max={"r1": "1", "zz": "0"}, ken={"r1": "1"})
        self.assertEqual(len(rows), len(BASE))
        self.assertEqual(rows["r2"]["label"], "")

    def test_nothing_is_decided_for_the_people(self):
        _, summary = self.merged(max={"r1": "1", "r2": "1"}, ken={"r1": "0", "r2": "1"})
        self.assertEqual(sum(summary["unanimous"].values()), 1)
        self.assertEqual(len(summary["disagreements"]), 1)


class AgreementTest(unittest.TestCase):
    def test_pairs_use_only_rows_both_labellers_scored_zero_or_one(self):
        copies = {"max": {"r1": "1", "r2": "0", "r3": "?", "r4": "1"},
                  "ken": {"r1": "1", "r2": "1", "r3": "0", "r4": ""}}
        pairs, _fleiss, _rows = merge_labels.agreement(BASE, copies)
        self.assertEqual((pairs[("max", "ken")]["rows"], pairs[("max", "ken")]["agreed"]), (2, 1))

    def test_fleiss_uses_only_rows_every_labeller_scored_zero_or_one(self):
        copies = {"a": {"r1": "1", "r2": "1", "r3": "0"}, "b": {"r1": "1", "r2": "0", "r3": "?"},
                  "c": {"r1": "1", "r2": "0", "r3": "0"}}
        _pairs, fleiss, rows = merge_labels.agreement(BASE, copies)
        self.assertEqual(rows, 2)
        self.assertIsNotNone(fleiss)


class FilesTest(unittest.TestCase):
    def write(self, directory, name, text):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_a_spreadsheet_export_with_a_byte_order_mark_and_spaces_reads(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "ken.csv")
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("ref,title,jenis,label,note\nr1,Pompa,Barang, 1 ,\nr2,Jasa,Jasa,,\n")
            self.assertEqual(merge_labels.read_copy(path), {"r1": "1", "r2": ""})

    def test_a_label_other_than_zero_one_or_question_mark_stops_the_merge(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.write(d, "ken.csv", "ref,title,jenis,label,note\nr1,Pompa,Barang,yes,\n")
            with self.assertRaises(SystemExit) as stop:
                merge_labels.read_copy(path)
        self.assertIn("line 2 says 'yes'", str(stop.exception))

    def test_a_copy_without_a_label_column_stops_the_merge(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.write(d, "ken.csv", "ref,title\nr1,Pompa\n")
            with self.assertRaises(SystemExit):
                merge_labels.read_copy(path)

    def test_the_merged_file_keeps_the_base_columns_and_order(self):
        rows, _ = merge_labels.merge(BASE, {"max": {"r1": "1"}, "ken": {"r1": "1"}})
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "merged.csv")
            merge_labels.write_rows(path, rows)
            with open(path, newline="", encoding="utf-8") as f:
                read = list(csv.DictReader(f))
        self.assertEqual([r["ref"] for r in read], [r["ref"] for r in BASE])
        self.assertEqual(list(read[0]), ["ref", "title", "jenis", "label", "note"])
        self.assertEqual(read[0]["label"], "1")

    def test_the_report_lists_each_disagreement_and_says_none_were_settled(self):
        copies = {"max": {"r1": "1"}, "ken": {"r1": "0"}}
        rows, summary = merge_labels.merge(BASE, copies)
        text = merge_labels.report(BASE, copies, summary, *merge_labels.agreement(BASE, copies))
        self.assertIn("disagreements: 1, left unlabelled", text)
        self.assertIn("Listing 1", text)
        self.assertIn("max=1 ken=0", text)


if __name__ == "__main__":
    unittest.main()
