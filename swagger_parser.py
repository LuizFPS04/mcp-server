"""
swagger_parser.py — Parser de OpenAPI/Swagger

Carrega specs JSON e YAML, resolve $ref recursivamente,
e extrai endpoints, schemas e metadados da API.
"""

import json
import yaml
import os
from typing import Any


def load_spec(file_path: str) -> dict:
    """Carrega um arquivo OpenAPI/Swagger (JSON ou YAML) e retorna o dict."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Tenta JSON primeiro, depois YAML
    try:
        return json.loads(content)
    except (json.JSONDecodeError, ValueError):
        pass

    try:
        return yaml.safe_load(content)
    except yaml.YAMLError as e:
        raise ValueError(f"Não foi possível parsear o arquivo como JSON ou YAML: {e}")


def resolve_ref(spec: dict, ref: str) -> dict:
    """Resolve uma referência $ref dentro da spec."""
    if not ref.startswith("#/"):
        return {"type": "object", "description": f"External ref: {ref}"}

    parts = ref.lstrip("#/").split("/")
    current = spec
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return {"type": "object", "description": f"Unresolved ref: {ref}"}
    return current


def resolve_schema(spec: dict, schema: Any, depth: int = 0) -> dict:
    """Resolve recursivamente um schema, expandindo $ref."""
    if depth > 15:
        return {"type": "object", "description": "Max depth reached"}

    if not isinstance(schema, dict):
        return {"type": "string"}

    # Resolve $ref
    if "$ref" in schema:
        resolved = resolve_ref(spec, schema["$ref"])
        return resolve_schema(spec, resolved, depth + 1)

    result = dict(schema)

    # Resolve propriedades de objetos
    if "properties" in result:
        resolved_props = {}
        for prop_name, prop_schema in result["properties"].items():
            resolved_props[prop_name] = resolve_schema(spec, prop_schema, depth + 1)
        result["properties"] = resolved_props

    # Resolve items de arrays
    if "items" in result:
        result["items"] = resolve_schema(spec, result["items"], depth + 1)

    # Resolve allOf, oneOf, anyOf
    for keyword in ("allOf", "oneOf", "anyOf"):
        if keyword in result:
            resolved_list = []
            for sub_schema in result[keyword]:
                resolved_list.append(resolve_schema(spec, sub_schema, depth + 1))
            result[keyword] = resolved_list

            # Para allOf, merge as propriedades
            if keyword == "allOf":
                merged = {"type": "object", "properties": {}, "required": []}
                for sub in resolved_list:
                    if "properties" in sub:
                        merged["properties"].update(sub["properties"])
                    if "required" in sub:
                        merged["required"].extend(sub["required"])
                result.update(merged)
                del result["allOf"]

    # Resolve additionalProperties
    if "additionalProperties" in result and isinstance(result["additionalProperties"], dict):
        result["additionalProperties"] = resolve_schema(spec, result["additionalProperties"], depth + 1)

    return result


def extract_request_body_schema(spec: dict, operation: dict) -> dict | None:
    """Extrai e resolve o schema do request body de uma operação."""
    request_body = operation.get("requestBody", {})
    if not request_body:
        # OpenAPI 2.x: body parameter
        for param in operation.get("parameters", []):
            if param.get("in") == "body" and "schema" in param:
                return resolve_schema(spec, param["schema"])
        return None

    # Resolve $ref do requestBody
    if "$ref" in request_body:
        request_body = resolve_ref(spec, request_body["$ref"])

    content = request_body.get("content", {})
    # Prioriza application/json
    for media_type in ("application/json", "application/x-www-form-urlencoded", "multipart/form-data"):
        if media_type in content:
            schema = content[media_type].get("schema", {})
            return resolve_schema(spec, schema)

    # Fallback: pega o primeiro content type
    if content:
        first_ct = next(iter(content))
        schema = content[first_ct].get("schema", {})
        return resolve_schema(spec, schema)

    return None


def extract_response_schemas(spec: dict, operation: dict) -> dict:
    """Extrai e resolve os schemas de response de uma operação."""
    responses = operation.get("responses", {})
    result = {}

    for status_code, response_data in responses.items():
        if "$ref" in response_data:
            response_data = resolve_ref(spec, response_data["$ref"])

        # OpenAPI 3.x
        content = response_data.get("content", {})
        if content:
            for media_type in ("application/json", "*/*"):
                if media_type in content:
                    schema = content[media_type].get("schema", {})
                    result[str(status_code)] = {
                        "description": response_data.get("description", ""),
                        "schema": resolve_schema(spec, schema)
                    }
                    break
            else:
                first_ct = next(iter(content))
                schema = content[first_ct].get("schema", {})
                result[str(status_code)] = {
                    "description": response_data.get("description", ""),
                    "schema": resolve_schema(spec, schema)
                }
        # OpenAPI 2.x
        elif "schema" in response_data:
            result[str(status_code)] = {
                "description": response_data.get("description", ""),
                "schema": resolve_schema(spec, response_data["schema"])
            }
        else:
            result[str(status_code)] = {
                "description": response_data.get("description", ""),
                "schema": None
            }

    return result


def extract_parameters(spec: dict, operation: dict, path_params: list = None) -> list:
    """Extrai e resolve os parâmetros de uma operação."""
    params = []
    all_params = list(path_params or []) + list(operation.get("parameters", []))

    for param in all_params:
        if "$ref" in param:
            param = resolve_ref(spec, param["$ref"])

        param_info = {
            "name": param.get("name", ""),
            "in": param.get("in", ""),
            "required": param.get("required", False),
            "description": param.get("description", ""),
        }

        if "schema" in param:
            param_info["schema"] = resolve_schema(spec, param["schema"])
        elif "type" in param:
            param_info["schema"] = {"type": param["type"]}
            if "format" in param:
                param_info["schema"]["format"] = param["format"]
            if "enum" in param:
                param_info["schema"]["enum"] = param["enum"]

        params.append(param_info)

    return params


def extract_endpoints(spec: dict) -> list:
    """Extrai todos os endpoints da spec com detalhes completos."""
    endpoints = []
    paths = spec.get("paths", {})
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}

    for route, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        # Parâmetros a nível de path
        path_level_params = path_item.get("parameters", [])

        for method, operation in path_item.items():
            if method.lower() not in http_methods:
                continue
            if not isinstance(operation, dict):
                continue

            endpoint = {
                "method": method.upper(),
                "route": route,
                "operation_id": operation.get("operationId", ""),
                "summary": operation.get("summary", ""),
                "description": operation.get("description", ""),
                "tags": operation.get("tags", []),
                "parameters": extract_parameters(spec, operation, path_level_params),
                "request_body": extract_request_body_schema(spec, operation),
                "responses": extract_response_schemas(spec, operation),
                "security": operation.get("security", spec.get("security", [])),
            }
            endpoints.append(endpoint)

    return endpoints


def get_spec_summary(spec: dict) -> dict:
    """Retorna um resumo da spec."""
    info = spec.get("info", {})
    servers = spec.get("servers", [])

    # OpenAPI 2.x compat
    if not servers and "host" in spec:
        scheme = (spec.get("schemes") or ["https"])[0]
        base_path = spec.get("basePath", "")
        servers = [{"url": f"{scheme}://{spec['host']}{base_path}"}]

    endpoints = extract_endpoints(spec)
    methods_count = {}
    tags = set()
    for ep in endpoints:
        m = ep["method"]
        methods_count[m] = methods_count.get(m, 0) + 1
        for t in ep.get("tags", []):
            tags.add(t)

    return {
        "title": info.get("title", "Unknown API"),
        "version": info.get("version", ""),
        "description": info.get("description", ""),
        "servers": servers,
        "total_endpoints": len(endpoints),
        "methods": methods_count,
        "tags": sorted(tags),
        "openapi_version": spec.get("openapi", spec.get("swagger", "unknown")),
    }


def get_schemas(spec: dict) -> dict:
    """Retorna todos os schemas da spec, resolvidos."""
    # OpenAPI 3.x
    schemas = spec.get("components", {}).get("schemas", {})
    # OpenAPI 2.x fallback
    if not schemas:
        schemas = spec.get("definitions", {})

    resolved = {}
    for name, schema in schemas.items():
        resolved[name] = resolve_schema(spec, schema)

    return resolved
