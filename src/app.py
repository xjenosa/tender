import os
import json
import math
import calendar
import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify

import db
import scraper
import tender_filter
import ai_relevance

HOST = "127.0.0.1"
PORT = 5050
REMINDER_WINDOW_DAYS = 7
REMINDER_STALE_DAYS = 30
URGENT_DAYS = 2
MIN_CALENDAR_YEAR, MAX_CALENDAR_YEAR = 1900, 2100
LEARNING_STAGE = "submitted"
MODEL_REASON_PREFIX = "AI: "
MAX_REQUEST_BYTES = 8 * 1024 * 1024

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES

DEV = os.environ.get("TENDER_DEV") == "1"
if DEV:
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    @app.after_request
    def _no_cache_in_dev(resp):
        resp.headers["Cache-Control"] = "no-store"
        return resp

db.init_db()
app.secret_key = db.get_settings().get("secret_key")


@app.url_defaults
def _static_cache_bust(endpoint, values):
    if endpoint == "static" and "filename" in values:
        try:
            values["v"] = int(os.stat(os.path.join(app.static_folder, values["filename"])).st_mtime)
        except OSError:
            pass


TENDER_STAGES = [
    ("spotted",   "Spotted",   "bidding"),
    ("preparing", "Preparing", "bidding"),
    ("bidding",   "Bidding",   "bidding"),
    ("submitted", "Submitted", "bidding"),
    ("won",       "Won",       "both"),
    ("po",        "PO",        "fulfillment"),
    ("supplier",  "Supplier",  "fulfillment"),
    ("shipped",   "Shipped",   "fulfillment"),
    ("customs",   "Customs",   "fulfillment"),
    ("delivered", "Delivered", "fulfillment"),
    ("invoiced",  "Invoiced",  "fulfillment"),
    ("paid",      "Paid",      "fulfillment"),
]
TENDER_CLOSED = [("lost", "Lost"), ("cancelled", "Cancelled")]
OPEN_CARD_STAGES = tuple(k for k, _l, _b in TENDER_STAGES)
TENDER_STAGE_KEYS = [k for k, _l, _b in TENDER_STAGES] + [k for k, _l in TENDER_CLOSED]
TENDER_STAGE_LABEL = {**{k: l for k, l, _b in TENDER_STAGES}, **dict(TENDER_CLOSED)}
TENDER_STAGE_BOARD = {k: ("Fulfillment" if b == "fulfillment" else "Bidding") for k, _l, b in TENDER_STAGES}
FEED_STAGE = "feed"

TENDER_DATE_FIELDS = [
    ("date_registration",  "Registration",     "bidding"),
    ("date_prebid",        "Pre-bid meeting",  "bidding"),
    ("date_clarification", "Clarification",    "bidding"),
    ("date_submission",    "Submission",       "bidding"),
    ("date_delivery",      "Delivery",         "fulfillment"),
    ("date_invoice",       "Invoice",          "fulfillment"),
    ("date_payment",       "Payment",          "fulfillment"),
]

TENDER_NAV = [("all", "All Tenders"), ("bidding", "Bidding"), ("fulfillment", "Fulfillment"),
              ("calendar", "Calendar"), ("dismissed", "Dismissed")]
TENDER_BOARDS = {key for key, _label in TENDER_NAV}
TENDER_ENDPOINTS = {"tender", "tender_board", "tender_detail"}
FEED_DIFF_FIELDS = (("title", "Title"), ("customer_name", "Buyer"),
                    ("tender_ref", "Ref"), ("date_submission", "Deadline"))


@app.context_processor
def _inject_shell():
    in_tender = request.endpoint in TENDER_ENDPOINTS
    embed = request.args.get("embed") == "1"
    va = request.view_args or {}
    tender_nav = {"items": TENDER_NAV, "active": va.get("board")} if in_tender else None
    return {"embed": embed, "show_rail": in_tender and not embed, "tender_nav": tender_nav}


