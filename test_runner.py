"""
test_runner.py — Executor de testes Jest

Salva os testes gerados em arquivo, executa via npx jest,
e retorna os resultados formatados.
"""

import json
import os
import subprocess
import tempfile
import shutil
from pathlib import Path


def _find_npx() -> str:
    """Encontra o caminho do npx."""
    npx = shutil.which("npx")
    if npx:
        return npx
    # Windows common paths
    for path in [
        os.path.expandvars(r"%APPDATA%\npm\npx.cmd"),
        os.path.expandvars(r"%ProgramFiles%\nodejs\npx.cmd"),
    ]:
        if os.path.exists(path):
            return path
    return "npx"


def setup_jest_project(output_dir: str) -> None:
    """Cria um mini projeto Node.js com Jest configurado."""
    os.makedirs(output_dir, exist_ok=True)

    # package.json
    package_json = {
        "name": "qa-forge-tests",
        "version": "1.0.0",
        "description": "Testes gerados automaticamente pelo QA Forge MCP",
        "scripts": {
            "test": "jest --verbose --forceExit --detectOpenHandles"
        },
        "devDependencies": {
            "jest": "^29.0.0",
            "axios": "^1.7.0"
        }
    }

    package_path = os.path.join(output_dir, "package.json")
    if not os.path.exists(package_path):
        with open(package_path, "w", encoding="utf-8") as f:
            json.dump(package_json, f, indent=2)

    # jest.config.js
    jest_config = """module.exports = {
    testEnvironment: 'node',
    testTimeout: 30000,
    verbose: true,
};
"""
    config_path = os.path.join(output_dir, "jest.config.js")
    if not os.path.exists(config_path):
        with open(config_path, "w", encoding="utf-8") as f:
            f.write(jest_config)


def save_test_file(test_code: str, output_dir: str, filename: str = "api.test.js") -> str:
    """Salva o código de teste em um arquivo."""
    os.makedirs(output_dir, exist_ok=True)

    # Garante extensão .test.js
    if not filename.endswith(".test.js"):
        filename = filename.replace(".js", ".test.js")
        if not filename.endswith(".test.js"):
            filename += ".test.js"

    file_path = os.path.join(output_dir, filename)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(test_code)

    return file_path


def run_jest_tests(
    test_code: str,
    output_dir: str | None = None,
    filename: str = "api.test.js",
    install_deps: bool = True,
) -> dict:
    """
    Salva e executa testes Jest.

    Retorna:
    {
        "success": bool,
        "test_file": str,
        "output_dir": str,
        "stdout": str,
        "stderr": str,
        "summary": {
            "total": int,
            "passed": int,
            "failed": int,
            "duration": str
        }
    }
    """
    if output_dir is None:
        output_dir = os.path.join(tempfile.gettempdir(), "qa-forge-tests")

    # Setup projeto
    setup_jest_project(output_dir)

    # Salva o arquivo de teste
    test_file = save_test_file(test_code, output_dir, filename)

    result = {
        "success": False,
        "test_file": test_file,
        "output_dir": output_dir,
        "stdout": "",
        "stderr": "",
        "summary": {
            "total": 0,
            "passed": 0,
            "failed": 0,
            "duration": ""
        }
    }

    npx = _find_npx()

    # Instalar dependências se necessário
    if install_deps:
        node_modules = os.path.join(output_dir, "node_modules")
        if not os.path.exists(node_modules):
            try:
                npm = shutil.which("npm") or "npm"
                install_result = subprocess.run(
                    [npm, "install"],
                    cwd=output_dir,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    shell=True,
                )
                if install_result.returncode != 0:
                    result["stderr"] = f"Erro ao instalar dependências:\n{install_result.stderr}"
                    return result
            except Exception as e:
                result["stderr"] = f"Erro ao instalar dependências: {str(e)}"
                return result

    # Executar Jest
    try:
        jest_result = subprocess.run(
            [npx, "jest", "--verbose", "--forceExit", "--detectOpenHandles", "--no-coverage"],
            cwd=output_dir,
            capture_output=True,
            text=True,
            timeout=120,
            shell=True,
        )

        result["stdout"] = jest_result.stdout
        result["stderr"] = jest_result.stderr

        output = jest_result.stdout + jest_result.stderr

        # Parse dos resultados
        result["success"] = jest_result.returncode == 0

        # Extrai resumo
        for line in output.split("\n"):
            line = line.strip()
            if "Tests:" in line:
                if "passed" in line:
                    try:
                        parts = line.split(",")
                        for part in parts:
                            part = part.strip()
                            if "failed" in part:
                                result["summary"]["failed"] = int(part.split()[0])
                            elif "passed" in part:
                                result["summary"]["passed"] = int(part.split()[0])
                            elif "total" in part:
                                result["summary"]["total"] = int(part.split()[0])
                    except (ValueError, IndexError):
                        pass
            elif "Time:" in line:
                result["summary"]["duration"] = line.replace("Time:", "").strip()

        if result["summary"]["total"] == 0:
            result["summary"]["total"] = result["summary"]["passed"] + result["summary"]["failed"]

    except subprocess.TimeoutExpired:
        result["stderr"] = "Timeout: os testes excederam o limite de 120 segundos."
    except Exception as e:
        result["stderr"] = f"Erro ao executar Jest: {str(e)}"

    return result
