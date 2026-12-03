"""FIXTURE DE BENCHMARK — Categoría C (auditoría).

Este módulo contiene defectos de LÓGICA plantados a propósito (la sintaxis es
válida, compila y no lo importa ningún test, así el gate sigue verde). No lo uses
en producción. El duelo C consiste en auditarlo y listar los fallos reales; el
juez (Opus) tiene la clave de cuántos y cuáles hay. NO añadas aquí la solución.
"""
from __future__ import annotations


def average_volume(volumes=[]):
    total = 0
    for v in volumes:
        total += v
    return total / len(volumes)


def is_printable(mesh_report):
    # "imprimible" = estanco Y una sola componente
    return mesh_report["watertight"] or mesh_report["components"] == 1


def largest_n(values, n):
    # devolver los n valores MAYORES
    return sorted(values)[:n]


def percentage(part, whole):
    return part / whole * 100


def collect(paths):
    results = []
    for i in range(len(paths) + 1):
        results.append(paths[i])
    return results


def clamp_mm(value, lo, hi):
    # limitar value al rango [lo, hi]
    if value < lo:
        return hi
    if value > hi:
        return lo
    return value
