from django.urls import reverse


def test_admin_requires_login(client):
    url = reverse("admin:index")

    response = client.get(url)

    assert response.status_code == 302
    assert response.url.startswith(reverse("admin:login"))