def _num(v, default=0.0):
    if v is None:
        return default
    if isinstance(v, (int, float)):
        x = float(v)
        return x if math.isfinite(x) else default
    s = str(v).strip()
    if not s:
        return default
    neg = s[0] == "-"
    s = "".join(ch for ch in s if ch.isdigit() or ch in ".,")
    if not s:
        return default
    last_dot, last_comma = s.rfind("."), s.rfind(",")
    if last_dot != -1 and last_comma != -1:
        dec = "." if last_dot > last_comma else ","
        thou = "," if dec == "." else "."
        s = s.replace(thou, "").replace(dec, ".")
    elif "." in s or "," in s:
        sep = "," if "," in s else "."
        if s.count(sep) > 1:
            s = s.replace(sep, "")
        else:
            after = s.split(sep)[1]
            s = s.replace(sep, "") if len(after) == 3 else s.replace(sep, ".")
    try:
        x = float(s)
    except ValueError:
        return default
    x = -x if neg else x
    return x if math.isfinite(x) else default


@app.template_filter("rupiah")
def rupiah(v):
    try:
        return "Rp " + "{:,.2f}".format(float(v))
    except (ValueError, TypeError):
        return v


def _day_delta(iso):
    try:
        return (datetime.date.fromisoformat(iso) - db.today()).days
    except (ValueError, TypeError):
        return None


def _date_word(days):
    if days is None:
        return ""
    if days < 0:
        return f"{-days}d ago"
    return {0: "today", 1: "tomorrow"}.get(days, f"in {days}d")


def _source_of(smap, key):
    return smap.get(key or db.MANUAL_SOURCE["key"]) or db.MANUAL_SOURCE


def _tender_card(r, board, smap):
    phase = "fulfillment" if board == "fulfillment" else "bidding"
    dates = []
    for f, lbl, ph in TENDER_DATE_FIELDS:
        if ph != phase or not r[f]:
            continue
        d = _day_delta(r[f])
        dates.append({"field": f, "label": lbl, "iso": r[f], "days": d, "word": _date_word(d)})
    upcoming = [d for d in dates if d["days"] is not None and d["days"] >= 0]
    overdue = [d for d in dates if d["days"] is not None and d["days"] < 0]
    primary = (min(upcoming, key=lambda d: d["days"]) if upcoming
               else (max(overdue, key=lambda d: d["days"]) if overdue else None))
    src = _source_of(smap, r["source"])
    return {
        "id": r["id"], "title": r["title"] or "(untitled)",
        "customer": r["customer_name"] or "",
        "source_key": r["source"] or "manual", "source_label": src["label"], "source_color": src["color"],
        "stage": r["stage"], "tender_ref": r["tender_ref"] or "", "pic": r["pic"] or "",
        "primary_date": primary, "next_action": r["next_action"] or "",
        "contract_value": r["contract_value"], "payment_status": r["payment_status"] or "",
        "lost_reason": r["lost_reason"] or "", "winner_price": r["winner_price"],
        "dismissed": bool(r["dismissed_at"]), "model_reason": r["model_reason"] or "",
    }


def _tender_live_rows(stages=None):
    sql, args = "SELECT * FROM tenders WHERE bucketed_at IS NULL", []
    if stages:
        sql += " AND stage IN (" + ",".join("?" * len(stages)) + ")"
        args = list(stages)
    conn = db.get_db()
    rows = conn.execute(sql + " ORDER BY COALESCE(sort_order, id) DESC, id DESC", args).fetchall()
    conn.close()
    return rows


def _tender_reminders(within=REMINDER_WINDOW_DAYS):
    out = []
    href = url_for("tender_board", board="calendar")
    for r in _tender_live_rows(OPEN_CARD_STAGES):
        for f, lbl, _ph in TENDER_DATE_FIELDS:
            if not r[f]:
                continue
            d = _day_delta(r[f])
            if d is None or d > within or d < -REMINDER_STALE_DAYS:
                continue
            out.append({"tid": r["id"], "title": r["title"] or "(untitled)", "label": lbl,
                        "iso": r[f], "days": d, "word": _date_word(d),
                        "customer": r["customer_name"] or "", "href": href,
                        "overdue": d < 0, "urgent": 0 <= d <= URGENT_DAYS})
    out.sort(key=lambda e: e["days"])
    return out


@app.route("/")
def home():
    return redirect(url_for("tender_board", board="all"))


@app.route("/tender")
def tender():
    return redirect(url_for("tender_board", board="bidding"))


