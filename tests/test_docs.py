async def test_swagger_ui_loads(client):
    response = await client.get("/docs")

    assert response.status_code == 200
    assert "swagger-ui" in response.text


async def test_openapi_documents_the_error_shape_on_every_operation(client):
    schema = (await client.get("/openapi.json")).json()

    error = schema["components"]["schemas"]["ErrorResponse"]
    assert set(error["properties"]) == {"code", "message", "field"}
    assert "HTTPValidationError" not in schema["components"]["schemas"]
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            for status in ("422", "500"):
                ref = operation["responses"][status]["content"]["application/json"]["schema"]
                assert ref == {"$ref": "#/components/schemas/ErrorResponse"}, (method, path, status)
