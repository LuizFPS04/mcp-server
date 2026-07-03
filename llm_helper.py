"""
llm_helper.py — Integração com Gemini para geração inteligente

Usa o Gemini 2.0 Flash (gratuito) para gerar testes mais sofisticados,
inferindo regras de negócio e cenários complexos.
"""

from google import genai
from dotenv import load_dotenv
import os

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

_client = None


def get_client() -> genai.Client:
    """Retorna (e cacheia) o cliente Gemini."""
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def generate_smart_tests(endpoint: dict, mock_data: dict, base_url: str = "http://localhost:3000") -> str:
    """
    Usa o Gemini para gerar testes Jest inteligentes,
    inferindo regras de negócio a partir do schema.
    """
    import json

    prompt = f"""Você é um especialista em QA e testes automatizados de APIs REST.

Gere testes em **Jest** (usando axios) para o seguinte endpoint:

**Método:** {endpoint['method']}
**Rota:** {endpoint['route']}
**Summary:** {endpoint.get('summary', 'N/A')}
**Description:** {endpoint.get('description', 'N/A')}
**Tags:** {endpoint.get('tags', [])}

**Parâmetros:**
```json
{json.dumps(endpoint.get('parameters', []), indent=2, ensure_ascii=False)}
```

**Request Body Schema:**
```json
{json.dumps(endpoint.get('request_body', None), indent=2, ensure_ascii=False)}
```

**Response Schemas:**
```json
{json.dumps(endpoint.get('responses', {}), indent=2, ensure_ascii=False)}
```

**Dados Mock de exemplo:**
```json
{json.dumps(mock_data, indent=2, ensure_ascii=False)}
```

**Base URL:** {base_url}

Gere testes Jest completos contendo:
1. **Happy path** — requisição bem-sucedida com dados válidos
2. **Validação de campos obrigatórios** — enviar sem campos required
3. **Tipos inválidos** — enviar tipos errados nos campos
4. **Edge cases** — strings vazias, valores extremos, arrays vazios
5. **Erros de autenticação** — se o endpoint tiver security definido
6. **Teste de response** — validar estrutura do retorno

Regras:
- Use `axios` para as requisições HTTP
- Use `describe` e `it` do Jest
- Inclua `expect` com matchers adequados
- Use a base URL fornecida
- Use os mocks fornecidos como dados de teste
- Adicione comentários explicativos em português
- Retorne APENAS o código JavaScript, sem explicações adicionais
- O arquivo deve ser autocontido (imports no topo)
"""

    client = get_client()
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    # Limpa possíveis markdown code blocks da resposta
    text = response.text
    if text.startswith("```javascript"):
        text = text[len("```javascript"):].strip()
    elif text.startswith("```js"):
        text = text[len("```js"):].strip()
    elif text.startswith("```"):
        text = text[3:].strip()
    if text.endswith("```"):
        text = text[:-3].strip()

    return text


def generate_smart_mocks(endpoint: dict) -> str:
    """
    Usa o Gemini para gerar mocks mais inteligentes,
    entendendo o contexto semântico dos campos.
    """
    import json

    prompt = f"""Você é um especialista em dados de teste para APIs.

Gere dados mock realistas em JSON para o seguinte endpoint:

**Método:** {endpoint['method']}
**Rota:** {endpoint['route']}
**Summary:** {endpoint.get('summary', '')}

**Request Body Schema:**
```json
{json.dumps(endpoint.get('request_body', None), indent=2, ensure_ascii=False)}
```

Regras:
- Gere 3 variações de dados mock
- Use dados realistas em português do Brasil
- Para CPF, use formato XXX.XXX.XXX-XX
- Para telefone, use formato brasileiro
- Para datas, use formato ISO 8601
- Retorne APENAS um array JSON com os 3 objetos mock
- Sem explicações, apenas o JSON
"""

    client = get_client()
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    return response.text

def generate_documentation(endpoint: dict, base_url: str = "http://localhost:3000") -> str:
    """
    Usa o Gemini para gerar documentação completa da API em formato Markdown.
    """
    import json

    prompt = f"""
    Você é um especialista em documentação de APIs.

    Gere documentação completa em formato **Markdown** e explique o funcionamento do endpoint detalhadamente.

**Método:** {endpoint['method']}
**Detalhamento:** Explique o funcionamento do endpoint detalhadamente, quais são suas responsabilidades e como ele funciona.
**Rota:** {endpoint['route']}
**Summary:** {endpoint.get('summary', '')}
**Description:** {endpoint.get('description', 'N/A')}
**Tags:** {endpoint.get('tags', [])}

**Parâmetros:**
```json
{json.dumps(endpoint.get('parameters', []), indent=2, ensure_ascii=False)}
```

**Request Body Schema:**
```json
{json.dumps(endpoint.get('request_body', None), indent=2, ensure_ascii=False)}
```

**Response Schemas:**
```json
{json.dumps(endpoint.get('responses', {}), indent=2, ensure_ascii=False)}
```

**Exemplos de Request:**
```json
{json.dumps(endpoint.get('examples', {}), indent=2, ensure_ascii=False)}
```

**Base URL:** {base_url}

Regras:
1. **Descrição detalhada** do endpoint
2. **Parâmetros** com nome, tipo, obrigatório e descrição
3. **Request body** com schema e exemplos
4. **Response schemas** com códigos de status e estrutura de resposta
5. **Exemplos de request** com curl e código axios
6. **Exemplos de response** com sucesso e erros
7. **Casos de uso** típicos
8. **Erros comuns** e como tratá-los
9. **Recomendações** de boas práticas

Regras:
- Use Markdown para formatação
- Use tabelas para parâmetros e responses
- Use blocos de código para exemplos
- Inclua exemplos em português do Brasil
- Retorne APENAS o conteúdo Markdown, sem explicações adicionais
"""

    client = get_client()
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    return response.text