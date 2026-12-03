from __future__ import annotations
import hashlib, math, random
from typing import Iterable, Sequence


def derived_seed(master: int, namespace: str, index: int = 0) -> int:
    payload = f"{int(master)}:{namespace}:{int(index)}".encode("utf-8")
    return int.from_bytes(hashlib.blake2s(payload, digest_size=4).digest(), "big")


def rng_for(master: int, namespace: str, index: int = 0) -> random.Random:
    return random.Random(derived_seed(master, namespace, index))


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def random_point_ellipse(rng: random.Random, rx: float, ry: float, margin: float = 0.0) -> tuple[float, float]:
    angle = rng.uniform(0.0, math.tau)
    radius = math.sqrt(rng.random())
    return (math.cos(angle) * max(0.0, rx - margin) * radius,
            math.sin(angle) * max(0.0, ry - margin) * radius)


def weighted_choice(rng: random.Random, values: Sequence[tuple[object, float]]):
    if not values:
        raise ValueError("No hay valores para seleccionar")
    total = sum(max(0.0, float(weight)) for _, weight in values)
    if total <= 0:
        return values[0][0]
    cursor = rng.random() * total
    for value, weight in values:
        cursor -= max(0.0, float(weight))
        if cursor <= 0:
            return value
    return values[-1][0]


def vec_add(a: Iterable[float], b: Iterable[float]) -> list[float]:
    return [float(x) + float(y) for x, y in zip(a, b)]


def vec_lerp(a: Sequence[float], b: Sequence[float], t: float) -> list[float]:
    return [lerp(float(x), float(y), t) for x, y in zip(a, b)]
