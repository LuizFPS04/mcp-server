# 🔧 QA Forge MCP Server

**Gerador Automático de Mocks e Testes para APIs — QA Inteligente**

Um servidor MCP que ingere documentação Swagger/OpenAPI de qualquer API e fornece ferramentas para:

- 🎲 **Gerar mocks** — dados falsos realistas baseados nos schemas da API
- 🤓 **Explicar endpoints** — explicações detalhadas de cada endpoint
- 🧪 **Criar testes Jest** — testes automatizados com happy path, edge cases e auth
- 📬 **Gerar Postman Collections** — requests prontos com mocks e scripts de validação
- 🚀 **Executar testes** — rodar Jest e ver os resultados diretamente
- 🤖 **IA Inteligente** — usa Gemini 2.5 Flash para gerar testes sofisticados

---

## 📋 Pré-requisitos

- **Python 3.11+**
- **Node.js 18+** (para executar testes Jest)
- **npm** (para instalar dependências Jest)
- **GEMINI_API_KEY** — chave de API do Gemini (2.5 Flash)

---

## 🚀 Instalação

```bash
# 1. Entrar no diretório do projeto
cd qa-forge-mcp

# 2. Instalar dependências Python
pip install -r requirements.txt

# 3. Testar com MCP Inspector
mcp dev server.py
```

---

## ⚙️ Configuração no Claude Desktop

Adicione ao arquivo `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "qa-forge": {
      "command": "python",
      "args": ["c:\\Users\\luizf\\Downloads\\qa-forge-mcp\\server.py"]
    }
  }
}
```

---

## 🛠️ Tools Disponíveis

| Tool | Descrição |
|------|-----------|
| `load_swagger` | Carrega um arquivo Swagger/OpenAPI (JSON ou YAML) |
| `list_endpoints` | Lista todos os endpoints com filtros por tag e método |
| `get_endpoint_details` | Detalhes completos de um endpoint específico |
| `explain_endpoint` | Explicações detalhadas de cada endpoint |
| `generate_mocks` | Gera mocks baseados nos schemas (Faker pt_BR) |
| `generate_mocks_smart` | Gera mocks inteligentes com Gemini AI |
| `generate_jest` | Cria testes Jest com axios (template ou IA) |
| `generate_postman` | Gera Postman Collection v2.1 |
| `run_tests` | Executa testes Jest e retorna resultados |

---

## 📦 Resources Disponíveis

| Resource | Descrição |
|----------|-----------|
| `swagger://summary` | Resumo da spec carregada |
| `swagger://schemas` | Todos os schemas/components da spec |

---

## 💡 Fluxo de Uso Típico

```
1. load_swagger("caminho/para/swagger.yaml")
2. list_endpoints()
3. explain_endpoint(index=0)
4. generate_mocks(index=0, count=3)
5. generate_jest(index=0, base_url="https://api.exemplo.com")
6. run_tests()
```

---

## 🧠 Geração com IA

Use `generate_jest(index=0, use_ai=True)` para gerar testes mais sofisticados usando o Gemini 2.5 Flash. A IA infere regras de negócio e cria cenários mais completos.

Use `explain_endpoint` para entender melhor os endpoints.

---

## 📂 Estrutura do Projeto

```
qa-forge-mcp/
├── server.py              # MCP Server principal (FastMCP)
├── swagger_parser.py      # Parser de OpenAPI/Swagger
├── mock_generator.py      # Gerador de mocks por schema
├── test_generator.py      # Gerador de testes Jest + Postman
├── test_runner.py         # Executor de testes Jest
├── llm_helper.py          # Integração com Gemini AI
├── requirements.txt       # Dependências Python
└── README.md              # Esta documentação
```
