import unittest
from unittest import mock

import tests
import ai_relevance

DEAD_ENDPOINT = "http://127.0.0.1:1"


class ParseResponseTest(unittest.TestCase):
    def test_strict_json(self):
        self.assertEqual(ai_relevance.parse_response('{"relevant": true, "why": "centrifugal pump spares"}'),
                         (True, "centrifugal pump spares"))

    def test_json_inside_chatter(self):
        self.assertFalse(ai_relevance.parse_response('Sure. {"relevant": false, "why": "catering"}')[0])

    def test_string_booleans_including_bahasa(self):
        self.assertTrue(ai_relevance.parse_response('{"relevant": "ya", "why": "pompa"}')[0])

    def test_yes_fallback_without_json(self):
        self.assertTrue(ai_relevance.parse_response("Yes, a pump supplier could do this")[0])

    def test_nothing_decodable_is_no(self):
        self.assertEqual(ai_relevance.parse_response("no"), (False, ""))
        self.assertEqual(ai_relevance.parse_response(""), (False, ""))


class PromptTest(unittest.TestCase):
    def test_profile_is_seeded_from_keywords(self):
        self.assertIn("gear pump", ai_relevance.build_profile(["gear pump", "pompa"]))

    def test_profile_without_keywords_still_describes_the_supplier(self):
        self.assertIn("rotating equipment", ai_relevance.build_profile([]))

    def test_profile_names_every_keyword_however_many(self):
        terms = [f"part{n:03d}" for n in range(120)] + ["turbine"]
        self.assertIn("turbine", ai_relevance.build_profile(terms))

    def test_profile_is_the_same_whatever_the_order(self):
        self.assertEqual(ai_relevance.build_profile(["seal", "pompa", "turbine"]),
                         ai_relevance.build_profile(["turbine", "seal", "pompa"]))

    def test_prompt_asks_for_json_and_carries_the_title(self):
        prompt = ai_relevance.build_prompt("Pengadaan Pompa", "profile")
        self.assertIn("JSON", prompt)
        self.assertIn("Pengadaan Pompa", prompt)


class JudgeTest(unittest.TestCase):
    def test_off_builds_no_judge(self):
        self.assertIsNone(ai_relevance.make_judge("off"))

    def test_api_without_a_key_builds_no_judge(self):
        self.assertIsNone(ai_relevance.make_judge("api", env={}))
        self.assertIsNone(ai_relevance.make_judge("api", env={ai_relevance.KEY_VARIABLE: "  "}))

    def test_api_with_a_key_builds_a_judge(self):
        self.assertTrue(callable(ai_relevance.make_judge("api", env={ai_relevance.KEY_VARIABLE: "k"})))

    def test_unreachable_model_fails_safe(self):
        judge = ai_relevance.make_judge("ollama", endpoint=DEAD_ENDPOINT, timeout=2)
        self.assertEqual(judge("Pengadaan Pompa", "profile"), (False, ""))


CHAT_REPLY = {"choices": [{"message": {"content": '{"relevant": true, "why": "sea water pump"}'}}],
              "usage": {"prompt_tokens": 310, "completion_tokens": 18, "cost": 0.0002}}


def jev_reply(p):
    return {"answers": {"relevant": {"type": "noul", "noul": p}},
            "usage": {"input_tokens": 476, "output_tokens": 70, "cost": 0.00002}}


