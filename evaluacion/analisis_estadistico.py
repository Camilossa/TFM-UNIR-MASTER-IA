"""
Análisis estadístico de las métricas.
======================================

Este módulo implementa el procedimiento estadístico declarado en la Sección
6.2.2 de la memoria y justifica la selección de pruebas que el director señaló
en su revisión:

  1. Se evalúa la NORMALIDAD de cada muestra con el test de Shapiro-Wilk.
  2. Si AMBAS muestras son compatibles con la normalidad, se aplica la prueba
     paramétrica t de Welch (no asume igualdad de varianzas).
  3. Si alguna muestra se aparta de la normalidad, se aplica la prueba no
     paramétrica de Mann-Whitney U.
  4. En las comparaciones paramétricas se reporta además el tamaño del efecto
     (d de Cohen) para dimensionar la magnitud práctica de la diferencia.

De este modo, el código DEMUESTRA por qué para el cold start (datos
aproximadamente normales) se usa la t de Welch, mientras que para la latencia
warm (distribución asimétrica) se usa Mann-Whitney U.

Requiere ``numpy`` y ``scipy`` (ver requirements.txt).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

import numpy as np
from scipy import stats

# Nivel de significación usado en todo el análisis.
ALFA = 0.05


@dataclass
class ResultadoComparacion:
    """Resultado de comparar dos muestras numéricas."""

    media_a: float
    media_b: float
    normal_a: bool
    normal_b: bool
    prueba: str            # "t de Welch" o "Mann-Whitney U"
    estadistico: float
    p_valor: float
    significativa: bool
    d_cohen: Optional[float]  # solo en comparaciones paramétricas


def prueba_normalidad(muestra: Sequence[float]) -> bool:
    """Indica si una muestra es compatible con una distribución normal.

    Usa el test de Shapiro-Wilk. Se considera "normal" cuando NO se rechaza la
    hipótesis nula de normalidad (p > ALFA). Con muestras muy pequeñas (n < 3)
    el test no es aplicable y se asume normalidad por defecto.
    """
    if len(muestra) < 3:
        return True
    _, p_valor = stats.shapiro(np.asarray(muestra, dtype=float))
    return p_valor > ALFA


def tamano_efecto_cohen(muestra_a: Sequence[float], muestra_b: Sequence[float]) -> float:
    """Calcula la d de Cohen (diferencia de medias en unidades de desviación).

    Se usa la desviación típica agrupada (pooled). Un valor |d| >= 0,8 se
    considera un efecto "grande" según la convención habitual.
    """
    a = np.asarray(muestra_a, dtype=float)
    b = np.asarray(muestra_b, dtype=float)
    n_a, n_b = len(a), len(b)
    # Varianza agrupada (con corrección de Bessel, ddof=1).
    var_agrupada = ((n_a - 1) * a.var(ddof=1) + (n_b - 1) * b.var(ddof=1)) / (n_a + n_b - 2)
    desviacion = float(np.sqrt(var_agrupada))
    if desviacion == 0:
        return float("inf")  # diferencia perfecta sin solapamiento
    return float((a.mean() - b.mean()) / desviacion)


def comparar_muestras(
    muestra_a: Sequence[float], muestra_b: Sequence[float]
) -> ResultadoComparacion:
    """Compara dos muestras eligiendo automáticamente la prueba adecuada.

    Aplica el árbol de decisión basado en la normalidad descrito al inicio del
    módulo. Devuelve un objeto con todos los detalles para su reporte.
    """
    a = np.asarray(muestra_a, dtype=float)
    b = np.asarray(muestra_b, dtype=float)

    normal_a = prueba_normalidad(a)
    normal_b = prueba_normalidad(b)

    if normal_a and normal_b:
        # Ambas normales -> prueba paramétrica t de Welch (varianzas desiguales).
        estadistico, p_valor = stats.ttest_ind(a, b, equal_var=False)
        prueba = "t de Welch"
        d_cohen = tamano_efecto_cohen(a, b)
    else:
        # Alguna no normal -> prueba no paramétrica de Mann-Whitney U.
        estadistico, p_valor = stats.mannwhitneyu(a, b, alternative="two-sided")
        prueba = "Mann-Whitney U"
        d_cohen = None

    return ResultadoComparacion(
        media_a=float(a.mean()),
        media_b=float(b.mean()),
        normal_a=normal_a,
        normal_b=normal_b,
        prueba=prueba,
        estadistico=float(estadistico),
        p_valor=float(p_valor),
        significativa=bool(p_valor < ALFA),
        d_cohen=d_cohen,
    )


def resumen_descriptivo(muestra: Sequence[float]) -> dict[str, float]:
    """Devuelve estadísticos descriptivos básicos de una muestra."""
    a = np.asarray(muestra, dtype=float)
    return {
        "n": float(len(a)),
        "media": float(a.mean()),
        "mediana": float(np.median(a)),
        "desviacion": float(a.std(ddof=1)) if len(a) > 1 else 0.0,
        "p95": float(np.percentile(a, 95)),
    }
