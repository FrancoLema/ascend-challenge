import httpx
import pytest

from app.clients.django_client import (
    DjangoClient,
    DjangoConfigurationError,
    DjangoHTTPError,
    DjangoNetworkError,
    DjangoResponseError,
)


def test_create_enrichment_posts_offer_and_returns_response(monkeypatch):
    calls = []
    offer = {"id": "flight-1", "legs": [{"origin": "JFK"}]}
    result = {"id": "7d48873a-a366-41bf-aaab-b3b3bbfc978a", "status": "pending"}
    monkeypatch.setenv("DJANGO_BASE_URL", "http://django:8000/")
    monkeypatch.setenv("INTERNAL_SERVICE_TOKEN", "test-token")

    def post(url, *, json, headers, timeout):
        calls.append((url, json, headers, timeout))
        return httpx.Response(201, json=result)

    monkeypatch.setattr(httpx, "post", post)
    response = DjangoClient().create_enrichment(offer)

    assert response == result
    assert calls == [
        (
            "http://django:8000/api/v1/internal/enrichments/",
            {"offer": offer},
            {"Authorization": "Bearer test-token"},
            DjangoClient.TIMEOUT_SECONDS,
        )
    ]
    assert DjangoClient.TIMEOUT_SECONDS > 0


@pytest.mark.parametrize(
    "status,message",
    [
        (400, "Django rejected the flight data"),
        (401, "Django authentication failed"),
        (500, "Django server error"),
        (503, "Django persistence is unavailable"),
        (409, "Unexpected Django HTTP status"),
        (200, "Unexpected Django HTTP status"),
        (302, "Unexpected Django HTTP status"),
    ],
)
def test_http_errors_expose_status_without_secrets(monkeypatch, status, message):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda *args, **kwargs: httpx.Response(
            status, json={"error": {"message": "test-token"}}
        ),
    )

    with pytest.raises(DjangoHTTPError) as exc:
        DjangoClient("http://django", "test-token").create_enrichment({})

    assert exc.value.status_code == status
    assert str(exc.value) == message
    assert "test-token" not in str(exc.value)


@pytest.mark.parametrize(
    "error", [httpx.ConnectError("test-token"), httpx.ReadTimeout("test-token")]
)
def test_connection_errors_are_safe(monkeypatch, error):
    def post(*args, **kwargs):
        raise error

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(DjangoNetworkError) as exc:
        DjangoClient("http://django", "test-token").create_enrichment({})

    assert "test-token" not in str(exc.value)
    assert exc.value.__suppress_context__


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(201, text="not json"),
        httpx.Response(201, json=[]),
        httpx.Response(201, json={"status": "pending"}),
        httpx.Response(
            201,
            json={"id": "7d48873a-a366-41bf-aaab-b3b3bbfc978a", "status": "completed"},
        ),
    ],
)
def test_unexpected_responses_fail(monkeypatch, response):
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: response)

    with pytest.raises(DjangoResponseError):
        DjangoClient("http://django", "test-token").create_enrichment({})


@pytest.mark.parametrize("base_url,token", [("", "token"), ("http://django", "")])
def test_missing_configuration_fails(base_url, token):
    with pytest.raises(DjangoConfigurationError):
        DjangoClient(base_url, token)


def test_update_enrichment_patches_identifier_and_payload(monkeypatch):
    calls = []
    update = {"status": "processing", "attempt_count": 1, "result": None, "error": None}
    result = {"id": "enrichment-id", "status": "processing"}

    def patch(url, *, json, headers, timeout):
        calls.append((url, json, headers, timeout))
        return httpx.Response(200, json=result)

    monkeypatch.setattr(httpx, "patch", patch)
    response = DjangoClient("http://django/", "token").update_enrichment(
        "enrichment-id", update
    )

    assert response == result
    assert calls == [
        (
            "http://django/api/v1/internal/enrichments/enrichment-id/",
            update,
            {"Authorization": "Bearer token"},
            DjangoClient.TIMEOUT_SECONDS,
        )
    ]


@pytest.mark.parametrize("response", [httpx.Response(409), httpx.Response(503)])
def test_update_http_errors_are_safe(monkeypatch, response):
    monkeypatch.setattr(httpx, "patch", lambda *args, **kwargs: response)
    with pytest.raises(DjangoHTTPError) as exc:
        DjangoClient("http://django", "secret").update_enrichment(
            "id", {"status": "processing"}
        )
    assert exc.value.status_code == response.status_code
    assert "secret" not in str(exc.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="invalid"),
        httpx.Response(200, json={"id": "wrong", "status": "processing"}),
        httpx.Response(200, json={"id": "id", "status": "pending"}),
    ],
)
def test_update_rejects_invalid_responses(monkeypatch, response):
    monkeypatch.setattr(httpx, "patch", lambda *args, **kwargs: response)
    with pytest.raises(DjangoResponseError):
        DjangoClient("http://django", "secret").update_enrichment(
            "id", {"status": "processing"}
        )


def test_update_network_error_is_safe(monkeypatch):
    def patch(*args, **kwargs):
        raise httpx.ConnectError("secret")

    monkeypatch.setattr(httpx, "patch", patch)
    with pytest.raises(DjangoNetworkError) as exc:
        DjangoClient("http://django", "secret").update_enrichment(
            "id", {"status": "processing"}
        )
    assert "secret" not in str(exc.value)