class ChatModelTest(unittest.TestCase):
    def test_answer_usage_and_timing_come_back(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=CHAT_REPLY) as post:
            r = ai_relevance.ask_chat("Pengadaan Pompa", "profile", "k", "google/gemini-3.5-flash-lite")
        self.assertEqual((r["relevant"], r["why"], r["malformed"]), (True, "sea water pump", False))
        self.assertEqual((r["input_tokens"], r["output_tokens"], r["cost"]), (310, 18, 0.0002))
        self.assertGreaterEqual(r["latency_s"], 0)
        url, body = post.call_args.args[0], post.call_args.args[1]
        self.assertTrue(url.endswith(ai_relevance.CHAT_PATH))
        self.assertEqual(body["model"], "google/gemini-3.5-flash-lite")
        self.assertIn("Pengadaan Pompa", body["messages"][0]["content"])

    def test_only_providers_that_honour_temperature_are_asked(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=CHAT_REPLY) as post:
            ai_relevance.ask_chat("t", "p", "k", "google/gemini-3.5-flash-lite")
        body = post.call_args.args[1]
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["provider"], {"require_parameters": True})

    def test_prose_instead_of_json_is_flagged_malformed(self):
        reply = {"choices": [{"message": {"content": "I think so"}}]}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            r = ai_relevance.ask_chat("t", "p", "k", "m")
        self.assertTrue(r["malformed"])
        self.assertFalse(r["relevant"])

    def test_a_failed_call_is_a_no_with_the_error_kept(self):
        with mock.patch.object(ai_relevance, "_post_json", side_effect=OSError("down")):
            r = ai_relevance.ask_chat("t", "p", "k", "m")
        self.assertEqual((r["relevant"], r["error"], r["malformed"]), (False, "down", False))

    def test_judge_hands_the_app_a_pair(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=CHAT_REPLY):
            judge = ai_relevance.make_judge("api", env={ai_relevance.KEY_VARIABLE: "k"})
            self.assertEqual(judge("Pengadaan Pompa", "profile"), (True, "sea water pump"))


class JevTest(unittest.TestCase):
    def ask(self, reply):
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply) as post:
            return ai_relevance.ask_jev("Pengadaan Pompa", "profile", "k", "typesafe/jev-1.13"), post

    def test_probability_at_or_above_the_line_promotes(self):
        r, post = self.ask(jev_reply(0.93))
        self.assertEqual((r["relevant"], r["probability"], r["why"]), (True, 0.93, "Jev 0.93"))
        self.assertEqual((r["input_tokens"], r["output_tokens"], r["cost"]), (476, 70, 0.00002))
        self.assertTrue(post.call_args.args[0].endswith(ai_relevance.DECISIONS_PATH))
        body = post.call_args.args[1]
        self.assertEqual(body["questions"]["relevant"]["type"], "noul")
        self.assertEqual(body["state"]["tender_title"], "Pengadaan Pompa")

    def test_probability_below_the_line_does_not(self):
        self.assertFalse(self.ask(jev_reply(ai_relevance.JEV_PROMOTE_AT - 0.01))[0]["relevant"])
        self.assertTrue(self.ask(jev_reply(ai_relevance.JEV_PROMOTE_AT))[0]["relevant"])

    def test_a_reply_without_the_answer_is_malformed(self):
        r, _ = self.ask({"answers": {}, "usage": {"input_tokens": 5, "output_tokens": 0}})
        self.assertTrue(r["malformed"])
        self.assertFalse(r["relevant"])

    def test_a_failed_call_is_a_no_with_the_error_kept(self):
        with mock.patch.object(ai_relevance, "_post_json", side_effect=OSError("down")):
            r = ai_relevance.ask_jev("t", "p", "k", "typesafe/jev-1.13")
        self.assertEqual((r["relevant"], r["error"]), (False, "down"))

    def test_the_model_id_picks_the_endpoint(self):
        self.assertIs(ai_relevance.ask_function("typesafe/jev-1.13"), ai_relevance.ask_jev)
        self.assertIs(ai_relevance.ask_function("~typesafe/jev-latest"), ai_relevance.ask_jev)
        self.assertIs(ai_relevance.ask_function("google/gemini-3.5-flash"), ai_relevance.ask_chat)
        self.assertIs(ai_relevance.ask_function(""), ai_relevance.ask_chat)


OLLAMA_REPLY = {"response": '{"relevant": true, "why": "pump"}', "prompt_eval_count": 120,
                "eval_count": 20, "eval_duration": 500_000_000}


