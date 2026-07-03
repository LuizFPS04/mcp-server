"""
test_generator.py — Gerador de testes Jest e Postman Collection

Gera testes Jest (JavaScript) baseados em templates e Postman Collections
a partir dos endpoints e mocks gerados.
"""

import json
from typing import Any

from mock_generator import generate_mock_for_endpoint


def _js_value(value: Any) -> str:
    """Converte um valor Python para literal JavaScript."""
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
        return f"'{escaped}'"
    elif isinstance(value, bool):
        return "true" if value else "false"
    elif value is None:
        return "null"
    elif isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, indent=4)
    else:
        return str(value)


def _build_url_with_params(route: str, param_mocks: dict) -> str:
    """Constrói a URL substituindo path params."""
    url = route
    for name, value in param_mocks.get("path", {}).items():
        url = url.replace(f"{{{name}}}", f"${{{_js_value(value)}}}")
    return url


def _build_query_string(param_mocks: dict) -> str:
    """Gera objeto de query params para axios."""
    query = param_mocks.get("query", {})
    if not query:
        return ""
    return json.dumps(query, ensure_ascii=False, indent=8)


def generate_jest_tests(
    endpoint: dict,
    spec: dict | None = None,
    base_url: str = "http://localhost:3000",
    mock_count: int = 1,
) -> str:
    """Gera arquivo de testes Jest para um endpoint."""
    mock_data = generate_mock_for_endpoint(endpoint, spec, mock_count)
    method = endpoint["method"].lower()
    route = endpoint["route"]
    summary = endpoint.get("summary", route)
    operation_id = endpoint.get("operation_id", "").replace("-", "_") or f"{method}_{route.replace('/', '_').strip('_')}"

    # Build URL com path params
    url_path = route
    for name, value in mock_data["parameter_mocks"].get("path", {}).items():
        url_path = url_path.replace(f"{{{name}}}", str(value))

    # Query params
    query_params = mock_data["parameter_mocks"].get("query", {})
    has_query = bool(query_params)

    # Request body
    request_mock = mock_data["request_mocks"][0] if mock_data["request_mocks"] else None
    has_body = request_mock is not None

    # Responses
    responses = endpoint.get("responses", {})
    success_codes = [c for c in responses if c.startswith("2")]
    error_codes = [c for c in responses if c.startswith("4") or c.startswith("5")]

    # Security
    has_security = bool(endpoint.get("security"))

    lines = []
    lines.append("const axios = require('axios');")
    lines.append("")
    lines.append(f"const BASE_URL = '{base_url}';")
    lines.append("")

    # Dados mock
    if has_body:
        lines.append(f"// Dados mock para {method.upper()} {route}")
        lines.append(f"const mockData = {json.dumps(request_mock, indent=4, ensure_ascii=False)};")
        lines.append("")

    if query_params:
        lines.append(f"// Query parameters mock")
        lines.append(f"const mockQueryParams = {json.dumps(query_params, indent=4, ensure_ascii=False)};")
        lines.append("")

    # Describe block
    lines.append(f"describe('{method.upper()} {route} - {summary}', () => {{")

    # Axios config helper
    if has_security:
        lines.append("    // Helper: headers com autenticação")
        lines.append("    const authHeaders = {")
        lines.append("        headers: {")
        lines.append("            'Authorization': 'Bearer TOKEN_DE_TESTE',")
        lines.append("            'Content-Type': 'application/json'")
        lines.append("        }")
        lines.append("    };")
        lines.append("")
        lines.append("    const noAuthHeaders = {")
        lines.append("        headers: { 'Content-Type': 'application/json' }")
        lines.append("    };")
        lines.append("")

    # ---- Happy path ----
    lines.append("    // === Happy Path ===")
    expected_status = success_codes[0] if success_codes else "200"
    
    if method in ("get", "delete", "head"):
        lines.append(f"    it('deve retornar status {expected_status} com requisição válida', async () => {{")
        config_parts = []
        if has_query:
            config_parts.append(f"params: mockQueryParams")
        if has_security:
            config_parts.append("...authHeaders")
        config = ""
        if config_parts:
            config = ", { " + ", ".join(config_parts) + " }"
        lines.append(f"        const response = await axios.{method}(`${{BASE_URL}}{url_path}`{config});")
        lines.append(f"        expect(response.status).toBe({expected_status});")
    else:
        lines.append(f"    it('deve retornar status {expected_status} com dados válidos', async () => {{")
        config = ""
        if has_security:
            config = ", authHeaders"
        if has_body:
            lines.append(f"        const response = await axios.{method}(`${{BASE_URL}}{url_path}`, mockData{config});")
        else:
            lines.append(f"        const response = await axios.{method}(`${{BASE_URL}}{url_path}`, {{}}{config});")
        lines.append(f"        expect(response.status).toBe({expected_status});")

    # Validar estrutura de response
    if expected_status in responses:
        resp_schema = responses[expected_status].get("schema")
        if resp_schema and resp_schema.get("type") == "object" and "properties" in resp_schema:
            lines.append("        // Valida estrutura do response")
            for prop_name in list(resp_schema["properties"].keys())[:5]:
                lines.append(f"        expect(response.data).toHaveProperty('{prop_name}');")
        elif resp_schema and resp_schema.get("type") == "array":
            lines.append("        // Valida que retorna um array")
            lines.append("        expect(Array.isArray(response.data)).toBe(true);")

    lines.append("    });")
    lines.append("")

    # ---- Campos obrigatórios ----
    if has_body and endpoint.get("request_body", {}).get("required"):
        required_fields = endpoint["request_body"].get("required", [])
        if required_fields:
            lines.append("    // === Validação de campos obrigatórios ===")
            for field in required_fields[:3]:  # Limita a 3 para não ficar gigante
                lines.append(f"    it('deve rejeitar quando campo obrigatório \"{field}\" está ausente', async () => {{")
                lines.append(f"        const incompleteData = {{ ...mockData }};")
                lines.append(f"        delete incompleteData.{field};")
                lines.append("")
                lines.append("        try {")
                config = ", authHeaders" if has_security else ""
                lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, incompleteData{config});")
                lines.append("            fail('Deveria ter lançado erro');")
                lines.append("        } catch (error) {")
                lines.append("            expect(error.response.status).toBe(400);")
                lines.append("        }")
                lines.append("    });")
                lines.append("")

    # ---- Tipos inválidos ----
    if has_body:
        lines.append("    // === Tipos inválidos ===")
        lines.append(f"    it('deve rejeitar quando body tem tipos inválidos', async () => {{")
        lines.append("        const invalidData = {")
        
        properties = endpoint.get("request_body", {}).get("properties", {})
        for i, (prop_name, prop_schema) in enumerate(list(properties.items())[:4]):
            prop_type = prop_schema.get("type", "string")
            # Inverte o tipo
            if prop_type == "string":
                invalid_val = "12345"
            elif prop_type in ("integer", "number"):
                invalid_val = "'não_é_número'"
            elif prop_type == "boolean":
                invalid_val = "'não_é_booleano'"
            elif prop_type == "array":
                invalid_val = "'não_é_array'"
            else:
                invalid_val = "null"
            comma = "," if i < min(len(properties), 4) - 1 else ""
            lines.append(f"            {prop_name}: {invalid_val}{comma}")
        
        lines.append("        };")
        lines.append("")
        lines.append("        try {")
        config = ", authHeaders" if has_security else ""
        lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, invalidData{config});")
        lines.append("            // Se a API aceitar, verifica se houve tratamento")
        lines.append("            // Algumas APIs fazem coerção de tipos")
        lines.append("        } catch (error) {")
        lines.append("            expect([400, 422]).toContain(error.response.status);")
        lines.append("        }")
        lines.append("    });")
        lines.append("")

    # ---- Edge cases ----
    lines.append("    // === Edge Cases ===")
    if has_body:
        lines.append(f"    it('deve lidar com body vazio', async () => {{")
        lines.append("        try {")
        config = ", authHeaders" if has_security else ""
        lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, {{}}{config});")
        lines.append("        } catch (error) {")
        lines.append("            expect(error.response.status).toBeGreaterThanOrEqual(400);")
        lines.append("        }")
        lines.append("    });")
        lines.append("")
    
    lines.append(f"    it('deve retornar 404 para rota inexistente', async () => {{")
    lines.append("        try {")
    lines.append(f"            await axios.{method}(`${{BASE_URL}}/rota/inexistente/99999`);")
    lines.append("        } catch (error) {")
    lines.append("            expect(error.response.status).toBe(404);")
    lines.append("        }")
    lines.append("    });")
    lines.append("")

    # ---- Autenticação ----
    if has_security:
        lines.append("    // === Autenticação ===")
        lines.append(f"    it('deve rejeitar requisição sem token de autenticação', async () => {{")
        lines.append("        try {")
        if has_body:
            lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, mockData, noAuthHeaders);")
        else:
            lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, noAuthHeaders);")
        lines.append("        } catch (error) {")
        lines.append("            expect([401, 403]).toContain(error.response.status);")
        lines.append("        }")
        lines.append("    });")
        lines.append("")

        lines.append(f"    it('deve rejeitar requisição com token inválido', async () => {{")
        lines.append("        try {")
        lines.append("            const invalidAuth = {")
        lines.append("                headers: { 'Authorization': 'Bearer token_invalido_123' }")
        lines.append("            };")
        if has_body:
            lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, mockData, invalidAuth);")
        else:
            lines.append(f"            await axios.{method}(`${{BASE_URL}}{url_path}`, invalidAuth);")
        lines.append("        } catch (error) {")
        lines.append("            expect([401, 403]).toContain(error.response.status);")
        lines.append("        }")
        lines.append("    });")
        lines.append("")

    lines.append("});")

    return "\n".join(lines)


