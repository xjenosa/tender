import os
import datetime
import unittest
from unittest import mock

import tests
import db
import scraper
import ai_relevance
from app import app

PUMP_TITLE = "Pengadaan Sea Water Lift Pump 125 HP for CBU PHE OSES"
GOODS_TITLE = "Pengadaan Material Pressure Controller PWD"
SERVICE_TITLE = "Jasa Fire Suppression System Maintenance Services"
MODEL_WHY = "goods that a pump supplier could quote"


def tender_row(title):
    conn = db.get_db()
    row = conn.execute("SELECT * FROM tenders WHERE title=?", (title,)).fetchone()
    conn.close()
    return row


def clear_tenders():
    conn = db.get_db()
    conn.execute("DELETE FROM tenders")
    conn.commit()
    conn.close()


class PagesTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_every_view_renders(self):
        for path in ("/tender/all", "/tender/bidding", "/tender/fulfillment", "/tender/calendar",
                     "/tender/dismissed", "/settings", "/tender/reminders"):
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_root_lands_on_all_tenders(self):
        self.assertTrue(self.client.get("/").headers["Location"].endswith("/tender/all"))

    def test_rail_lists_every_view(self):
        html = self.client.get("/tender/bidding").get_data(as_text=True)
        for label in ("All Tenders", "Bidding", "Fulfillment", "Calendar", "Dismissed"):
            self.assertIn(label, html)

    def test_settings_shows_seeded_keywords_and_civd(self):
        html = self.client.get("/settings").get_data(as_text=True)
        self.assertIn('data-term="pompa"', html)
        self.assertIn("CIVD SKK Migas", html)

    def test_settings_says_a_key_is_set_without_showing_it(self):
        with mock.patch.dict(os.environ, {ai_relevance.KEY_VARIABLE: "sk-or-secret-value"}):
            html = self.client.get("/settings").get_data(as_text=True)
        self.assertIn(">OpenRouter</option>", html)
        self.assertIn("OpenRouter key found", html)
        self.assertNotIn("sk-or-secret-value", html)

    def test_settings_says_when_no_key_is_set(self):
        with mock.patch.dict(os.environ, {ai_relevance.KEY_VARIABLE: ""}):
            html = self.client.get("/settings").get_data(as_text=True)
        self.assertIn("No OpenRouter key", html)
        self.assertIn(ai_relevance.KEY_VARIABLE, html)


