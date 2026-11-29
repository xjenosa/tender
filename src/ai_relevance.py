import os
import json
import time
import urllib.request

DEFAULT_ENDPOINT = "http://localhost:11434"
DEFAULT_MODEL = "qwen2.5:7b"
TIMEOUT_S = 20
WHY_PREVIEW_CHARS = 120
NANOSECONDS = 1e9

OPENROUTER_BASE = "https://openrouter.ai/api"
CHAT_PATH = "/v1/chat/completions"
DECISIONS_PATH = "/alpha/decisions"
KEY_VARIABLE = "OPENROUTER_API_KEY"
DEFAULT_API_MODEL = "google/gemini-3.5-flash-lite"
JEV_MODEL_MARK = "typesafe/jev"
JEV_PROMOTE_AT = 0.5
JEV_QUESTION = "Could this supplier plausibly supply the goods or spare parts in this tender?"
JEV_CRITERIA = {
    "true": "Goods or spare parts of the kind the supplier profile names, which this supplier could provide. "
            "When unsure, lean true.",
    "false": "A pure service, civil works, catering, manpower or other job that is not goods.",
}


def build_profile(include_terms):
    terms = sorted({str(t).strip() for t in (include_terms or []) if str(t).strip()}, key=str.casefold)
    supplies = ", ".join(terms) if terms else "rotating equipment and spare parts"
    return ("The supplier sells equipment and spare parts to oil and gas companies, for example: "
            + supplies + ".")


def build_prompt(title, profile):
    return (
        "You screen Indonesian oil & gas procurement tenders for a supplier.\n"
        "Supplier profile: " + (profile or "") + "\n"
        "Tender title (often Bahasa Indonesia): \"" + (title or "") + "\"\n"
        "Question: could this supplier plausibly supply the goods or spare parts in this tender? Judge by "
        "WHAT is being procured, not by the buyer. If it is clearly a pure service, civil works, catering, "
        "or manpower job, answer false. When genuinely unsure, lean true (a human filters false positives; "
        "a missed tender is the costly error).\n"
        "Answer with STRICT JSON only, no prose: {\"relevant\": true or false, \"why\": \"<= 12 words\"}.")


def _answer_object(text):
    start, end = (text or "").find("{"), (text or "").rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        obj = json.loads(text[start:end + 1])
    except (ValueError, TypeError):
        return None
    return obj if isinstance(obj, dict) else None


def parse_response(text):
    obj = _answer_object(text)
    if obj is not None:
        rel = obj.get("relevant")
        if isinstance(rel, str):
            rel = rel.strip().lower() in ("true", "yes", "1", "ya")
        return bool(rel), str(obj.get("why") or "").strip()
    low = (text or "").lower()
    if "relevant: true" in low or '"relevant":true' in low or low.strip().startswith(("yes", "ya ")) or " yes" in low:
        return True, text.strip()[:WHY_PREVIEW_CHARS]
    return False, ""


def _post_json(url, body, key, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json",
                                          "Authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _outcome(started, relevant=False, why="", probability=None, usage=None, malformed=False, error="",
             tokens_per_second=None, served_model=None):
    usage = usage or {}
    return {"relevant": relevant, "why": why, "probability": probability, "malformed": malformed,
            "error": error, "latency_s": time.monotonic() - started, "tokens_per_second": tokens_per_second,
            "served_model": served_model,
            "input_tokens": usage.get("input_tokens", usage.get("prompt_tokens")),
            "output_tokens": usage.get("output_tokens", usage.get("completion_tokens")),
            "cost": usage.get("cost")}


def ask_chat(title, profile, key, model, timeout=TIMEOUT_S):
    started = time.monotonic()
    body = {"model": model, "temperature": 0, "response_format": {"type": "json_object"},
            "provider": {"require_parameters": True},
            "messages": [{"role": "user", "content": build_prompt(title, profile)}]}
    try:
        data = _post_json(OPENROUTER_BASE + CHAT_PATH, body, key, timeout)
        text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    except Exception as e:
        return _outcome(started, error=str(e))
    answer = _answer_object(text)
    relevant, why = parse_response(text)
    return _outcome(started, relevant, why, usage=data.get("usage"),
                    malformed=answer is None or "relevant" not in answer, served_model=data.get("model"))


