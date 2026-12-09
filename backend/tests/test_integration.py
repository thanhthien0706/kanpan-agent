import os
import re

import httpx2
import pytest

BASE_URL = os.environ.get("PM_BASE_URL")

pytestmark = pytest.mark.skipif(not BASE_URL, reason="PM_BASE_URL is not set")


def test_root_serves_frontend():
    response = httpx2.get(f"{BASE_URL}/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Welcome back" in response.text


def test_frontend_assets_load():
    html = httpx2.get(f"{BASE_URL}/").text
    assets = set(re.findall(r'(?:src|href)="(/_next/[^"]+)"', html))
    assert any(".js" in asset for asset in assets)
    assert any(".css" in asset for asset in assets)
    for asset in assets:
        assert httpx2.get(f"{BASE_URL}{asset}").status_code == 200, asset


def test_hello_returns_json():
    response = httpx2.get(f"{BASE_URL}/api/hello")
    assert response.status_code == 200
    assert response.json() == {"message": "hello"}
