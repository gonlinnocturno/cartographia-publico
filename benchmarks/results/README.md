# Resultados de duelos

Un JSON por tanda. Formato y campos obligatorios en `docs/AI_MODEL_BENCHMARK.md`.

```bash
python tools/benchmark_score.py benchmarks/results/*.json
```

Los resultados **sí** se versionan: son la evidencia del ledger. Lo que no se
versiona es el material de las pruebas —fixtures y claves de la categoría C, que
viven en `build/`— porque un fixture publicado queda contaminado para siempre.
