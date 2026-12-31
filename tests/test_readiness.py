"""GET /readyz answers for this cell's real schema and API role; the kit's own suite proves the 503 cases."""


def test_readyz_reaches_this_cells_tables_without_a_sign_in(client):
    response = client.get("/readyz")
    assert (response.status_code, response.json()) == (200, {"status": "ready"})
