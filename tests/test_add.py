import pytest

from add import jp_from_title, order_urls, source_for

URLS = [
    "https://game8.jp/pazudora/820399",
    "https://altema.jp/pazudora/dungeon/1161",
    "https://xn--0ck4aw2h.gamewith.jp/article/show/574144",
    "https://appmedia.jp/pazudora/256520",
]


def test_appmedia_first_then_fixed_order():
    assert [s for s, _ in order_urls(URLS)] == ["appmedia", "game8", "altema", "gamewith"]


def test_urls_kept_with_their_source():
    assert dict(order_urls(URLS))["gamewith"] == URLS[2]


def test_gamewith_punycode_subdomain():
    assert source_for(URLS[2]) == "gamewith"


def test_single_url_still_works():
    assert order_urls([URLS[0]]) == [("game8", URLS[0])]


def test_unknown_site_rejected():
    with pytest.raises(ValueError, match="Don't know which site"):
        order_urls(["https://example.com/x"])


def test_duplicate_site_rejected():
    with pytest.raises(ValueError, match="game8"):
        order_urls([URLS[0], "https://game8.jp/pazudora/1"])


def test_jp_from_title():
    html = "<title>【パズドラ】天穹チャレンジの攻略や対策とおすすめパーティ</title>"
    assert jp_from_title(html) == "天穹チャレンジ"
    assert jp_from_title("<html></html>") == ""


def test_port_in_use():
    import socket
    from add import port_in_use
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    assert port_in_use(port)
    server.close()
    assert not port_in_use(port)