def ask_jev(title, profile, key, model, timeout=TIMEOUT_S):
    started = time.monotonic()
    body = {"model": model,
            "state": {"supplier_profile": profile or "", "tender_title": title or ""},
            "questions": {"relevant": {"type": "noul", "instructions": JEV_QUESTION,
                                       "criteria": JEV_CRITERIA}}}
    try:
        data = _post_json(OPENROUTER_BASE + DECISIONS_PATH, body, key, timeout)
    except Exception as e:
        return _outcome(started, error=str(e))
    try:
        p = float(data["answers"]["relevant"]["noul"])
    except (KeyError, TypeError, ValueError):
        return _outcome(started, usage=data.get("usage") if isinstance(data, dict) else None, malformed=True,
                        served_model=data.get("model") if isinstance(data, dict) else None)
    return _outcome(started, p >= JEV_PROMOTE_AT, "Jev " + format(p, ".2f"), p, data.get("usage"),
                    served_model=data.get("model"))


def _ollama_post(path, body, endpoint, timeout):
    req = urllib.request.Request(endpoint.rstrip("/") + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _ollama_get(path, endpoint, timeout):
    with urllib.request.urlopen(endpoint.rstrip("/") + path, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def ask_ollama(title, profile, model, endpoint=DEFAULT_ENDPOINT, timeout=TIMEOUT_S):
    started = time.monotonic()
    body = {"model": model, "prompt": build_prompt(title, profile), "stream": False, "format": "json",
            "options": {"temperature": 0}}
    try:
        data = _ollama_post("/api/generate", body, endpoint, timeout)
    except Exception as e:
        return _outcome(started, error=str(e))
    text = data.get("response") or ""
    answer = _answer_object(text)
    relevant, why = parse_response(text)
    produced = data.get("eval_count")
    seconds = (data.get("eval_duration") or 0) / NANOSECONDS
    return _outcome(started, relevant, why,
                    usage={"input_tokens": data.get("prompt_eval_count"), "output_tokens": produced},
                    malformed=answer is None or "relevant" not in answer,
                    tokens_per_second=produced / seconds if produced and seconds else None)


def ollama_memory_bytes(model, endpoint=DEFAULT_ENDPOINT, timeout=TIMEOUT_S):
    try:
        loaded = _ollama_get("/api/ps", endpoint, timeout).get("models") or []
    except Exception:
        return None
    for entry in loaded:
        if model in (entry.get("model"), entry.get("name")):
            return entry.get("size")
    return None


def ollama_unload(model, endpoint=DEFAULT_ENDPOINT, timeout=TIMEOUT_S):
    try:
        _ollama_post("/api/generate", {"model": model, "keep_alive": 0}, endpoint, timeout)
    except Exception:
        return


def ask_function(model):
    return ask_jev if JEV_MODEL_MARK in (model or "") else ask_chat


def make_judge(mode, model=None, endpoint=None, timeout=TIMEOUT_S, env=None):
    if mode == "ollama":
        mdl = (model or "").strip() or DEFAULT_MODEL
        ep = (endpoint or "").strip() or DEFAULT_ENDPOINT

        def judge(title, profile):
            result = ask_ollama(title, profile, mdl, ep, timeout)
            return result["relevant"], result["why"]
        return judge
    if mode == "api":
        key = ((os.environ if env is None else env).get(KEY_VARIABLE) or "").strip()
        if not key:
            return None
        mdl = (model or "").strip() or DEFAULT_API_MODEL
        ask = ask_function(mdl)

        def judge(title, profile):
            result = ask(title, profile, key, mdl, timeout)
            return result["relevant"], result["why"]
        return judge
    return None