@app.route("/tender/<board>")
def tender_board(board):
    if board not in TENDER_BOARDS:
        return redirect(url_for("tender_board", board="bidding"))
    db.sweep_tenders()
    if board == "all":
        return _tender_all_view()
    if board == "calendar":
        return _tender_calendar_view()
    if board == "dismissed":
        return _tender_dismissed_view()

    smap = db.source_map()
    stage_keys = [k for k, _l, b in TENDER_STAGES if b in (board, "both")]
    cards_by_stage = {k: [] for k in stage_keys}
    closed = {k: [] for k, _l in TENDER_CLOSED}
    for r in _tender_live_rows():
        card = _tender_card(r, board, smap)
        st = r["stage"]
        if st in cards_by_stage:
            cards_by_stage[st].append(card)
        elif st in closed and board == "bidding":
            closed[st].append(card)
    columns = [{"key": k, "label": TENDER_STAGE_LABEL[k], "cards": cards_by_stage[k]} for k in stage_keys]
    return render_template("tender_board.html", board=board, columns=columns,
                           closed=[{"key": k, "label": TENDER_STAGE_LABEL[k], "cards": closed[k]}
                                   for k, _l in TENDER_CLOSED])


def _calendar_weeks(year, month):
    today = db.today()
    return [[{"day": d.day, "iso": d.isoformat(), "in_month": d.month == month, "today": d == today}
             for d in wk] for wk in calendar.Calendar(firstweekday=0).monthdatescalendar(year, month)]


def _tender_calendar_view():
    today = db.today()
    try:
        year = int(request.args.get("y") or today.year)
        month = int(request.args.get("m") or today.month)
    except (ValueError, TypeError):
        year, month = today.year, today.month
    month = min(max(month, 1), 12)
    year = min(max(year, MIN_CALENDAR_YEAR), MAX_CALENDAR_YEAR)
    events = {}
    smap = db.source_map()
    for r in _tender_live_rows(OPEN_CARD_STAGES):
        for f, lbl, _ph in TENDER_DATE_FIELDS:
            if not r[f]:
                continue
            events.setdefault(r[f], []).append({
                "tid": r["id"], "title": r["title"] or "(untitled)", "label": lbl,
                "customer": r["customer_name"] or "", "color": _source_of(smap, r["source"])["color"]})
    prev_m = datetime.date(year, month, 1) - datetime.timedelta(days=1)
    next_m = (datetime.date(year, month, 28) + datetime.timedelta(days=7)).replace(day=1)
    return render_template("tender_calendar.html", board="calendar",
                           weeks=_calendar_weeks(year, month), events=events,
                           year=year, month=month, month_name=calendar.month_name[month],
                           prev={"y": prev_m.year, "m": prev_m.month},
                           next={"y": next_m.year, "m": next_m.month})


def _tender_dismissed_view():
    conn = db.get_db()
    rows = conn.execute("SELECT * FROM tenders WHERE bucketed_at IS NOT NULL "
                        "ORDER BY bucketed_at DESC").fetchall()
    conn.close()
    smap = db.source_map()
    return render_template("tender_dismissed.html", board="dismissed",
                           cards=[_tender_card(r, "bidding", smap) for r in rows],
                           stage_labels=TENDER_STAGE_LABEL)


def _tender_all_rows(q=None, src=None):
    where, args = ["bucketed_at IS NULL"], []
    if not q:
        where.append("not_relevant_at IS NULL")
        where.append(f"COALESCE({db.CLOSED_ON_SQL} >= ?, 1)")
        args.append(db.days_before_today(db.CLOSED_HIDE_AFTER_DAYS))
    if src:
        where.append("source=?")
        args.append(src)
    if q:
        like = f"%{q}%"
        where.append("(title LIKE ? OR customer_name LIKE ? OR tender_ref LIKE ?)")
        args += [like, like, like]
    conn = db.get_db()
    rows = conn.execute(
        "SELECT * FROM tenders WHERE " + " AND ".join(where) +
        " ORDER BY COALESCE(last_changed, last_seen, created_at) DESC, id DESC", args).fetchall()
    conn.close()
    return rows


def _how_it_reached_bidding(r, passed, info):
    if r["model_reason"]:
        return "the model: " + r["model_reason"]
    if passed:
        return tender_filter.gate_reason(info)
    return "sent on by a person"


