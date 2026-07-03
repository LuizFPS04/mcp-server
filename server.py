"""
QA Forge MCP Server — Gerador Automático de Mocks e Testes

Um MCP Server que ingere documentação Swagger/OpenAPI e fornece
ferramentas para gerar mocks, testes Jest e Postman Collections.
"""

import json
import os
import sys

# Adiciona o diretório do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.fastmcp import FastMCP

from swagger_parser import (
    load_spec,
    extract_endpoints,
    get_spec_summary,
    get_schemas,
)
from mock_generator import (
    generate_mock_for_endpoint,
    generate_mocks_bulk,
)
from test_generator import (
    generate_jest_tests,
    generate_jest_tests_bulk,
    generate_postman_collection,
)
from test_runner import run_jest_tests, save_test_file, setup_jest_project
from llm_helper import generate_smart_tests, generate_smart_mocks, generate_documentation

# ==========================
# Estado global do servidor
# ==========================
_state = {
    "spec": None,
    "spec_path": None,
    "endpoints": [],
}

# ==========================
# Inicializar MCP Server
# ==========================
mcp = FastMCP(
    "qa-forge",
    instructions="""QA Forge — Gerador Automático de Mocks e Testes para APIs.

Este servidor MCP ingere documentação Swagger/OpenAPI e fornece ferramentas para:
1. Carregar e explorar specs de API
2. Gerar dados mock inteligentes baseados nos schemas
3. Criar testes Jest automatizados
4. Gerar Postman Collections
5. Executar os testes gerados

Fluxo típico de uso:
1. load_swagger → carregar um arquivo Swagger/OpenAPI
2. list_endpoints → ver os endpoints disponíveis
3. generate_mocks → gerar dados falsos para um endpoint
4. generate_jest_tests → criar testes Jest
5. run_tests → executar os testes gerados
""",
)

# ================================
# Resources (dados consultáveis)
# ================================

@mcp.resource("swagger://summary")
def swagger_summary() -> str:
    """Resumo da spec Swagger/OpenAPI carregada, incluindo info, servers e total de endpoints."""
    if not _state["spec"]:
        return json.dumps({"error": "Nenhuma spec carregada. Use a tool 'load_swagger' primeiro."})

    summary = get_spec_summary(_state["spec"])
    summary["file"] = _state["spec_path"]
    return json.dumps(summary, indent=2, ensure_ascii=False)


@mcp.resource("swagger://schemas")
def swagger_schemas() -> str:
    """Todos os schemas/components definidos na spec Swagger/OpenAPI carregada."""
    if not _state["spec"]:
        return json.dumps({"error": "Nenhuma spec carregada. Use a tool 'load_swagger' primeiro."})

    schemas = get_schemas(_state["spec"])
    return json.dumps(schemas, indent=2, ensure_ascii=False)


# ================================
# Tools (ações executáveis)
# ================================

@mcp.tool()
def load_swagger(file_path: str) -> str:
    """
    Carrega um arquivo Swagger/OpenAPI (JSON ou YAML).

    Args:
        file_path: Caminho absoluto para o arquivo swagger.json ou swagger.yaml

    Returns:
        Resumo da API carregada com total de endpoints encontrados.
    """
    try:
        spec = load_spec(file_path)
        endpoints = extract_endpoints(spec)

        _state["spec"] = spec
        _state["spec_path"] = file_path
        _state["endpoints"] = endpoints

        summary = get_spec_summary(spec)
        return json.dumps({
            "status": "success",
            "message": f"Spec carregada com sucesso: {summary['title']} v{summary['version']}",
            "total_endpoints": len(endpoints),
            "methods": summary["methods"],
            "tags": summary["tags"],
            "servers": summary["servers"],
        }, indent=2, ensure_ascii=False)

    except FileNotFoundError:
        return json.dumps({"status": "error", "message": f"Arquivo não encontrado: {file_path}"})
    except Exception as e:
        return json.dumps({"status": "error", "message": f"Erro ao carregar spec: {str(e)}"})


