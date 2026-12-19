from datetime import datetime, timezone

import httpx
import pytest

from domain_edge.sources import NamecheapClient, SourceError, parse_csv

CSV = '''Name,URL,End Date,Price,Bid Count,Renew Price,GoDaddy Value,Estibot Value
Solar.com,https://www.namecheap.com/market/solar.com/,2026-12-20T10:00:00Z,"$1,200",3,14.5,3000,
,,,,,,,
bad.net,javascript:alert(1),not a date,nan,x,-4,,
'''


def test_parse_csv_reads_money_dates_and_skips_blank_rows():
    a, b = parse_csv(CSV)
    assert (a.name, a.price, a.bid_count, a.renew_price) == ("solar.com", 1200.0, 3, 14.5)
    assert a.end == datetime(2026, 12, 20, 10, tzinfo=timezone.utc)
    assert a.godaddy_value == 3000 and a.estibot_value is None
    assert (b.url, b.end, b.price, b.bid_count, b.renew_price) == (None,) * 5


@pytest.mark.parametrize("text", ["", "foo,bar\n1,2\n", "\x00\x01junk"])
def test_parse_csv_without_domain_column_explains(text):
    with pytest.raises(SourceError, match="domain"):
        parse_csv(text)


def client(handler):
    return NamecheapClient("tok", httpx.Client(transport=httpx.MockTransport(handler)))


def sale(i, **kw):
    return {"id": i, "name": f"d{i}.com", "status": "active", "price": 5, "minBid": 6,
            "endDate": "2026-12-20T10:00:00.000Z", "goDaddyValue": 100, **kw}


def test_active_follows_cursor_with_bearer_token():
    seen = []

    def handler(req):
        seen.append(req)
        if "cursor" not in req.url.params:
            return httpx.Response(200, json={"items": [sale("1")], "hasMore": True, "nextCursor": "c"})
        return httpx.Response(200, json={"items": [sale("2")], "hasMore": False, "nextCursor": None})

    got = client(handler).active()
    assert [(x.id, x.min_bid, x.godaddy_value) for x in got] == [("1", 6, 100), ("2", 6, 100)]
    assert seen[0].headers["authorization"] == "Bearer tok"
    assert all(r.method == "GET" for r in seen)
    assert seen[0].url.path == "/client/api/sales"


def test_active_stops_at_max_pages():
    handler = lambda r: httpx.Response(200, json={"items": [sale("1")], "hasMore": True, "nextCursor": "c"})
    assert len(client(handler).active(max_pages=3)) == 3


@pytest.mark.parametrize("response,match", [
    (httpx.Response(401, json={"code": "E_INVALID_API_TOKEN"}), "token"),
    (httpx.Response(403, json={"code": "ERR_PHONE_NOT_VERIFIED"}), "phone"),
    (httpx.Response(429), "429"),
    (httpx.Response(200, text="<html>"), "unexpected"),
])
def test_api_errors_are_readable(response, match):
    with pytest.raises(SourceError, match=match):
        client(lambda r: response).active()


def test_network_failure_is_a_source_error():
    def handler(req):
        raise httpx.ConnectError("down")
    with pytest.raises(SourceError, match="reach"):
        client(handler).get("1")


def test_banned_account_is_not_told_to_verify_phone():
    response = httpx.Response(403, json={"code": "ERR_USER_BANNED"})
    with pytest.raises(SourceError, match="ERR_USER_BANNED"):
        client(lambda r: response).active()


@pytest.mark.parametrize("items", [None, "x", [1]])
def test_malformed_items_are_a_source_error(items):
    with pytest.raises(SourceError, match="unexpected"):
        client(lambda r: httpx.Response(200, json={"items": items})).active()


def test_csv_rows_are_marked_as_csv():
    assert parse_csv("name\na.com\n")[0].source == "csv"
