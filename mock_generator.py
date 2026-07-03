"""
mock_generator.py — Gerador de Mocks baseado em schema OpenAPI

Gera dados falsos inteligentes usando Faker (pt_BR) e heurísticas
baseadas no nome do campo e tipo do schema.
"""

import random
import string
import uuid
from datetime import datetime, timedelta
from typing import Any

from faker import Faker

fake = Faker("pt_BR")


# Heurísticas: se o nome do campo contém a chave, usa o gerador correspondente
FIELD_HEURISTICS = {
    "email": lambda: fake.email(),
    "e_mail": lambda: fake.email(),
    "nome": lambda: fake.name(),
    "name": lambda: fake.name(),
    "first_name": lambda: fake.first_name(),
    "last_name": lambda: fake.last_name(),
    "primeiro_nome": lambda: fake.first_name(),
    "sobrenome": lambda: fake.last_name(),
    "telefone": lambda: fake.phone_number(),
    "phone": lambda: fake.phone_number(),
    "celular": lambda: fake.cellphone_number(),
    "cpf": lambda: fake.cpf(),
    "cnpj": lambda: fake.cnpj(),
    "rg": lambda: str(random.randint(100000000, 999999999)),
    "endereco": lambda: fake.address(),
    "address": lambda: fake.address(),
    "logradouro": lambda: fake.street_name(),
    "street": lambda: fake.street_name(),
    "bairro": lambda: fake.bairro(),
    "cidade": lambda: fake.city(),
    "city": lambda: fake.city(),
    "estado": lambda: fake.estado_sigla(),
    "state": lambda: fake.state(),
    "cep": lambda: fake.postcode(),
    "zip": lambda: fake.postcode(),
    "postal": lambda: fake.postcode(),
    "pais": lambda: fake.country(),
    "country": lambda: fake.country(),
    "url": lambda: fake.url(),
    "website": lambda: fake.url(),
    "avatar": lambda: fake.image_url(),
    "image": lambda: fake.image_url(),
    "descricao": lambda: fake.sentence(nb_words=10),
    "description": lambda: fake.sentence(nb_words=10),
    "observacao": lambda: fake.sentence(nb_words=8),
    "titulo": lambda: fake.sentence(nb_words=5),
    "title": lambda: fake.sentence(nb_words=5),
    "empresa": lambda: fake.company(),
    "company": lambda: fake.company(),
    "senha": lambda: fake.password(length=12),
    "password": lambda: fake.password(length=12),
    "data_nascimento": lambda: fake.date_of_birth(minimum_age=18, maximum_age=80).isoformat(),
    "birth": lambda: fake.date_of_birth(minimum_age=18, maximum_age=80).isoformat(),
    "numero": lambda: str(random.randint(1, 9999)),
    "number": lambda: str(random.randint(1, 9999)),
    "complemento": lambda: f"Apto {random.randint(1, 999)}" if random.choice([True, False]) else f"Bloco {random.choice(string.ascii_uppercase)}",
}


def _match_heuristic(field_name: str) -> str | None:
    """Tenta encontrar uma heurística pelo nome do campo."""
    lower = field_name.lower()
    for key, generator in FIELD_HEURISTICS.items():
        if key in lower:
            return generator()
    return None