def _tender_all_card(r, smap, include):
    src = _source_of(smap, r["source"])
    dl = r["date_submission"]
    d = _day_delta(dl) if dl else None
    hay = " ".join([r["title"] or "", r["customer_name"] or ""])
    passed, info = tender_filter.keyword_gate(hay, include)
    in_bidding = r["stage"] != FEED_STAGE
    diffs = []
    if r["prev_snapshot"] and r["last_changed"]:
        try:
            prev = json.loads(r["prev_snapshot"])
        except (ValueError, TypeError):
            prev = {}
        for f, lbl in FEED_DIFF_FIELDS:
            ov, nv = str(prev.get(f) or ""), str(r[f] or "")
            if ov != nv and (ov or nv):
                diffs.append({"label": lbl, "old": ov, "new": nv})
    return {
        "id": r["id"], "title": r["title"] or "(untitled)",
        "customer": r["customer_name"] or "",
        "source_label": src["label"], "source_color": src["color"],
        "tender_ref": r["tender_ref"] or "",
        "deadline_word": _date_word(d) if d is not None else "",
        "deadline_overdue": d is not None and d < 0,
        "deadline_urgent": d is not None and 0 <= d <= URGENT_DAYS,
        "description": r["description"] or "",
        "not_relevant": bool(r["not_relevant_at"]),
        "now_matches": bool(passed) and not in_bidding,
        "reason": _how_it_reached_bidding(r, passed, info) if in_bidding else tender_filter.gate_reason(info),
        "in_bidding": in_bidding,
        "stage_flag": (f"{TENDER_STAGE_BOARD.get(r['stage'], 'Bidding')}: "
                       f"{TENDER_STAGE_LABEL.get(r['stage'], r['stage'])}") if in_bidding else "",
        "changed": diffs,
    }


