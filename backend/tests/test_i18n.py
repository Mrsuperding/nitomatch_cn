"""Chinese strings, the CHINESE HUD option and the LAN address shown on the phone."""

from fastapi.testclient import TestClient

from nitomatch.core import api
from nitomatch.sports.badminton.api import HudSettings
from nitomatch.sports.badminton.i18n import HUD_STRINGS, shot_label


def test_every_hud_string_has_a_chinese_version():
    assert set(HUD_STRINGS["zh"]) == set(HUD_STRINGS["en"])
    assert all(isinstance(v, str) and v for v in HUD_STRINGS["zh"].values())


def test_a_chinese_hud_is_accepted_by_the_api():
    assert HudSettings(lang="zh").lang == "zh"
    assert shot_label("serve_short", "zh") not in ("", "?")


def test_the_network_route_lists_the_urls_for_the_phone():
    client = TestClient(api.app)
    response = client.get("/api/network")
    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"port", "addresses", "urls"}
    assert data["port"] == 8000
    assert all(not address.startswith("127.") for address in data["addresses"])
    assert all(url.startswith("http://") and url.endswith(":8000") for url in data["urls"])