class RefreshTest(unittest.TestCase):
    def setUp(self):
        clear_tenders()
        db.save_settings({"tender_relevance_mode": "off"})
        self.client = app.test_client()

    def refresh(self):
        return self.client.post("/tender/refresh").get_json()

    def test_refresh_reads_both_saved_pages_and_spots_keyword_matches(self):
        res = self.refresh()
        self.assertTrue(res["ok"])
        self.assertEqual(res["scanned"], 12)
        self.assertEqual(res["new"], 12)
        self.assertEqual(res["sources"]["civd"], "ok")
        self.assertEqual(tender_row(PUMP_TITLE)["stage"], "spotted")
        self.assertEqual(tender_row(SERVICE_TITLE)["stage"], "feed")
        self.assertIn("Jenis Pengadaan: Barang", tender_row(PUMP_TITLE)["description"])

    def test_second_refresh_changes_nothing(self):
        self.refresh()
        res = self.refresh()
        self.assertEqual(res["new"], 0)
        self.assertEqual(res["unchanged"], 12)

    def test_all_tenders_lists_every_listing_and_marks_the_ones_in_bidding(self):
        self.refresh()
        pump_id, service_id = tender_row(PUMP_TITLE)["id"], tender_row(SERVICE_TITLE)["id"]
        html = self.client.get("/tender/all").get_data(as_text=True)
        self.assertIn(SERVICE_TITLE, html)
        self.assertIn(PUMP_TITLE, html)
        self.assertIn(f'class="tacard inbid" data-id="{pump_id}"', html)
        self.assertIn("Bidding: Spotted", html)
        self.assertIn(f'data-open-tender="{pump_id}"', html)
        self.assertNotIn(f'data-promote="{pump_id}"', html)
        self.assertIn(f'class="tacard" data-id="{service_id}"', html)
        self.assertIn(f'data-promote="{service_id}"', html)

    def test_search_finds_a_listing_already_in_bidding(self):
        self.refresh()
        html = self.client.get("/tender/all?q=sea+water").get_data(as_text=True)
        self.assertIn(PUMP_TITLE, html)
        self.assertNotIn(SERVICE_TITLE, html)

    def test_all_tenders_says_how_a_listing_reached_bidding(self):
        self.refresh_with_model()
        html = self.client.get("/tender/all").get_data(as_text=True)
        self.assertIn("matched: pump", html)
        self.assertIn("the model: " + MODEL_WHY, html)

    def refresh_with_model(self, why=MODEL_WHY):
        seen = []

        def judge(text, profile):
            seen.append(text)
            return ("Jenis Pengadaan: Barang" in text), why
        db.save_settings({"tender_relevance_mode": "ollama"})
        with mock.patch.object(ai_relevance, "make_judge", return_value=judge):
            res = self.refresh()
        return res, seen

    def test_model_promotes_goods_it_is_shown(self):
        res, seen = self.refresh_with_model()
        self.assertEqual(tender_row(GOODS_TITLE)["stage"], "spotted")
        self.assertEqual(tender_row(SERVICE_TITLE)["stage"], "feed")
        self.assertNotIn(PUMP_TITLE + " (Jenis", " ".join(seen))
        self.assertTrue(all("570a6511" not in text for text in seen))
        self.assertEqual(res["scanned"], 12)

    def test_model_reason_is_kept_and_a_keyword_match_has_none(self):
        self.refresh_with_model()
        self.assertEqual(tender_row(GOODS_TITLE)["model_reason"], MODEL_WHY)
        self.assertIsNone(tender_row(PUMP_TITLE)["model_reason"])

    def test_board_and_card_show_the_model_reason(self):
        self.refresh_with_model()
        board = self.client.get("/tender/bidding").get_data(as_text=True)
        self.assertIn('class="tcard-why"', board)
        self.assertIn(MODEL_WHY, board)
        card = self.client.get(f"/tender/card/{tender_row(GOODS_TITLE)['id']}").get_data(as_text=True)
        self.assertIn("Why the model sent it", card)
        self.assertIn(MODEL_WHY, card)
        pump_card = self.client.get(f"/tender/card/{tender_row(PUMP_TITLE)['id']}").get_data(as_text=True)
        self.assertNotIn("Why the model sent it", pump_card)

    def test_model_reason_is_escaped(self):
        self.refresh_with_model(why="<script>alert(1)</script>")
        board = self.client.get("/tender/bidding").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", board)
        self.assertIn("&lt;script&gt;", board)

    def test_unreachable_source_reports_error_and_keeps_data(self):
        self.refresh()
        with mock.patch.object(scraper.CivdAdapter, "fetch", side_effect=OSError("offline")):
            res = self.client.post("/tender/refresh").get_json()
        self.assertEqual(res["sources"]["civd"], "error")
        self.assertIsNotNone(tender_row(PUMP_TITLE))


class IngestTest(unittest.TestCase):
    def setUp(self):
        clear_tenders()

    def test_change_detection(self):
        self.assertEqual(db.ingest_tender("civd", "Pengadaan Pompa X", "REF-1", "Buyer", matched=True), "new")
        self.assertEqual(db.ingest_tender("civd", "Pengadaan Pompa X", "REF-1", "Buyer", matched=True), "unchanged")
        self.assertEqual(db.ingest_tender("civd", "Pengadaan Pompa X v2", "REF-1", "Buyer", matched=True), "updated")

    def test_a_later_match_promotes_a_feed_listing(self):
        self.assertEqual(db.ingest_tender("civd", "Kabel", "R3", matched=False), "new")
        self.assertEqual(db.ingest_tender("civd", "Kabel", "R3", matched=True), "promoted")

    def last_seen_yesterday(self, ref):
        conn = db.get_db()
        conn.execute("UPDATE tenders SET last_seen=datetime('now','localtime','-1 day') WHERE tender_ref=?", (ref,))
        conn.commit()
        conn.close()

    def rows_titled(self, title):
        conn = db.get_db()
        rows = conn.execute("SELECT id, tender_ref, stage FROM tenders WHERE title=? ORDER BY id", (title,)).fetchall()
        conn.close()
        return [(r["id"], r["tender_ref"], r["stage"]) for r in rows]

    def test_a_revised_listing_keeps_its_card(self):
        db.ingest_tender("civd", "Pengadaan Pompa Revisizz", "OLD-ID", "Buyer A", matched=True)
        tid = tender_row("Pengadaan Pompa Revisizz")["id"]
        conn = db.get_db()
        conn.execute("UPDATE tenders SET stage='preparing' WHERE id=?", (tid,))
        conn.commit()
        conn.close()
        self.last_seen_yesterday("OLD-ID")
        self.assertEqual(db.ingest_tender("civd", "Pengadaan Pompa Revisizz", "NEW-ID", "Buyer A", matched=True),
                         "updated")
        self.assertEqual(self.rows_titled("Pengadaan Pompa Revisizz"), [(tid, "NEW-ID", "preparing")])

    def test_two_listings_alike_in_one_refresh_stay_apart(self):
        db.ingest_tender("civd", "Pengadaan Rig Twinzz", "ID-A", "Buyer B")
        db.ingest_tender("civd", "Pengadaan Rig Twinzz", "ID-B", "Buyer B")
        self.assertEqual([ref for _i, ref, _s in self.rows_titled("Pengadaan Rig Twinzz")], ["ID-A", "ID-B"])

    def test_another_buyer_is_another_listing(self):
        db.ingest_tender("civd", "Pengadaan Kabel Buyerzz", "ID-C", "Buyer C")
        self.last_seen_yesterday("ID-C")
        db.ingest_tender("civd", "Pengadaan Kabel Buyerzz", "ID-D", "Buyer D")
        self.assertEqual(len(self.rows_titled("Pengadaan Kabel Buyerzz")), 2)

    def test_a_feed_listing_the_model_promotes_later_keeps_the_reason(self):
        db.ingest_tender("civd", "Kabel", "R4", matched=False)
        self.assertEqual(db.ingest_tender("civd", "Kabel", "R4", matched=True, model_reason="cable is goods"),
                         "promoted")
        self.assertEqual(tender_row("Kabel")["model_reason"], "cable is goods")


