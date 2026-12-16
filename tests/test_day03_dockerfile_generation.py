"""Day 3 - Dockerfile generators (Ollama and Gemini).

The real SDKs are optional; fake `ollama` and `google.genai` modules are
injected so the scripts' logic runs without a local model or API key.
"""

import sys
import types

import pytest

from conftest import load_module

DOCKERFILE = "FROM python:3.12-slim\nWORKDIR /app\nCOPY . .\nCMD [\"python\", \"app.py\"]\n"


@pytest.fixture
def fake_ollama(monkeypatch):
    calls = []
    module = types.ModuleType("ollama")

    def chat(model, messages):
        calls.append({"model": model, "messages": messages})
        return {"message": {"content": DOCKERFILE}}

    module.chat = chat
    monkeypatch.setitem(sys.modules, "ollama", module)
    return calls


@pytest.fixture
def fake_genai(monkeypatch):
    calls = {"response_text": DOCKERFILE}
    google = types.ModuleType("google")
    genai = types.ModuleType("google.genai")

    class Client:
        def __init__(self, api_key):
            calls["api_key"] = api_key
            self.models = self

        def generate_content(self, model, contents):
            calls["model"] = model
            calls["contents"] = contents
            return types.SimpleNamespace(text=calls["response_text"])

    genai.Client = Client
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    return calls


def test_ollama_generator(fake_ollama):
    gen = load_module("llm-dockerfile-generation/generate_dockerfile_ollama.py", "gen_ollama")
    assert gen.generate_dockerfile("Python") == DOCKERFILE
    call = fake_ollama[0]
    assert call["model"] == "llama3.2:1b"
    assert "Dockerfile for Python" in call["messages"][0]["content"]


def test_gemini_generator(fake_genai, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    gen = load_module("llm-dockerfile-generation/generate_dockerfile_gemini.py", "gen_gemini")
    assert gen.generate_dockerfile("Go") == DOCKERFILE
    assert fake_genai["api_key"] == "gemini-test-key"
    assert fake_genai["model"] == "gemini-2.5-flash"
    assert "Dockerfile for Go" in fake_genai["contents"]


def test_gemini_requires_key(fake_genai, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    gen = load_module("llm-dockerfile-generation/generate_dockerfile_gemini.py", "gen_gemini")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        gen.generate_dockerfile("Go")


def test_gemini_empty_response(fake_genai, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    fake_genai["response_text"] = ""
    gen = load_module("llm-dockerfile-generation/generate_dockerfile_gemini.py", "gen_gemini")
    with pytest.raises(RuntimeError, match="empty"):
        gen.generate_dockerfile("Go")


@pytest.mark.parametrize(
    "script", ["generate_dockerfile_ollama.py", "generate_dockerfile_gemini.py"]
)
def test_cli_prompts_for_language(script, fake_ollama, fake_genai, monkeypatch, capsys):
    import runpy

    from conftest import REPO

    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr("builtins.input", lambda _prompt: "  Node.js  ")
    runpy.run_path(str(REPO / "llm-dockerfile-generation" / script), run_name="__main__")
    out = capsys.readouterr().out
    assert "Generated Dockerfile" in out and "FROM python:3.12-slim" in out


def test_cli_rejects_blank_language(fake_ollama, monkeypatch):
    import runpy

    from conftest import REPO

    monkeypatch.setattr("builtins.input", lambda _prompt: "   ")
    with pytest.raises(SystemExit, match="programming language"):
        runpy.run_path(
            str(REPO / "llm-dockerfile-generation/generate_dockerfile_ollama.py"),
            run_name="__main__",
        )
