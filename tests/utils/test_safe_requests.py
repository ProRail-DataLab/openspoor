import pytest

from openspoor.utils import safe_requests


@pytest.fixture
def invalid_url():
    return "nonexistant://prorail.nl"


@pytest.fixture
def count_url():
    base_url = (
        "http://mapservices.prorail.nl/"
        "arcgis/rest/services/Kadastraal_004/MapServer/5/query"
    )
    params = (
        "?where=(KADSLEUTEL='ANM00G3774') and (KADGEM='ANM00')"
        "&f=json&returnGeometry=true&spatialRel=esriSpatialRelIntersects"
        "&geometry="
        "{"
        '"xmin":0,"ymin":0,"xmax":500000,"ymax":800000,'
        '"spatialReference":{"wkid":28992}'
        "}"
        "&geometryType=esriGeometryEnvelope&inSR=28992"
        "&outFields=*&outSR=28992&returnCountOnly=True"
    )
    return base_url + params


@pytest.fixture
def base_safe_requests():
    return safe_requests.SafeRequest(max_retry=3, time_between=0.5)


def test_get_string_failure(invalid_url):
    with pytest.raises(Exception):  # This is a bit generic
        # as the exception raised varies on where you run this
        safe_requests.SafeRequest(max_retry=2, time_between=0.01).get_string(
            "GET", invalid_url
        )


def test_get_string_success(base_safe_requests, count_url):
    assert isinstance(base_safe_requests.get_string("GET", count_url), str)


def test_get_json_success(base_safe_requests, count_url):
    assert isinstance(base_safe_requests.get_json("GET", count_url), dict)


def test_post_json_success(base_safe_requests):
    request = {}

    class MockResponse:
        status = 200
        data = b'{"success": true}'

    class MockPool:
        def request_encode_body(self, request_type, url, body=None):
            request.update({"method": request_type, "url": url, "body": body})
            return MockResponse()

    base_safe_requests.pool = MockPool()
    base_safe_requests.time_between = 0

    result = base_safe_requests.get_json(
        "POST", "https://example.test/endpoint", {"item": "value"}
    )

    assert result == {"success": True}
    assert request == {
        "method": "POST",
        "url": "https://example.test/endpoint",
        "body": '{"item": "value"}',
    }