class BellAndCalendarTest(unittest.TestCase):
    def setUp(self):
        clear_tenders()
        self.client = app.test_client()
        today = db.today().isoformat()
        db.ingest_tender("civd", "Pengadaan Pompa Bellzz", "BELL-1", deadline=today, matched=True)
        db.ingest_tender("civd", "Pengadaan Kabel Feedzz", "BELL-2", deadline=today, matched=False)
        db.ingest_tender("civd", "Pengadaan Pompa Lostzz", "BELL-3", deadline=today, matched=True)
        lost = tender_row("Pengadaan Pompa Lostzz")["id"]
        self.client.post(f"/tender/card/{lost}/stage", data={"stage": "lost"})

    def test_bell_lists_only_open_cards(self):
        titles = [i["title"] for i in self.client.get("/tender/reminders").get_json()["items"]]
        self.assertEqual(titles, ["Pengadaan Pompa Bellzz"])

    def test_calendar_lists_only_open_cards(self):
        html = self.client.get("/tender/calendar").get_data(as_text=True)
        self.assertIn("Bellzz", html)
        self.assertNotIn("Feedzz", html)
        self.assertNotIn("Lostzz", html)


class ClosedWindowTest(unittest.TestCase):
    CLOSED_ON = datetime.date(2026, 9, 1)

    def setUp(self):
        clear_tenders()
        self.client = app.test_client()
        closed = self.CLOSED_ON.isoformat()
        db.ingest_tender("civd", "Pengadaan Kabel Closedzz", "WIN-1", deadline=closed, matched=False)
        db.ingest_tender("civd", "Pengadaan Pompa Workedzz", "WIN-2", deadline=closed, matched=True)

    def days_after_closing(self, days):
        return mock.patch.object(db, "today", return_value=self.CLOSED_ON + datetime.timedelta(days=days))

    def all_tenders(self, query=""):
        return self.client.get("/tender/all" + query).get_data(as_text=True)

    def test_a_closed_listing_stays_listed_for_30_days(self):
        with self.days_after_closing(30):
            html = self.all_tenders()
        self.assertIn("Closedzz", html)
        self.assertIn("Workedzz", html)

    def test_after_30_days_it_leaves_the_list_but_search_finds_it(self):
        with self.days_after_closing(31):
            html = self.all_tenders()
            self.assertIn("Closedzz", self.all_tenders("?q=closedzz"))
            self.assertIn("Workedzz", self.all_tenders("?q=workedzz"))
        self.assertNotIn("Closedzz", html)
        self.assertNotIn("Workedzz", html)

    def test_after_60_days_a_listing_never_sent_on_is_deleted(self):
        with self.days_after_closing(60):
            self.client.get("/tender/bidding")
        self.assertIsNotNone(tender_row("Pengadaan Kabel Closedzz"))
        with self.days_after_closing(61):
            self.client.get("/tender/bidding")
        self.assertIsNone(tender_row("Pengadaan Kabel Closedzz"))
        self.assertIsNotNone(tender_row("Pengadaan Pompa Workedzz"))

    def test_a_listing_without_a_deadline_counts_from_when_it_was_last_seen(self):
        db.ingest_tender("civd", "Pengadaan Kabel Undatedzz", "WIN-3", matched=False)
        later = datetime.date.today() + datetime.timedelta(days=61)
        with mock.patch.object(db, "today", return_value=later):
            self.client.get("/tender/bidding")
        self.assertIsNone(tender_row("Pengadaan Kabel Undatedzz"))


