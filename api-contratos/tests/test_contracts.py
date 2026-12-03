from datetime import date, timedelta


def make_contract(**overrides):
    contract = {
        "number": "C-001",
        "supplier": "Test Supplier",
        "value": 1500.5,
        "start_date": "2026-01-01",
        "expiration_date": "2026-12-31",
        "status": "active",
    }
    contract.update(overrides)
    return contract


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200


def test_create_contract(client):
    response = client.post("/contracts", json=make_contract())
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["number"] == "C-001"


def test_create_duplicate_number_returns_409(client):
    client.post("/contracts", json=make_contract())
    response = client.post("/contracts", json=make_contract())
    assert response.status_code == 409


def test_create_negative_value_returns_422(client):
    response = client.post("/contracts", json=make_contract(value=-5))
    assert response.status_code == 422


def test_create_expiration_before_start_returns_422(client):
    response = client.post(
        "/contracts",
        json=make_contract(start_date="2026-06-01", expiration_date="2026-01-01"),
    )
    assert response.status_code == 422


def test_list_contracts(client):
    client.post("/contracts", json=make_contract(number="C-001"))
    client.post("/contracts", json=make_contract(number="C-002"))
    response = client.get("/contracts")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_contract(client):
    created = client.post("/contracts", json=make_contract()).json()
    response = client.get(f"/contracts/{created['id']}")
    assert response.status_code == 200
    assert response.json()["supplier"] == "Test Supplier"


def test_get_missing_contract_returns_404(client):
    response = client.get("/contracts/999")
    assert response.status_code == 404


def test_update_only_value_keeps_other_fields(client):
    created = client.post("/contracts", json=make_contract()).json()
    response = client.patch(f"/contracts/{created['id']}", json={"value": 2000})
    assert response.status_code == 200
    body = response.json()
    assert body["value"] == 2000
    assert body["supplier"] == "Test Supplier"


def test_update_invalid_dates_returns_422(client):
    created = client.post("/contracts", json=make_contract()).json()
    response = client.patch(
        f"/contracts/{created['id']}", json={"expiration_date": "2025-01-01"}
    )
    assert response.status_code == 422


def test_delete_contract(client):
    created = client.post("/contracts", json=make_contract()).json()
    response = client.delete(f"/contracts/{created['id']}")
    assert response.status_code == 204
    assert client.get(f"/contracts/{created['id']}").status_code == 404


def test_expiring_returns_only_contracts_expiring_soon(client):
    today = date.today()

    def create(number, start_offset, expiration_offset):
        client.post(
            "/contracts",
            json=make_contract(
                number=number,
                start_date=str(today + timedelta(days=start_offset)),
                expiration_date=str(today + timedelta(days=expiration_offset)),
            ),
        )

    create("SOON", -100, 10)
    create("LATER", -100, 200)
    create("EXPIRED", -200, -5)

    response = client.get("/contracts/expiring")
    assert [c["number"] for c in response.json()] == ["SOON"]

    response = client.get("/contracts/expiring?days=365")
    assert [c["number"] for c in response.json()] == ["SOON", "LATER"]