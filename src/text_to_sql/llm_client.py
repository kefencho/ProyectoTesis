"""Cliente mínimo de OpenAI Responses API para el experimento."""

from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass
class ModelReply:
    """Guarda el texto y el uso de tokens de una respuesta del modelo.

    ``input_tokens`` y ``output_tokens`` pueden ser ``None`` si la API no entrega
    el detalle de consumo para la respuesta. ``finish_reason`` es el motivo de fin
    que informa el proveedor (Ollama: ``done_reason``, p. ej. ``stop`` o ``length``;
    OpenAI Responses: ``completed`` o el motivo de ``incomplete_details``, p. ej.
    ``max_output_tokens``).
    """

    text: str
    input_tokens: int | None
    output_tokens: int | None
    finish_reason: str | None = None


# Motivos de fin que indican que la respuesta se cortó por el límite de tokens de salida.
MOTIVOS_CORTE = {"length", "max_output_tokens", "max_tokens"}


class LLMClient:
    """Envía instrucciones de texto al modelo configurado para el experimento."""

    def __init__(self, model: str, temperature: float | None = None, top_p: float | None = None, reasoning_effort: str | None = None, max_output_tokens: int | None = None,
                 enviar_temperatura: bool = True, timeout: float | None = None, http_client=None):
        """Prepara el cliente sin reintentos automáticos de la biblioteca.

        Args:
            model: Identificador del modelo que se usará en B0, V1 y V2.
            temperature: Temperatura opcional; si se omite, usa OPENAI_TEMPERATURE
                del entorno o el valor predeterminado de la API.
            top_p: Muestreo por núcleo opcional; se usa en modelos compatibles.
            reasoning_effort: Esfuerzo de razonamiento (por ejemplo low, medium o high).
                Si se configura, no se leen temperature/top_p del entorno.
            max_output_tokens: Tope de tokens de salida opcional; si se omite,
                usa OPENAI_MAX_OUTPUT_TOKENS del entorno o el valor predeterminado de la API.
            enviar_temperatura: Si es ``False``, nunca envía temperature ni top_p (ni los
                lee del entorno); los modelos de razonamiento como GPT-6.2 los rechazan.
            timeout: Segundos de espera por llamada; si se omite, usa
                OPENAI_TIMEOUT_SECONDS del entorno o 90.
            http_client: Cliente ``httpx`` opcional (pruebas sin red).
        """
        from openai import OpenAI

        if not os.getenv("OPENAI_API_KEY"):
            raise EnvironmentError("Falta OPENAI_API_KEY en .env para usar modelos de OpenAI.")
        self.model = model
        self.provider = "OpenAI API"
        self.enviar_temperatura = bool(enviar_temperatura)
        configured_effort = os.getenv("OPENAI_REASONING_EFFORT")
        self.reasoning_effort = reasoning_effort if reasoning_effort is not None else (configured_effort or None)
        configured_max_tokens = os.getenv("OPENAI_MAX_OUTPUT_TOKENS")
        self.max_output_tokens = max_output_tokens if max_output_tokens is not None else (int(configured_max_tokens) if configured_max_tokens else None)

        if self.reasoning_effort is not None:
            if temperature is not None or top_p is not None:
                raise ValueError("No combines reasoning_effort con temperature/top_p en este cliente.")
            # Modelos de razonamiento como GPT-6.2-Sol rechazan temperature/top_p.
            self.temperature = None
            self.top_p = None
        elif not self.enviar_temperatura:
            self.temperature = None
            self.top_p = None
        else:
            configured_temperature = os.getenv("OPENAI_TEMPERATURE")
            self.temperature = temperature if temperature is not None else (float(configured_temperature) if configured_temperature else None)
            configured_top_p = os.getenv("OPENAI_TOP_P")
            self.top_p = top_p if top_p is not None else (float(configured_top_p) if configured_top_p else None)
        self.think = self.reasoning_effort is not None
        self.response_models: set[str] = set()
        self.timeout = float(timeout) if timeout is not None else float(os.getenv("OPENAI_TIMEOUT_SECONDS", "90"))
        # Sin reintentos implícitos: cada llamada registrada equivale a una petición.
        self.client = OpenAI(max_retries=0, timeout=self.timeout, http_client=http_client)

    @property
    def parametros_enviados(self) -> dict:
        """Parámetros que acompañan al modelo y al prompt en cada petición."""
        parametros = {}
        if self.temperature is not None:
            parametros["temperature"] = self.temperature
        if self.top_p is not None:
            parametros["top_p"] = self.top_p
        if self.reasoning_effort is not None:
            parametros["reasoning"] = {"effort": self.reasoning_effort}
        if self.max_output_tokens is not None:
            parametros["max_output_tokens"] = self.max_output_tokens
        return parametros

    def generate(self, prompt: str) -> ModelReply:
        """Envía un prompt y devuelve texto, modelo reportado y tokens usados.

        Args:
            prompt: Instrucción completa para una etapa del pipeline.

        Returns:
            ``ModelReply`` con el texto generado y los tokens de entrada/salida.
        """
        request = {"model": self.model, "input": prompt, **self.parametros_enviados}
        response = self.client.responses.create(**request)
        returned_model = getattr(response, "model", None)
        if returned_model:
            self.response_models.add(returned_model)
        usage = getattr(response, "usage", None)
        estado = getattr(response, "status", None)
        detalle = getattr(response, "incomplete_details", None)
        motivo = getattr(detalle, "reason", None) if estado == "incomplete" else None
        return ModelReply(
            text=(getattr(response, "output_text", "") or "").strip(),
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
            finish_reason=motivo or estado,
        )