def generate_mock_value(
    schema: dict,
    field_name: str = "",
    spec: dict | None = None,
    depth: int = 0
) -> Any:
    """Gera um valor mock baseado no schema OpenAPI."""
    if depth > 10:
        return None

    if not isinstance(schema, dict):
        return "mock_value"

    # Se tem enum, escolhe um valor aleatório
    if "enum" in schema:
        return random.choice(schema["enum"])

    # Se tem example, usa
    if "example" in schema:
        return schema["example"]

    # Se tem default, usa
    if "default" in schema:
        return schema["default"]

    schema_type = schema.get("type", "string")
    schema_format = schema.get("format", "")

    # Tenta heurística pelo nome do campo primeiro
    if field_name and schema_type == "string":
        heuristic = _match_heuristic(field_name)
        if heuristic is not None:
            return heuristic

    # String
    if schema_type == "string":
        if schema_format == "date":
            return fake.date_this_decade().isoformat()
        elif schema_format == "date-time":
            return fake.date_time_this_decade().isoformat() + "Z"
        elif schema_format == "email":
            return fake.email()
        elif schema_format == "uuid":
            return str(uuid.uuid4())
        elif schema_format == "uri" or schema_format == "url":
            return fake.url()
        elif schema_format == "ipv4":
            return fake.ipv4()
        elif schema_format == "ipv6":
            return fake.ipv6()
        elif schema_format == "binary" or schema_format == "byte":
            return "dGVzdA=="  # base64 "test"
        elif schema_format == "password":
            return fake.password(length=12)

        # Verifica min/max length
        min_len = schema.get("minLength", 5)
        max_len = schema.get("maxLength", 50)
        length = random.randint(min(min_len, max_len), max(min_len, max_len))
        return fake.text(max_nb_chars=max(length, 10))[:length]

    # Integer
    elif schema_type == "integer":
        minimum = schema.get("minimum", 1)
        maximum = schema.get("maximum", 10000)
        if schema_format == "int64":
            maximum = min(maximum, 2**53)
        return random.randint(int(minimum), int(maximum))

    # Number (float)
    elif schema_type == "number":
        minimum = schema.get("minimum", 0.0)
        maximum = schema.get("maximum", 10000.0)
        return round(random.uniform(float(minimum), float(maximum)), 2)

    # Boolean
    elif schema_type == "boolean":
        return random.choice([True, False])

    # Array
    elif schema_type == "array":
        items_schema = schema.get("items", {"type": "string"})
        min_items = schema.get("minItems", 1)
        max_items = schema.get("maxItems", 3)
        count = random.randint(min_items, max_items)
        return [
            generate_mock_value(items_schema, field_name, spec, depth + 1)
            for _ in range(count)
        ]

    # Object
    elif schema_type == "object" or "properties" in schema:
        properties = schema.get("properties", {})
        if not properties and "additionalProperties" in schema:
            # Map type
            additional = schema["additionalProperties"]
            return {
                f"key_{i}": generate_mock_value(additional, f"key_{i}", spec, depth + 1)
                for i in range(2)
            }

        obj = {}
        for prop_name, prop_schema in properties.items():
            obj[prop_name] = generate_mock_value(prop_schema, prop_name, spec, depth + 1)
        return obj

    # Fallback
    return "mock_value"


def generate_mock_for_endpoint(endpoint: dict, spec: dict | None = None, count: int = 1) -> dict:
    """
    Gera mocks completos para um endpoint.
    
    Retorna:
    {
        "endpoint": "POST /api/users",
        "request_mocks": [ {...}, ... ],
        "response_mocks": { "200": [{...}], "400": [{...}] },
        "parameter_mocks": { "path": {...}, "query": {...}, "header": {...} }
    }
    """
    result = {
        "endpoint": f"{endpoint['method']} {endpoint['route']}",
        "request_mocks": [],
        "response_mocks": {},
        "parameter_mocks": {"path": {}, "query": {}, "header": {}},
    }

    # Mock do request body
    if endpoint.get("request_body"):
        for _ in range(count):
            mock = generate_mock_value(endpoint["request_body"], "", spec)
            result["request_mocks"].append(mock)

    # Mock das responses
    for status_code, resp_data in endpoint.get("responses", {}).items():
        schema = resp_data.get("schema")
        if schema:
            result["response_mocks"][status_code] = [
                generate_mock_value(schema, "", spec) for _ in range(count)
            ]

    # Mock dos parâmetros
    for param in endpoint.get("parameters", []):
        param_in = param.get("in", "query")
        param_name = param.get("name", "")
        param_schema = param.get("schema", {"type": "string"})

        if param_in in ("path", "query", "header"):
            result["parameter_mocks"][param_in][param_name] = generate_mock_value(
                param_schema, param_name, spec
            )

    return result


def generate_mocks_bulk(endpoints: list, spec: dict | None = None, count: int = 1) -> list:
    """Gera mocks para múltiplos endpoints."""
    return [generate_mock_for_endpoint(ep, spec, count) for ep in endpoints]
