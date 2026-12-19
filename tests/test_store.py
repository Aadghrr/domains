from datetime import datetime, timedelta, timezone

from domain_edge.models import Listing, Settings
from domain_edge.store import Store

NOW = datetime(2026, 12, 19, tzinfo=timezone.utc)


def test_active_excludes_ended_and_round_trips(tmp_path):
    s = Store(tmp_path / "a.db")
    live = Listing("1", "a.com", end=NOW + timedelta(days=1), price=3)
    s.save_listings([live, Listing("2", "b.com", end=NOW - timedelta(days=1)),
                     Listing("3", "c.com", status="sold")])
    assert s.active(NOW) == [live]


def test_same_domain_from_another_source_replaces_old_row(tmp_path):
    s = Store(tmp_path / "a.db")
    s.save_listings([Listing("csv:a.com", "a.com")])
    s.save_listings([Listing("77", "a.com")])
    assert [x.id for x in s.active(NOW)] == ["77"]


def test_settings_and_offers_persist(tmp_path):
    s = Store(tmp_path / "a.db")
    assert s.settings() == Settings()
    s.save_settings(Settings(budget=900))
    s.save_offer("A.com", 50, "Sedo")
    again = Store(tmp_path / "a.db")
    assert again.settings().budget == 900
    assert again.offers() == {"a.com": (50, "Sedo")}


def test_pick_keeps_first_max_bid_and_records_result(tmp_path):
    s = Store(tmp_path / "a.db")
    s.add_pick("1", "a.com", 40, NOW)
    s.add_pick("1", "a.com", 99, NOW)
    s.update_pick("1", "sold", 30)
    [p] = s.picks()
    assert (p["max_bid"], p["status"], p["final_price"]) == (40, "sold", 30)
