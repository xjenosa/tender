import csv
import os
import sys
import tempfile
import unittest
from unittest import mock

import tests

sys.path.insert(0, os.path.join(tests.REPO_ROOT, "evaluation"))

import ai_relevance
import run
import scoring

ROWS = [
    {"ref": "a", "title": "Pengadaan Pompa", "jenis": "Barang", "relevant": True},
    {"ref": "b", "title": "Sea Water Lift Pump", "jenis": "Barang", "relevant": True},
    {"ref": "c", "title": "Jasa Catering", "jenis": "Jasa", "relevant": False},
    {"ref": "d", "title": "Jasa Pompa", "jenis": "Jasa", "relevant": False},
]


def result(relevant, probability=None, malformed=False, error="", latency=1.0, cost=0.001):
    return {"relevant": relevant, "why": "", "probability": probability, "malformed": malformed,
            "error": error, "latency_s": latency, "input_tokens": 100, "output_tokens": 10, "cost": cost}


class ScoringTest(unittest.TestCase):
    def test_counts_recall_and_precision(self):
        m = scoring.metrics([(True, True), (True, False), (False, True), (False, False), (False, False)])
        self.assertEqual((m["tp"], m["fn"], m["fp"], m["tn"]), (1, 1, 1, 2))
        self.assertEqual((m["recall"], m["precision"]), (0.5, 0.5))

    def test_nothing_predicted_leaves_precision_undefined(self):
        self.assertIsNone(scoring.metrics([(True, False)])["precision"])
        self.assertIsNone(scoring.metrics([(False, False)])["recall"])

    def test_percentile_picks_the_value_that_covers_the_share(self):
        self.assertEqual(scoring.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.95), 10)
        self.assertEqual(scoring.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.5), 5)
        self.assertIsNone(scoring.percentile([], 0.95))

    def test_call_summary_totals_cost_and_scales_it_to_a_thousand(self):
        s = scoring.call_summary([result(True, cost=0.001), result(False, cost=0.003, error="down",
                                                                    malformed=True, latency=3.0)])
        self.assertEqual((s["calls"], s["errors"], s["malformed"]), (2, 1, 1))
        self.assertAlmostEqual(s["cost"], 0.004)
        self.assertAlmostEqual(s["cost_per_thousand"], 2.0)
        self.assertEqual((s["latency_mean"], s["latency_p95"]), (2.0, 3.0))
        self.assertEqual((s["input_tokens"], s["output_tokens"]), (200, 20))

    def test_cost_is_undefined_when_no_call_reports_one(self):
        self.assertIsNone(scoring.call_summary([result(True, cost=None)])["cost"])

    def test_sweep_trades_recall_for_precision_as_the_line_rises(self):
        items = [{"relevant": True, "probability": 0.9, "gate": False},
                 {"relevant": True, "probability": 0.55, "gate": False},
                 {"relevant": False, "probability": 0.52, "gate": False},
                 {"relevant": False, "probability": 0.1, "gate": False}]
        low, high = scoring.sweep(items, (0.5, 0.6))
        self.assertEqual((low["alone"]["recall"], low["alone"]["precision"]), (1.0, 2 / 3))
        self.assertEqual((high["alone"]["recall"], high["alone"]["precision"]), (0.5, 1.0))

    def test_the_gate_lifts_hybrid_recall_above_the_model_alone(self):
        items = [{"relevant": True, "probability": 0.1, "gate": True}]
        self.assertEqual(scoring.sweep(items, (0.5,))[0]["alone"]["recall"], 0.0)
        self.assertEqual(scoring.sweep(items, (0.5,))[0]["hybrid"]["recall"], 1.0)