class SeedKeywordTest(unittest.TestCase):
    def test_a_new_seed_keyword_reaches_an_existing_database(self):
        with mock.patch.object(db, "DEFAULT_INCLUDE_TERMS", db.DEFAULT_INCLUDE_TERMS + ["seedzz"]):
            db.init_db()
        try:
            self.assertIn("seedzz", db.tender_include_terms())
        finally:
            db.remove_tender_keyword("seedzz")

    def test_a_seed_keyword_someone_removed_stays_removed(self):
        db.remove_tender_keyword("pompa")
        try:
            db.init_db()
            self.assertNotIn("pompa", db.tender_include_terms())
        finally:
            db.add_tender_keyword("pompa", origin="manual")


class DatabaseChoiceTest(unittest.TestCase):
    def test_tender_db_picks_another_database(self):
        self.assertEqual(db.database_path({"TENDER_DB": os.path.join("data", "demo.db")}),
                         os.path.abspath(os.path.join("data", "demo.db")))

    def test_without_it_the_database_is_in_data(self):
        self.assertEqual(db.database_path({}), os.path.join(db.REPO_ROOT, "data", "tender.db"))


class FeedActionsTest(unittest.TestCase):
    def setUp(self):
        clear_tenders()
        self.client = app.test_client()
        db.ingest_tender("civd", "Pengadaan Kabel Listrik", "FEED-1", "Buyer", matched=False)
        self.tid = tender_row("Pengadaan Kabel Listrik")["id"]

    def test_not_relevant_hides_but_search_finds(self):
        self.client.post(f"/tender/card/{self.tid}/not-relevant")
        self.assertNotIn("Kabel Listrik", self.client.get("/tender/all").get_data(as_text=True))
        self.assertIn("Kabel Listrik", self.client.get("/tender/all?q=kabel").get_data(as_text=True))

    def test_send_to_bidding(self):
        self.client.post(f"/tender/card/{self.tid}/not-relevant")
        self.client.post(f"/tender/card/{self.tid}/promote")
        row = tender_row("Pengadaan Kabel Listrik")
        self.assertEqual((row["stage"], row["matched"], row["not_relevant_at"]), ("spotted", 1, None))
        html = self.client.get("/tender/all").get_data(as_text=True)
        self.assertIn(f'class="tacard inbid" data-id="{self.tid}"', html)
        self.assertIn("sent on by a person", html)

    def test_card_detail_and_save(self):
        self.assertEqual(self.client.get(f"/tender/card/{self.tid}").status_code, 200)
        self.client.post(f"/tender/card/{self.tid}/save",
                         data={"title": "Pengadaan Kabel Listrik", "customer_name": "New buyer",
                               "contract_value": "1.500.000", "source": "civd"})
        row = tender_row("Pengadaan Kabel Listrik")
        self.assertEqual(row["customer_name"], "New buyer")
        self.assertEqual(row["contract_value"], 1500000)

    def test_delete_goes_to_dismissed_and_restores(self):
        self.client.post(f"/tender/card/{self.tid}/delete")
        self.assertIn("Kabel Listrik", self.client.get("/tender/dismissed").get_data(as_text=True))
        self.assertNotIn("Kabel Listrik", self.client.get("/tender/all").get_data(as_text=True))
        self.client.post(f"/tender/card/{self.tid}/restore")
        self.assertIsNone(tender_row("Pengadaan Kabel Listrik")["bucketed_at"])


class LearningTest(unittest.TestCase):
    def setUp(self):
        clear_tenders()
        self.client = app.test_client()

    def test_submitting_a_bid_learns_its_words(self):
        tid = self.client.post("/tender/add", data={"title": "Pengadaan Widgetzz Smokezz"}).get_json()["id"]
        learned = self.client.post(f"/tender/card/{tid}/stage", data={"stage": "submitted"}).get_json()["learned"]
        self.assertIn("widgetzz", learned)
        self.assertIn("widgetzz", [t.lower() for t in db.tender_include_terms()])

    def test_cooldown_blocks_relearning_but_not_a_manual_add(self):
        db.add_tender_keyword("cooldownzz", origin="manual")
        db.remove_tender_keyword("cooldownzz")
        self.assertFalse(db.add_tender_keyword("cooldownzz", origin="learned"))
        self.assertTrue(db.add_tender_keyword("cooldownzz", origin="manual"))

    def test_keyword_routes(self):
        self.client.post("/tender/keyword/add", data={"term": "routezz"})
        self.assertIn("routezz", db.tender_include_terms())
        self.client.post("/tender/keyword/remove", data={"term": "routezz"})
        self.assertNotIn("routezz", db.tender_include_terms())


if __name__ == "__main__":
    unittest.main()
