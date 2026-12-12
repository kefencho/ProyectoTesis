"""Cliente local de Ollama para las corridas Text-to-SQL con LangGraph."""

from __future__ import annotations

import os

from ollama import Client

from text_to_sql.llm_client import ModelReply


class OllamaLLMClient:
    """Envía prompts al modelo local seleccionado y devuelve tokens informados."""

    def __init__(self, model: str, think: bool | None = None, temperature: float | None = None,
                 top_p: float | None = None, num_predict: int | None = None, seed: int | None = None,
                 num_ctx: int | None = None, timeout: float | None = None):
        """Prepara el cliente con opciones de generación explícitas.

        Args:
            num_ctx: Ventana de contexto de Ollama. Si se omite, Ollama usa su valor
                predeterminado (2048 tokens), que trunca en silencio el contexto DDL,
                las reglas y los ejemplos; el experimento usa 8192.
            timeout: Segundos de espera por llamada; si se omite, usa
                ``OLLAMA_TIMEOUT_SECONDS`` del entorno o 600.
        """
        self.model = model
        self.provider = "Ollama local"
        self.think = think
        self.host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.options = {
            "temperature": float(os.getenv("OLLAMA_TEMPERATURE", "0")),
            "top_p": float(os.getenv("OLLAMA_TOP_P", "1")),
            "num_predict": int(os.getenv("OLLAMA_NUM_PREDICT", "2048")),
            "seed": int(os.getenv("OLLAMA_SEED", "31")),
        }
        if temperature is not None:
            self.options["temperature"] = float(temperature)
        if top_p is not None:
            self.options["top_p"] = float(top_p)
        if num_predict is not None:
            self.options["num_predict"] = int(num_predict)
        if seed is not None:
            self.options["seed"] = int(seed)
        if num_ctx is not None:
            self.options["num_ctx"] = int(num_ctx)
        self.response_models: set[str] = set()
        self.timeout = float(timeout) if timeout is not None else float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "600"))
        self.client = Client(host=self.host, timeout=self.timeout)

    def generate(self, prompt: str) -> ModelReply:
        """Genera una respuesta local y conserva el uso de tokens reportado."""
        request = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": self.options,
        }
        if self.think is not None:
            request["think"] = self.think
        response = self.client.generate(**request)
        returned_model = getattr(response, "model", None)
        if returned_model:
            self.response_models.add(returned_model)
        return ModelReply(
            text=(getattr(response, "response", "") or "").strip(),
            input_tokens=getattr(response, "prompt_eval_count", None),
            output_tokens=getattr(response, "eval_count", None),
            finish_reason=getattr(response, "done_reason", None),
        )
