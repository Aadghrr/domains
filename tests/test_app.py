from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from domain_edge.app import create_app
from domain_edge.models import Listing
from domain_edge.sources import SourceError

END = datetime.now(timezone.utc) + timedelta(hours=3)


class FakeClient:
    def __init__(self, fail=False):
        self.fail = fail

    def active(self, max_pages=10):
        if self.fail:
            raise SourceError("Namecheap rejected the API token.")
        return [Listing("7", "solar.com", min_bid=10, end=END, last_sold_price=20000,
                        godaddy_value=3000, url="https://example.test/solar")]

    def get(self, sale_id):
        return Listing(sale_id, "solar.com", price=20, status="sold")


def app(tmp_path, client=None):
    return TestClient(create_app(tmp_path / "t.db", lambda: client), follow_redirects=True)


def test_empty_app_explains_how_to_load_data(tmp_path):
    page = app(tmp_path).get("/").text
    assert "NAMECHEAP_API_TOKEN" in page and "Upload" in page


def test_refresh_ranks_listing_then_paper_trade_settles(tmp_path):
    web = app(tmp_path, FakeClient())
    page = web.post("/refresh").text
    assert "solar.com" in page and "Buy" in page
    assert "solar.com" in web.post("/paper", data={"listing_id": "7"}).text
    assert "would have won" in web.post("/paper/refresh").text


def test_refresh_without_token_or_with_error_keeps_data(tmp_path):
    assert "NAMECHEAP_API_TOKEN" in app(tmp_path).post("/refresh").text
    app(tmp_path, FakeClient()).post("/refresh")
    page = app(tmp_path, FakeClient(fail=True)).post("/refresh").text
    assert "rejected" in page and "solar.com" in page


def test_upload_good_and_bad_files(tmp_path):
    web = app(tmp_path)
    ok = web.post("/upload", files={"file": ("a.csv", b"name,price\nkite.com,5\n")}).text
    assert "kite.com" in ok
    bad = web.post("/upload", files={"file": ("a.csv", b"\xff\xfe nonsense")}).text
    assert "domain column" in bad and "kite.com" in bad


def test_offer_flags_arbitrage(tmp_path):
    web = app(tmp_path, FakeClient())
    web.post("/refresh")
    page = web.post("/offers", data={"domain": "solar.com", "price": "900", "venue": "Sedo"}).text
    assert "Arbitrage" in page and "Sedo" in page


def test_settings_saved_and_invalid_ones_rejected(tmp_path):
    web = app(tmp_path)
    good = dict(budget="900", hold_years="3", commission="0.2", required_return="0.5")
    assert 'value="900' in web.post("/settings", data=good).text
    for bad in (dict(budget="nan"), dict(hold_years="0"), dict(commission="2")):
        page = web.post("/settings", data=good | {"budget": "700"} | bad).text
        assert "Settings not saved" in page and 'value="900' in page


def test_sample_data_is_labelled(tmp_path):
    page = app(tmp_path).post("/demo").text
    assert "Sample data" in page and ".example" not in page.split("<table")[0]


@pytest.mark.parametrize("headers", [{"origin": "https://evil.test"},
                                     {"sec-fetch-site": "cross-site"}])
def test_cross_site_post_rejected(tmp_path, headers):
    assert app(tmp_path).post("/demo", headers=headers).status_code == 403


def test_unknown_host_rejected(tmp_path):
    assert app(tmp_path).get("/", headers={"host": "evil.test"}).status_code == 400


def test_domain_names_are_escaped(tmp_path):
    web = app(tmp_path)
    page = web.post("/upload", files={"file": ("a.csv", b"name,price\n<script>x.com,5\n")}).text
    assert "<script>x" not in page


def test_page_shows_price_age_and_withdrawn_auction_disappears(tmp_path):
    client = FakeClient()
    web = app(tmp_path, client)
    assert "Prices as of" in web.post("/refresh").text
    client.active = lambda max_pages=10: []
    assert "solar.com" not in web.post("/refresh").text


def test_negative_money_reads_naturally(tmp_path):
    page = app(tmp_path).post("/demo").text
    assert "-$" in page and "$-" not in page
