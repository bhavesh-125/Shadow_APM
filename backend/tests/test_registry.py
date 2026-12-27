
import pytest


BASE_URL = "/api-registry"


def create_api_payload(**overrides):
    payload = {
        "name": "Movie Booking API",
        "base_url": "http://localhost:9001",
    }
    payload.update(overrides)
    return payload


def test_register_api_success(client):
    response = client.post(BASE_URL, json=create_api_payload())

    assert response.status_code == 201

    data = response.json()
    assert data["name"] == "Movie Booking API"
    assert data["base_url"] == "http://localhost:9001"
    assert data["environment"] == "development"
    assert data["is_active"] is True
    assert data["id"] is not None
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "AB", "base_url": "http://localhost:9001"},
        {"name": "Movie Booking API", "base_url": "ftp://localhost:9001"},
        {"name": "Movie Booking API", "base_url": "http://"},
        {"name": "Movie Booking API", "base_url": "http://user:pass@example.com"},
        {"name": "Movie Booking API", "base_url": "http://example.com?key=value"},
        {
            "name": "Movie Booking API",
            "base_url": "http://localhost:9001",
            "environment": "testing",
        },
    ],
)
def test_register_api_rejects_invalid_data(client, payload):
    response = client.post(BASE_URL, json=payload)

    assert response.status_code == 422


def test_list_registered_apis(client):
    client.post(BASE_URL, json=create_api_payload())
    client.post(
        BASE_URL,
        json=create_api_payload(
            name="Movie Booking Staging API",
            base_url="http://localhost:9002",
            environment="staging",
        ),
    )

    response = client.get(BASE_URL)

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["name"] == "Movie Booking API"
    assert data[1]["name"] == "Movie Booking Staging API"


def test_list_registered_apis_pagination(client):
    for port in range(9001, 9004):
        client.post(
            BASE_URL,
            json=create_api_payload(
                name=f"Movie API {port}",
                base_url=f"http://localhost:{port}",
            ),
        )

    response = client.get(BASE_URL, params={"skip": 1, "limit": 1})

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Movie API 9002"


def test_retrieve_registered_api(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    response = client.get(f"{BASE_URL}/{api_id}")

    assert response.status_code == 200
    assert response.json()["id"] == api_id
    assert response.json()["name"] == "Movie Booking API"


def test_retrieve_nonexistent_api(client):
    response = client.get(f"{BASE_URL}/999999")

    assert response.status_code == 404


def test_update_registered_api(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    response = client.patch(
        f"{BASE_URL}/{api_id}",
        json={"name": "Updated Movie Booking API"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Movie Booking API"
    assert response.json()["base_url"] == "http://localhost:9001"


def test_update_registered_api_base_url(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    response = client.patch(
        f"{BASE_URL}/{api_id}",
        json={"base_url": "http://localhost:9010/"},
    )

    assert response.status_code == 200
    assert response.json()["base_url"] == "http://localhost:9010"


def test_update_registered_api_rejects_empty_payload(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    response = client.patch(f"{BASE_URL}/{api_id}", json={})

    assert response.status_code == 422


def test_update_registered_api_rejects_null_fields(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    response = client.patch(
        f"{BASE_URL}/{api_id}",
        json={"name": None},
    )

    assert response.status_code == 422


def test_update_nonexistent_api(client):
    response = client.patch(
        f"{BASE_URL}/999999",
        json={"name": "Updated API"},
    )

    assert response.status_code == 404


def test_disable_and_enable_registered_api(client):
    create_response = client.post(BASE_URL, json=create_api_payload())
    api_id = create_response.json()["id"]

    disable_response = client.patch(
        f"{BASE_URL}/{api_id}",
        json={"is_active": False},
    )

    assert disable_response.status_code == 200
    assert disable_response.json()["is_active"] is False

    enable_response = client.patch(
        f"{BASE_URL}/{api_id}",
        json={"is_active": True},
    )

    assert enable_response.status_code == 200
    assert enable_response.json()["is_active"] is True


def test_register_duplicate_base_url(client):
    client.post(BASE_URL, json=create_api_payload())

    response = client.post(
        BASE_URL,
        json=create_api_payload(name="Duplicate Movie API"),
    )

    assert response.status_code == 409


def test_update_to_existing_base_url(client):
    first_response = client.post(BASE_URL, json=create_api_payload())

    second_response = client.post(
        BASE_URL,
        json=create_api_payload(
            name="Second Movie API",
            base_url="http://localhost:9002",
        ),
    )

    first_id = first_response.json()["id"]

    response = client.patch(
        f"{BASE_URL}/{first_id}",
        json={"base_url": "http://localhost:9002"},
    )

    assert response.status_code == 409

    # The failed update must not change the original URL.
    retrieve_response = client.get(f"{BASE_URL}/{first_id}")
    assert retrieve_response.json()["base_url"] == "http://localhost:9001"