@mcp.tool()
def list_endpoints(tag: str = "", method: str = "") -> str:
    """
    Lista todos os endpoints da spec carregada, com filtros opcionais.

    Args:
        tag: Filtrar por tag (ex: "clientes", "beneficiarios"). Vazio = todos.
        method: Filtrar por método HTTP (ex: "GET", "POST"). Vazio = todos.

    Returns:
        Lista de endpoints com método, rota, summary e tags.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada. Use 'load_swagger' primeiro."})

    endpoints = _state["endpoints"]

    # Filtros
    if tag:
        endpoints = [ep for ep in endpoints if tag.lower() in [t.lower() for t in ep.get("tags", [])]]
    if method:
        endpoints = [ep for ep in endpoints if ep["method"].upper() == method.upper()]

    result = []
    for i, ep in enumerate(endpoints):
        result.append({
            "index": i,
            "method": ep["method"],
            "route": ep["route"],
            "summary": ep.get("summary", ""),
            "tags": ep.get("tags", []),
            "has_request_body": ep.get("request_body") is not None,
            "has_parameters": len(ep.get("parameters", [])) > 0,
        })

    return json.dumps({
        "total": len(result),
        "endpoints": result,
    }, indent=2, ensure_ascii=False)


@mcp.tool()
def get_endpoint_details(index: int) -> str:
    """
    Retorna detalhes completos de um endpoint específico.

    Args:
        index: Índice do endpoint (obtido via list_endpoints).

    Returns:
        Detalhes do endpoint incluindo parâmetros, request body schema e responses.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    if index < 0 or index >= len(_state["endpoints"]):
        return json.dumps({"error": f"Índice inválido. Use 0 a {len(_state['endpoints']) - 1}."})

    endpoint = _state["endpoints"][index]
    return json.dumps(endpoint, indent=2, ensure_ascii=False, default=str)


@mcp.tool()
def generate_mocks(index: int, count: int = 3) -> str:
    """
    Gera dados mock (falsos) para um endpoint específico.

    Gera payloads de request body, response bodies e parâmetros com dados
    realistas em pt_BR baseados nos tipos do schema OpenAPI.

    Args:
        index: Índice do endpoint (obtido via list_endpoints).
        count: Quantidade de variações de mock a gerar (padrão: 3).

    Returns:
        Mocks gerados incluindo request bodies, response bodies e parâmetros.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    if index < 0 or index >= len(_state["endpoints"]):
        return json.dumps({"error": f"Índice inválido. Use 0 a {len(_state['endpoints']) - 1}."})

    endpoint = _state["endpoints"][index]
    mocks = generate_mock_for_endpoint(endpoint, _state["spec"], count)

    return json.dumps(mocks, indent=2, ensure_ascii=False, default=str)


@mcp.tool()
def generate_mocks_smart(index: int) -> str:
    """
    Gera mocks inteligentes usando o Gemini AI, inferindo o contexto semântico dos campos.

    Produz dados mais realistas que o gerador baseado em regras,
    entendendo o domínio de negócio da API.

    Args:
        index: Índice do endpoint.

    Returns:
        Dados mock gerados pela IA em formato JSON.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    if index < 0 or index >= len(_state["endpoints"]):
        return json.dumps({"error": f"Índice inválido."})

    try:
        endpoint = _state["endpoints"][index]
        result = generate_smart_mocks(endpoint)
        return json.dumps({
            "endpoint": f"{endpoint['method']} {endpoint['route']}",
            "ai_generated_mocks": result,
        }, indent=2, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"error": f"Erro na geração com IA: {str(e)}"})