def _tender_all_view():
    q = (request.args.get("q") or "").strip()
    src = (request.args.get("src") or "").strip()
    include = db.tender_include_terms()
    smap = db.source_map()
    seen_at = db.get_settings().get("tender_all_seen_at")
    new_cards, earlier = [], []
    for r in _tender_all_rows(q, src):
        card = _tender_all_card(r, smap, include)
        is_new = (not seen_at or (r["created_at"] and r["created_at"] > seen_at)
                  or (r["last_changed"] and r["last_changed"] > seen_at))
        (new_cards if is_new else earlier).append(card)
    if not q and not src:
        db.save_settings({"tender_all_seen_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
    sources = [s for s in db.tender_sources_list() if s["key"] != db.MANUAL_SOURCE["key"]]
    return render_template("tender_all.html", board="all", new_cards=new_cards, earlier=earlier,
                           q=q, src=src, sources=sources, searching=bool(q or src),
                           hide_days=db.CLOSED_HIDE_AFTER_DAYS)


def _tender_exists(conn, tid):
    return conn.execute("SELECT 1 FROM tenders WHERE id=?", (tid,)).fetchone() is not None


@app.route("/tender/card/<int:tid>")
def tender_detail(tid):
    conn = db.get_db()
    t = conn.execute("SELECT * FROM tenders WHERE id=?", (tid,)).fetchone()
    conn.close()
    if not t:
        return "Tender not found", 404
    return render_template("tender_card.html", t=dict(t), sources=db.tender_source_tuples(),
                           stages=TENDER_STAGES, closed_stages=TENDER_CLOSED,
                           date_fields=TENDER_DATE_FIELDS)


@app.route("/tender/card/<int:tid>/save", methods=["POST"])
def tender_save(tid):
    conn = db.get_db()
    if not _tender_exists(conn, tid):
        conn.close()
        return jsonify({"ok": False}), 404
    f = request.form
    source = (f.get("source") or db.MANUAL_SOURCE["key"]).strip()
    if source not in db.source_map():
        source = db.MANUAL_SOURCE["key"]
    fields = {
        "title": (f.get("title") or "").strip(),
        "customer_name": (f.get("customer_name") or "").strip(),
        "source": source,
        "tender_ref": (f.get("tender_ref") or "").strip(),
        "pic": (f.get("pic") or "").strip(),
        "next_action": (f.get("next_action") or "").strip(),
        "notes": (f.get("notes") or "").strip(),
        "contract_value": _num(f.get("contract_value")) or None,
        "payment_status": (f.get("payment_status") or "").strip(),
        "lost_reason": (f.get("lost_reason") or "").strip(),
        "winner_price": _num(f.get("winner_price")) or None,
    }
    for k, _l, _p in TENDER_DATE_FIELDS:
        fields[k] = (f.get(k) or "").strip() or None
    sets = ",".join(f"{k}=?" for k in fields)
    conn.execute(f"UPDATE tenders SET {sets}, updated_at=datetime('now','localtime') WHERE id=?",
                 list(fields.values()) + [tid])
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/tender/card/<int:tid>/stage", methods=["POST"])
def tender_stage(tid):
    stage = (request.form.get("stage") or "").strip()
    if stage not in TENDER_STAGE_KEYS:
        return jsonify({"ok": False, "error": "bad stage"}), 400
    conn = db.get_db()
    row = conn.execute("SELECT stage, title FROM tenders WHERE id=?", (tid,)).fetchone()
    if not row:
        conn.close()
        return jsonify({"ok": False}), 404
    conn.execute("UPDATE tenders SET stage=?, updated_at=datetime('now','localtime') WHERE id=?",
                 (stage, tid))
    order = request.form.get("order")
    if order:
        ids = [int(x) for x in order.split(",") if x.strip().isdigit()]
        n = len(ids)
        for i, rid in enumerate(ids):
            conn.execute("UPDATE tenders SET sort_order=? WHERE id=?", (n - i, rid))
    conn.commit()
    conn.close()
    learned = []
    if stage == LEARNING_STAGE and row["stage"] != LEARNING_STAGE:
        learned = db.learn_keywords_from_title(row["title"])
    return jsonify({"ok": True, "learned": learned})


@app.route("/tender/add", methods=["POST"])
def tender_add():
    stage = (request.form.get("stage") or "spotted").strip()
    if stage not in TENDER_STAGE_KEYS:
        stage = "spotted"
    title = (request.form.get("title") or "").strip() or "New tender"
    conn = db.get_db()
    cur = conn.execute(
        "INSERT INTO tenders(title, source, stage, sort_order) "
        "VALUES (?, 'manual', ?, (SELECT COALESCE(MAX(sort_order),0)+1 FROM tenders))", (title, stage))
    tid = cur.lastrowid
    conn.commit()
    conn.close()
    return jsonify({"ok": True, "id": tid})


def _judge_text(cand):
    title = (cand.get("title") or "").strip()
    kind = (cand.get("procurement_type") or "").strip()
    return f"{title} (Jenis Pengadaan: {kind})" if kind else title


@app.route("/tender/refresh", methods=["POST"])
def tender_refresh():
    include = db.tender_include_terms()
    settings = db.get_settings()
    mode = settings.get("tender_relevance_mode") or "off"
    profile = ai_relevance.build_profile(include)
    judge = ai_relevance.make_judge(mode, settings.get("tender_relevance_model"),
                                    settings.get("tender_relevance_endpoint"))
    counts = {"scanned": 0, "new": 0, "updated": 0, "promoted": 0, "unchanged": 0, "dropped": 0}
    sources = [s for s in db.tender_sources_list() if s["key"] != db.MANUAL_SOURCE["key"]]
    sweep = scraper.fetch_all(sources)
    if sweep.get("busy"):
        return jsonify({"ok": False, "busy": True})
    statuses = {}
    for s in sources:
        res = (sweep.get("sources") or {}).get(s["key"]) or {"status": "error", "candidates": []}
        statuses[s["key"]] = res.get("status") or "error"
        for cand in res.get("candidates") or []:
            if not isinstance(cand, dict):
                continue
            counts["scanned"] += 1
            title = (cand.get("title") or "").strip()
            hay = " ".join([title, cand.get("customer_name") or ""])
            matched, _info = tender_filter.keyword_gate(hay, include)
            model_reason = None
            if not matched and judge is not None:
                matched, why = tender_filter.relevance_check(_judge_text(cand), include, mode=mode,
                                                             profile=profile, judge=judge)
                if matched:
                    model_reason = why.removeprefix(MODEL_REASON_PREFIX)
            status = db.ingest_tender(s["key"], title, cand.get("tender_ref"), cand.get("customer_name"),
                                      deadline=cand.get("deadline"), matched=matched,
                                      description=cand.get("description"), model_reason=model_reason)
            if status in counts:
                counts[status] += 1
    return jsonify({"ok": True, **counts, "sources": statuses})


@app.route("/tender/keyword/add", methods=["POST"])
def tender_keyword_add():
    term = (request.form.get("term") or "").strip()
    if not term:
        return jsonify({"ok": False}), 400
    db.add_tender_keyword(term, origin="manual")
    return jsonify({"ok": True, "term": term})


@app.route("/tender/keyword/remove", methods=["POST"])
def tender_keyword_remove():
    term = (request.form.get("term") or "").strip()
    if not term:
        return jsonify({"ok": False}), 400
    db.remove_tender_keyword(term)
    return jsonify({"ok": True, "term": term})


def _run_update(sql, params):
    conn = db.get_db()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


@app.route("/tender/card/<int:tid>/dismiss", methods=["POST"])
def tender_dismiss(tid):
    _run_update("UPDATE tenders SET dismissed_at=datetime('now','localtime') WHERE id=? "
                "AND dismissed_at IS NULL", (tid,))
    return jsonify({"ok": True})


@app.route("/tender/card/<int:tid>/restore", methods=["POST"])
def tender_restore(tid):
    _run_update("UPDATE tenders SET dismissed_at=NULL, bucketed_at=NULL, not_relevant_at=NULL WHERE id=?", (tid,))
    return jsonify({"ok": True})


@app.route("/tender/card/<int:tid>/promote", methods=["POST"])
def tender_promote(tid):
    conn = db.get_db()
    if not _tender_exists(conn, tid):
        conn.close()
        return jsonify({"ok": False}), 404
    conn.execute("UPDATE tenders SET stage='spotted', matched=1, not_relevant_at=NULL, "
                 "updated_at=datetime('now','localtime') WHERE id=?", (tid,))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/tender/card/<int:tid>/not-relevant", methods=["POST"])
def tender_not_relevant(tid):
    _run_update("UPDATE tenders SET not_relevant_at=datetime('now','localtime') "
                "WHERE id=? AND not_relevant_at IS NULL", (tid,))
    return jsonify({"ok": True})


@app.route("/tender/card/<int:tid>/delete", methods=["POST"])
def tender_delete(tid):
    _run_update("UPDATE tenders SET dismissed_at=COALESCE(dismissed_at, datetime('now','localtime')), "
                "bucketed_at=datetime('now','localtime') WHERE id=?", (tid,))
    return jsonify({"ok": True})


@app.route("/tender/reminders")
def tender_reminders_json():
    rem = _tender_reminders()
    return jsonify({"count": len(rem), "items": rem})


@app.route("/settings")
def settings():
    return render_template("settings.html", settings=db.get_settings(),
                           tender_sources=db.tender_sources_list(),
                           tender_keywords=db.tender_keywords(),
                           openrouter_key_set=bool((os.environ.get(ai_relevance.KEY_VARIABLE) or "").strip()),
                           key_variable=ai_relevance.KEY_VARIABLE,
                           default_api_model=ai_relevance.DEFAULT_API_MODEL)


@app.route("/settings/tender", methods=["POST"])
def settings_tender():
    f = request.form
    if "src_key" in f:
        srcs, seen = [], set()
        for k, l, c in zip(f.getlist("src_key"), f.getlist("src_label"), f.getlist("src_color")):
            k = (k or "").strip().lower()
            if not k or k in seen:
                continue
            seen.add(k)
            srcs.append({"key": k, "label": (l or "").strip() or k,
                         "color": (c or "").strip() or db.MANUAL_SOURCE["color"]})
        if db.MANUAL_SOURCE["key"] not in seen:
            srcs.append(dict(db.MANUAL_SOURCE))
        db.save_settings({"tender_sources": json.dumps(srcs)})
    out = {}
    for k in ("tender_relevance_mode", "tender_relevance_model", "tender_relevance_endpoint"):
        if k in f:
            v = (f.get(k) or "").strip()
            if k == "tender_relevance_mode" and v not in ("off", "ollama", "api"):
                v = "off"
            out[k] = v
    if out:
        db.save_settings(out)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEV, use_reloader=DEV)