def generate_jest_tests_bulk(
    endpoints: list,
    spec: dict | None = None,
    base_url: str = "http://localhost:3000",
) -> str:
    """Gera um arquivo Jest com testes para múltiplos endpoints."""
    all_tests = []
    all_tests.append("const axios = require('axios');")
    all_tests.append("")
    all_tests.append(f"const BASE_URL = '{base_url}';")
    all_tests.append("")
    all_tests.append("// Timeout estendido para testes de API")
    all_tests.append("jest.setTimeout(30000);")
    all_tests.append("")

    for endpoint in endpoints:
        # Gera sem o header (axios import e BASE_URL) pois já está no topo
        test_code = generate_jest_tests(endpoint, spec, base_url)
        # Remove as linhas de import/BASE_URL duplicadas
        lines = test_code.split("\n")
        filtered = [l for l in lines if not l.startswith("const axios") and not l.startswith("const BASE_URL")]
        all_tests.append("\n".join(filtered))
        all_tests.append("")

    return "\n".join(all_tests)


def generate_postman_collection(
    endpoints: list,
    spec: dict | None = None,
    base_url: str = "http://localhost:3000",
    collection_name: str = "API Tests",
) -> dict:
    """Gera uma Postman Collection v2.1 com requests para todos os endpoints."""
    from mock_generator import generate_mock_for_endpoint

    items = []

    # Agrupa por tag
    tag_groups: dict[str, list] = {}
    for endpoint in endpoints:
        tags = endpoint.get("tags", ["Sem Tag"])
        tag = tags[0] if tags else "Sem Tag"
        if tag not in tag_groups:
            tag_groups[tag] = []
        tag_groups[tag].append(endpoint)

    for tag, tag_endpoints in tag_groups.items():
        folder_items = []

        for endpoint in tag_endpoints:
            mock_data = generate_mock_for_endpoint(endpoint, spec)
            method = endpoint["method"]
            route = endpoint["route"]

            # URL parts
            url_raw = f"{base_url}{route}"
            path_parts = [p for p in route.split("/") if p]

            # Substituir path params com variáveis Postman
            for name, value in mock_data["parameter_mocks"].get("path", {}).items():
                url_raw = url_raw.replace(f"{{{name}}}", str(value))

            # Query params
            query = []
            for name, value in mock_data["parameter_mocks"].get("query", {}).items():
                query.append({"key": name, "value": str(value)})

            # Request item
            request_item = {
                "name": f"{method} {route} - {endpoint.get('summary', '')}",
                "request": {
                    "method": method,
                    "header": [
                        {"key": "Content-Type", "value": "application/json"},
                    ],
                    "url": {
                        "raw": url_raw,
                        "host": [base_url.replace("http://", "").replace("https://", "")],
                        "path": path_parts,
                        "query": query,
                    },
                },
                "response": [],
            }

            # Auth header
            if endpoint.get("security"):
                request_item["request"]["header"].append({
                    "key": "Authorization",
                    "value": "Bearer {{auth_token}}",
                })

            # Body
            if mock_data["request_mocks"]:
                request_item["request"]["body"] = {
                    "mode": "raw",
                    "raw": json.dumps(mock_data["request_mocks"][0], indent=2, ensure_ascii=False),
                    "options": {"raw": {"language": "json"}},
                }

            # Test script (valida status code)
            success_codes = [c for c in endpoint.get("responses", {}) if c.startswith("2")]
            expected = success_codes[0] if success_codes else "200"

            request_item["event"] = [{
                "listen": "test",
                "script": {
                    "type": "text/javascript",
                    "exec": [
                        f'pm.test("Status code is {expected}", function () {{',
                        f'    pm.response.to.have.status({expected});',
                        '});',
                        '',
                        'pm.test("Response time is less than 2000ms", function () {',
                        '    pm.expect(pm.response.responseTime).to.be.below(2000);',
                        '});',
                        '',
                        'pm.test("Response has JSON body", function () {',
                        '    pm.response.to.be.json;',
                        '});',
                    ]
                }
            }]

            folder_items.append(request_item)

        items.append({
            "name": tag,
            "item": folder_items,
        })

    collection = {
        "info": {
            "name": collection_name,
            "description": "Collection gerada automaticamente pelo QA Forge MCP",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": items,
        "variable": [
            {"key": "base_url", "value": base_url},
            {"key": "auth_token", "value": "SEU_TOKEN_AQUI"},
        ],
    }

    return collection
