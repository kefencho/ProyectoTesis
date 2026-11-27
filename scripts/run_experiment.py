"""Punto de entrada CLI para correr el experimento pareado B0/V1/V2.

Este archivo solo prepara la ruta del proyecto y delega el trabajo en
``evaluation.runner.main``; las métricas y la lógica de cada condición viven
en los módulos bajo ``src/``.
"""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation.runner import main  # noqa: E402


if __name__ == "__main__":
    main()