class LocalModelTest(unittest.TestCase):
    def test_answer_tokens_and_speed_come_back(self):
        with mock.patch.object(ai_relevance, "_ollama_post", return_value=OLLAMA_REPLY) as post:
            r = ai_relevance.ask_ollama("Pengadaan Pompa", "profile", "qwen2.5:3b", "http://x:1", 5)
        self.assertEqual((r["relevant"], r["why"], r["malformed"]), (True, "pump", False))
        self.assertEqual((r["input_tokens"], r["output_tokens"]), (120, 20))
        self.assertAlmostEqual(r["tokens_per_second"], 40.0)
        path, body, endpoint = post.call_args.args[:3]
        self.assertEqual((path, body["model"], endpoint), ("/api/generate", "qwen2.5:3b", "http://x:1"))

    def test_prose_is_malformed_and_a_dead_server_is_an_error(self):
        with mock.patch.object(ai_relevance, "_ollama_post", return_value={"response": "yes"}):
            self.assertTrue(ai_relevance.ask_ollama("t", "p", "m")["malformed"])
        with mock.patch.object(ai_relevance, "_ollama_post", side_effect=OSError("refused")):
            r = ai_relevance.ask_ollama("t", "p", "m")
        self.assertEqual((r["relevant"], r["error"], r["tokens_per_second"]), (False, "refused", None))

    def test_memory_is_read_for_the_loaded_model_only(self):
        loaded = {"models": [{"name": "a:1b", "model": "a:1b", "size": 100}, {"name": "b:7b", "model": "b:7b", "size": 900}]}
        with mock.patch.object(ai_relevance, "_ollama_get", return_value=loaded):
            self.assertEqual(ai_relevance.ollama_memory_bytes("b:7b"), 900)
            self.assertIsNone(ai_relevance.ollama_memory_bytes("c:3b"))
        with mock.patch.object(ai_relevance, "_ollama_get", side_effect=OSError("refused")):
            self.assertIsNone(ai_relevance.ollama_memory_bytes("b:7b"))

    def test_unload_asks_for_zero_keep_alive_and_never_raises(self):
        with mock.patch.object(ai_relevance, "_ollama_post", side_effect=OSError("refused")):
            ai_relevance.ollama_unload("m")
        with mock.patch.object(ai_relevance, "_ollama_post") as post:
            ai_relevance.ollama_unload("m")
        self.assertEqual(post.call_args.args[1], {"model": "m", "keep_alive": 0})


class ServedModelTest(unittest.TestCase):
    def test_jev_reports_the_version_that_answered(self):
        reply = {"model": "typesafe/jev-1.13-20260917", "answers": {"relevant": {"type": "noul", "noul": 0.9}}}
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            r = ai_relevance.ask_jev("t", "p", "k", "typesafe/jev-latest")
        self.assertEqual(r["served_model"], "typesafe/jev-1.13-20260917")

    def test_jev_keeps_the_version_when_the_answer_is_missing(self):
        with mock.patch.object(ai_relevance, "_post_json",
                               return_value={"model": "typesafe/jev-1.14-20261014", "answers": {}}):
            r = ai_relevance.ask_jev("t", "p", "k", "typesafe/jev-preview")
        self.assertTrue(r["malformed"])
        self.assertEqual(r["served_model"], "typesafe/jev-1.14-20261014")

    def test_a_chat_model_reports_what_answered(self):
        reply = dict(CHAT_REPLY, model="google/gemini-3.5-flash-lite-20261001")
        with mock.patch.object(ai_relevance, "_post_json", return_value=reply):
            r = ai_relevance.ask_chat("t", "p", "k", "google/gemini-3.5-flash-lite")
        self.assertEqual(r["served_model"], "google/gemini-3.5-flash-lite-20261001")

    def test_a_reply_that_names_no_model_leaves_it_empty(self):
        with mock.patch.object(ai_relevance, "_post_json", return_value=CHAT_REPLY):
            self.assertIsNone(ai_relevance.ask_chat("t", "p", "k", "m")["served_model"])

    def test_a_failed_call_names_no_model(self):
        with mock.patch.object(ai_relevance, "_post_json", side_effect=OSError("down")):
            self.assertIsNone(ai_relevance.ask_jev("t", "p", "k", "typesafe/jev-1.13")["served_model"])


if __name__ == "__main__":
    unittest.main()