class CalibrationTest(unittest.TestCase):
    def test_it_is_perfect_when_the_probabilities_match_the_labels(self):
        items = [{"probability": 1.0, "relevant": True}, {"probability": 0.0, "relevant": False}]
        self.assertEqual(scoring.calibration(items)["brier"], 0.0)

    def test_it_compares_what_was_said_with_what_was_true(self):
        items = [{"probability": 0.8, "relevant": r} for r in (True, True, True, True, False)]
        c = scoring.calibration(items)
        self.assertAlmostEqual(c["brier"], 0.16)
        [band] = c["bands"]
        self.assertEqual((band["count"], band["low"], band["high"]), (5, 0.8, 1.0))
        self.assertAlmostEqual(band["mean_probability"], 0.8)
        self.assertAlmostEqual(band["relevant_share"], 0.8)

    def test_it_needs_probabilities(self):
        self.assertIsNone(scoring.calibration([{"probability": None, "relevant": True}]))


class LoadLabelsTest(unittest.TestCase):
    def test_only_rows_labelled_zero_or_one_are_scored(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "labels.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("ref,title,jenis,label,note\n"
                        "a,Pompa,Barang,1,\nb,Catering,Jasa,0,\nc,Stock,Barang,?,\nd,Open,Barang,,\n")
            rows = run.load_labels(path)
        self.assertEqual([(r["ref"], r["relevant"]) for r in rows], [("a", True), ("b", False)])

    def test_the_model_is_shown_the_type_as_the_app_shows_it(self):
        self.assertEqual(run.judge_text(ROWS[0]), "Pengadaan Pompa (Jenis Pengadaan: Barang)")
        self.assertEqual(run.judge_text({"title": "T", "jenis": ""}), "T")


class RunModelTest(unittest.TestCase):
    GATE = {"a": True, "b": False, "c": False, "d": True}

    def chat_reply(self, relevant):
        return {"choices": [{"message": {"content": '{"relevant": %s, "why": "x"}' % relevant}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 5, "cost": 0.0001}}

    def test_a_chat_model_is_asked_once_per_listing(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=self.chat_reply("true")) as post:
            out = run.run_model("google/gemini-3.5-flash-lite", ROWS, "k", "profile", self.GATE)
        self.assertEqual(post.call_count, 4)
        self.assertEqual([r["row"]["ref"] for r in out], ["a", "b", "c", "d"])
        self.assertTrue(all(r["relevant"] for r in out))

    def test_jev_goes_to_the_decisions_endpoint_and_keeps_the_probability(self):
        reply = {"answers": {"relevant": {"type": "noul", "noul": 0.7}}, "usage": {"input_tokens": 9, "output_tokens": 1}}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply) as post:
            out = run.run_model("typesafe/jev-1.13", ROWS[:1], "k", "profile", self.GATE)
        self.assertTrue(post.call_args.args[0].endswith(ai_relevance.DECISIONS_PATH))
        self.assertEqual(out[0]["probability"], 0.7)

    def test_report_names_the_model_and_the_sweep_only_for_a_probability(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=self.chat_reply("true")):
            chat = run.run_model("google/gemini-3.5-flash-lite", ROWS, "k", "profile", self.GATE)
        text = run.report("google/gemini-3.5-flash-lite", chat)
        self.assertIn("google/gemini-3.5-flash-lite", text)
        self.assertIn("recall 1.00  precision 0.50", text)
        self.assertNotIn("promote at", text)
        reply = {"answers": {"relevant": {"type": "noul", "noul": 0.7}}}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            jev = run.run_model("typesafe/jev-1.13", ROWS, "k", "profile", self.GATE)
        self.assertIn("promote at", run.report("typesafe/jev-1.13", jev))

    def test_report_shows_calibration_only_for_a_probability(self):
        reply = {"answers": {"relevant": {"type": "noul", "noul": 0.7}}}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            jev = run.run_model("typesafe/jev-1.13", ROWS, "k", "profile", self.GATE)
        self.assertIn("calibration  Brier", run.report("typesafe/jev-1.13", jev))
        with mock.patch.object(ai_relevance, "_post_json", return_value=self.chat_reply("true")):
            chat = run.run_model("google/gemini-3.5-flash-lite", ROWS, "k", "profile", self.GATE)
        self.assertNotIn("calibration", run.report("google/gemini-3.5-flash-lite", chat))

    def test_results_file_has_one_row_per_listing(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=self.chat_reply("false")):
            out = run.run_model("m", ROWS, "k", "profile", self.GATE)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.csv")
            run.write_results(path, out)
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines[0].split(",")[0], "ref")