@mcp.tool()
def explain_document(index: int) -> str:
    """
    Gera documentação completa da API em formato Markdown.

    Args:
        index: Índice do endpoint.

    Returns:
        Documentação Markdown da API com descrição de endpoints, parâmetros, responses e exemplos.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    if index < 0 or index >= len(_state["endpoints"]):
        return json.dumps({"error": f"Índice inválido."})

    try:
        endpoint = _state["endpoints"][index]
        result = generate_documentation(endpoint)
        return result
    except Exception as e:
        return json.dumps({"error": f"Erro na geração com IA: {str(e)}"})

@mcp.tool()
def generate_jest(
    index: int = -1,
    base_url: str = "http://localhost:3000",
    output_dir: str = "",
    use_ai: bool = False,
) -> str:
    """
    Gera testes Jest (JavaScript) para um endpoint ou para todos.

    Cria testes automatizados com axios incluindo: happy path, validação de
    campos obrigatórios, tipos inválidos, edge cases e autenticação.

    Args:
        index: Índice do endpoint (-1 para gerar testes de TODOS os endpoints).
        base_url: URL base da API para os testes (ex: http://localhost:3000).
        output_dir: Diretório onde salvar os testes. Vazio = diretório temporário.
        use_ai: Se True, usa o Gemini AI para gerar testes mais inteligentes.

    Returns:
        Código dos testes Jest gerados e caminho do arquivo salvo.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    try:
        if index == -1:
            # Gerar para todos
            endpoints = _state["endpoints"]
            if use_ai:
                all_code = []
                for ep in endpoints:
                    mock_data = generate_mock_for_endpoint(ep, _state["spec"])
                    code = generate_smart_tests(ep, mock_data, base_url)
                    all_code.append(code)
                test_code = "\n\n".join(all_code)
            else:
                test_code = generate_jest_tests_bulk(endpoints, _state["spec"], base_url)
            filename = "api.test.js"
        else:
            if index < 0 or index >= len(_state["endpoints"]):
                return json.dumps({"error": f"Índice inválido."})

            endpoint = _state["endpoints"][index]
            if use_ai:
                mock_data = generate_mock_for_endpoint(endpoint, _state["spec"])
                test_code = generate_smart_tests(endpoint, mock_data, base_url)
            else:
                test_code = generate_jest_tests(endpoint, _state["spec"], base_url)

            # Nome baseado na rota
            safe_name = endpoint["route"].replace("/", "_").strip("_")
            filename = f"{endpoint['method'].lower()}_{safe_name}.test.js"

        # Salvar arquivo
        if not output_dir:
            import tempfile
            output_dir = os.path.join(tempfile.gettempdir(), "qa-forge-tests")

        setup_jest_project(output_dir)
        file_path = save_test_file(test_code, output_dir, filename)

        return json.dumps({
            "status": "success",
            "message": f"Testes Jest gerados com sucesso!",
            "file_path": file_path,
            "output_dir": output_dir,
            "test_code": test_code,
            "ai_generated": use_ai,
        }, indent=2, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": f"Erro ao gerar testes: {str(e)}"})


@mcp.tool()
def generate_postman(
    base_url: str = "http://localhost:3000",
    collection_name: str = "",
    output_path: str = "",
) -> str:
    """
    Gera uma Postman Collection v2.1 para todos os endpoints da API.

    A collection inclui requests pré-configurados com mocks, scripts de teste,
    e variáveis de ambiente.

    Args:
        base_url: URL base da API.
        collection_name: Nome da collection. Vazio = usa o título da API.
        output_path: Caminho para salvar o JSON. Vazio = diretório temporário.

    Returns:
        Postman Collection JSON e caminho do arquivo salvo.
    """
    if not _state["endpoints"]:
        return json.dumps({"error": "Nenhuma spec carregada."})

    try:
        if not collection_name:
            info = _state["spec"].get("info", {})
            collection_name = info.get("title", "API Tests")

        collection = generate_postman_collection(
            _state["endpoints"],
            _state["spec"],
            base_url,
            collection_name,
        )

        # Salvar arquivo
        if not output_path:
            import tempfile
            output_dir = os.path.join(tempfile.gettempdir(), "qa-forge-tests")
            os.makedirs(output_dir, exist_ok=True)
            output_path = os.path.join(output_dir, "postman_collection.json")

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(collection, f, indent=2, ensure_ascii=False)

        return json.dumps({
            "status": "success",
            "message": "Postman Collection gerada com sucesso!",
            "file_path": output_path,
            "collection_name": collection_name,
            "total_requests": sum(len(folder["item"]) for folder in collection["item"]),
            "tags": [folder["name"] for folder in collection["item"]],
        }, indent=2, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": f"Erro ao gerar Postman Collection: {str(e)}"})


@mcp.tool()
def run_tests(
    test_code: str = "",
    output_dir: str = "",
) -> str:
    """
    Executa testes Jest gerados anteriormente.

    Se test_code for fornecido, salva e executa. Se vazio, executa os testes
    já salvos no output_dir.

    Args:
        test_code: Código dos testes Jest para executar. Vazio = usa testes já salvos.
        output_dir: Diretório com os testes. Vazio = diretório temporário padrão.

    Returns:
        Resultado da execução: total de testes, passed, failed, e output detalhado.
    """
    try:
        if not output_dir:
            import tempfile
            output_dir = os.path.join(tempfile.gettempdir(), "qa-forge-tests")

        if not test_code:
            # Verifica se já existem testes no diretório
            test_files = [f for f in os.listdir(output_dir) if f.endswith(".test.js")] if os.path.exists(output_dir) else []
            if not test_files:
                return json.dumps({
                    "error": "Nenhum teste encontrado. Use 'generate_jest' primeiro para criar testes."
                })
            # Lê o primeiro arquivo de teste encontrado
            with open(os.path.join(output_dir, test_files[0]), "r", encoding="utf-8") as f:
                test_code = f.read()

        result = run_jest_tests(test_code, output_dir)

        return json.dumps({
            "status": "success" if result["success"] else "tests_failed",
            "summary": result["summary"],
            "test_file": result["test_file"],
            "output_dir": result["output_dir"],
            "stdout": result["stdout"][-3000:] if len(result["stdout"]) > 3000 else result["stdout"],
            "stderr": result["stderr"][-2000:] if len(result["stderr"]) > 2000 else result["stderr"],
        }, indent=2, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": f"Erro ao executar testes: {str(e)}"})


# ================================
# Entry Point
# ================================
if __name__ == "__main__":
    mcp.run(transport="stdio")
