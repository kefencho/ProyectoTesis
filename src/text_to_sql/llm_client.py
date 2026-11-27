"""Cliente mínimo de OpenAI Responses API para el experimento."""

from __future__ import annotations

from dataclasses import dataclass
from openai import OpenAI


@dataclass
class ModelReply:
    """Guarda el texto y el uso de tokens de una respuesta del modelo.

    ``input_tokens`` y ``output_tokens`` pueden ser ``None`` si la API no entrega
    el detalle de consumo para la respuesta.
    """

    text: str
    input_tokens: int | None
    output_tokens: int | None


class LLMClient:
    """Envía instrucciones de texto al modelo configurado para el experimento."""

    def __init__(self, model: str):
        """Prepara el cliente sin reintentos automáticos de la biblioteca.

        Args:
            model: Identificador del modelo que se usará en B0, V1 y V2.
        """
        self.model = model
        self.response_models: set[str] = set()
        # Sin reintentos implícitos: cada llamada registrada equivale a una petición.
        self.client = OpenAI(max_retries=0, timeout=90.0)

    def generate(self, prompt: str) -> ModelReply:
        """Envía un prompt y devuelve texto, modelo reportado y tokens usados.

        Args:
            prompt: Instrucción completa para una etapa del pipeline.

        Returns:
            ``ModelReply`` con el texto generado y los tokens de entrada/salida.
        """
        response = self.client.responses.create(model=self.model, input=prompt)
        returned_model = getattr(response, "model", None)
        if returned_model:
            self.response_models.add(returned_model)
        usage = getattr(response, "usage", None)
        return ModelReply(
            text=(getattr(response, "output_text", "") or "").strip(),
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        )