class LocalRunTest(unittest.TestCase):
    GATE = {"a": True, "b": False, "c": False, "d": True}
    REPLY = {"response": '{"relevant": false, "why": "x"}', "prompt_eval_count": 100,
             "eval_count": 10, "eval_duration": 250_000_000}

    def test_a_local_spec_warms_up_first_and_asks_the_named_tag(self):
        with mock.patch.object(ai_relevance, "_ollama_post", return_value=self.REPLY) as post:
            out = run.run_model("ollama:qwen2.5:3b", ROWS, "", "profile", self.GATE)
        self.assertEqual(post.call_count, len(ROWS) + 1)
        self.assertEqual({c.args[1]["model"] for c in post.call_args_list}, {"qwen2.5:3b"})
        self.assertEqual(len(out), len(ROWS))
        self.assertEqual(out[0]["model"], "ollama:qwen2.5:3b")
        self.assertAlmostEqual(out[0]["tokens_per_second"], 40.0)

    def test_a_cloud_spec_is_not_warmed_up_and_has_no_local_memory(self):
        self.assertIsNone(run.local_memory_bytes("google/gemini-3.5-flash-lite"))
        with mock.patch.object(ai_relevance, "_ollama_get") as get:
            run.local_memory_bytes("google/gemini-3.5-flash-lite")
        get.assert_not_called()
        with mock.patch.object(ai_relevance, "_ollama_post") as post:
            run.release("typesafe/jev-1.13")
        post.assert_not_called()

    def test_report_shows_speed_and_memory_for_a_local_model_only(self):
        with mock.patch.object(ai_relevance, "_ollama_post", return_value=self.REPLY):
            out = run.run_model("ollama:qwen2.5:3b", ROWS, "", "profile", self.GATE)
        text = run.report("ollama:qwen2.5:3b", out, memory_bytes=2 * 1024 ** 3)
        self.assertIn("tokens/s mean 40.0", text)
        self.assertIn("memory 2.00 GB", text)
        self.assertIn("memory n/a", run.report("ollama:qwen2.5:3b", out))

    def test_summary_averages_only_the_calls_that_report_a_speed(self):
        s = scoring.call_summary([dict(result(True), tokens_per_second=30.0),
                                  dict(result(True), tokens_per_second=50.0), result(False)])
        self.assertEqual(s["tokens_per_second"], 40.0)
        self.assertIsNone(scoring.call_summary([result(True)])["tokens_per_second"])


class ServedModelRunTest(unittest.TestCase):
    GATE = {"a": True, "b": False, "c": False, "d": True}

    def jev(self, version):
        return {"model": version, "answers": {"relevant": {"type": "noul", "noul": 0.7}}}

    def test_the_results_file_records_the_version_that_answered(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=self.jev("typesafe/jev-1.13-20260917")):
            out = run.run_model("typesafe/jev-latest", ROWS, "k", "profile", self.GATE)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m.csv")
            run.write_results(path, out)
            with open(path, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual({r["model"] for r in rows}, {"typesafe/jev-latest"})
        self.assertEqual({r["served_model"] for r in rows}, {"typesafe/jev-1.13-20260917"})

    def test_the_report_names_every_version_that_answered(self):
        replies = [self.jev("typesafe/jev-1.13-20260917"), self.jev("typesafe/jev-1.14-20261014")]
        with mock.patch.object(ai_relevance, "_post_json", side_effect=replies * 2):
            out = run.run_model("typesafe/jev-latest", ROWS, "k", "profile", self.GATE)
        text = run.report("typesafe/jev-latest", out)
        self.assertIn("answered by typesafe/jev-1.13-20260917, typesafe/jev-1.14-20261014", text)

    def test_the_report_says_so_when_no_reply_named_a_model(self):
        reply = {"answers": {"relevant": {"type": "noul", "noul": 0.7}}}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            out = run.run_model("typesafe/jev-1.13", ROWS, "k", "profile", self.GATE)
        self.assertIn("answered by n/a", run.report("typesafe/jev-1.13", out))


if __name__ == "__main__":
    unittest.main()
