"""
test_flow.py

Script para testar o fluxo de processamento de ponta a ponta
do QA Forge localmente (Parser -> Mock -> Jest Test Generator -> Postman Generator).
"""

import json
from swagger_parser import load_spec, extract_endpoints, get_spec_summary
from mock_generator import generate_mock_for_endpoint
from test_generator import generate_jest_tests, generate_postman_collection

def test_full_pipeline():
    spec_path = "openapi_sample.yaml"
    print(f"--- 1. Carregando Spec: {spec_path} ---")
    spec = load_spec(spec_path)
    summary = get_spec_summary(spec)
    print(json.dumps(summary, indent=2, ensure_ascii=False))

    endpoints = extract_endpoints(spec)
    print(f"\n--- 2. Endpoints Extraídos (Total: {len(endpoints)}) ---")
    for i, ep in enumerate(endpoints):
        print(f"[{i}] {ep['method']} {ep['route']} - {ep['summary']}")

    if not endpoints:
        print("Erro: Nenhum endpoint extraído!")
        return

    ep = endpoints[0]
    print(f"\n--- 3. Detalhes do Endpoint 0 ---")
    print(json.dumps(ep, indent=2, ensure_ascii=False, default=str))

    print(f"\n--- 4. Gerando Mocks para Endpoint 0 ---")
    mocks = generate_mock_for_endpoint(ep, spec, count=2)
    print(json.dumps(mocks, indent=2, ensure_ascii=False))

    print(f"\n--- 5. Gerando Testes Jest para Endpoint 0 ---")
    jest_code = generate_jest_tests(ep, spec, base_url="http://localhost:3000")
    print(jest_code[:800] + "\n... (restante do arquivo)")

    print(f"\n--- 6. Gerando Postman Collection ---")
    postman = generate_postman_collection(endpoints, spec, base_url="http://localhost:3000")
    print(json.dumps(postman, indent=2, ensure_ascii=False)[:500] + "\n... (restante do JSON)")
    
    print("\n--- Pipeline OK! Tudo funcionando localmente ---")

if __name__ == "__main__":
    test_full_pipeline()
