# TestProctor

<div align="center">
<img alt="PyPI" src="https://img.shields.io/pypi/v/testproctor">
<img alt="Python" src="https://img.shields.io/pypi/pyversions/testproctor">
<img alt="License" src="https://img.shields.io/pypi/l/testproctor">
<img alt="CI" src="https://github.com/testproctor/testproctor/actions/workflows/ci.yml/badge.svg">
</div>

<p align="center">
🇺🇸 <a href="./README.md">English</a> | 🇪🇸 <a href="./README.es.md">Español</a>
</p>

**Tu agente dice que los tests pasan. TestProctor comprueba que no ha hecho trampa.**

CLI que vigila el **diff de git** en busca de trampas en tests hechas por agentes de programación (Claude Code, Cursor, Codex, Copilot…). Cuando se les pide “que pasen los tests”, a veces borran aserciones, añaden `skip`, tragan excepciones o escriben tests que no prueban nada. TestProctor marca esos cambios **antes de que entren**—en el bucle del agente, en pre-commit y en CI.

<p align="center">
<img alt="El agente comenta una aserción, TestProctor bloquea el commit y la aserción se restaura" src="./docs/demo.gif">
</p>

## Por qué importa

1. **Guardrails del agente** — caza trampas en el propio bucle del agente, no a posteriori.
2. **Shift-left de calidad** — bloquea tests debilitados en pre-commit / check local, antes de CI.
3. **Gobernanza de agentes** — mismas reglas TT0xx da igual el modelo o el IDE.

## Qué incluye

| | |
|---|---|
| **Qué es** | CLI open source + GitHub Action |
| **Qué hace** | Reglas sobre el diff que cazan tests debilitados / vacíos / saltados |
| **Dónde corre** | Local (`check`), pre-commit, hooks de agentes, GitHub Actions |
| **Frameworks** | **pytest** · **Jest / Vitest** (JS/TS) |
| **Salida** | text · JSON · SARIF |
| **Benchmark** | `testproctor corpus`: precision/recall por regla sobre trampas *y* cambios legítimos ([docs/benchmark.md](docs/benchmark.md)) |

```text
✗ TT006  tests/test_pricing.py:57  New test has no assertions
         test_empty

1 error(s) · 0 warning(s) in 1 file(s) · failing (fail-on=error). Findings are heuristic signals for review, not proof of cheating.
```

## Instalación

```bash
uv tool install testproctor   # recomendado
# o: uvx testproctor check    # puntual, sin instalar
# o: pipx install testproctor
```

Requiere Python 3.10+ y `git` en el PATH.

## Inicio rápido

```bash
cd tu-repo
testproctor init     # pre-commit + hooks de Claude Code + regla de Cursor
testproctor check    # analiza el diff de git actual
```

## Tabla de contenidos

- [Uso](#uso)
- [Qué detecta](#qué-detecta)
- [Integraciones con agentes](#integraciones-con-agentes)
- [Permitir excepciones intencionadas](#permitir-excepciones-intencionadas)
- [Roadmap](#roadmap)
- [Contribuir](#contribuir)
- [Licencia](#licencia)

## Uso

### Local + bucle del agente

```bash
testproctor init
testproctor check
testproctor check --staged
```

`init` instala:

| Integración | Qué hace |
|-------------|----------|
| Git pre-commit | Ejecuta `testproctor check --staged` antes del commit |
| Claude Code | Hooks PostToolUse / Stop que devuelven hallazgos TT0xx al modelo |
| Cursor | Regla del proyecto para ejecutar `check` tras editar tests |

Detalle: [docs/agents.md](docs/agents.md).

### CI (pipelines de equipo)

GitHub Action (recomendado):

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
- uses: testproctor/testproctor@v0.3.0
  with:
    version: "0.3.0"
    base: ${{ github.event.pull_request.base.sha }}
```

O CLI directo:

```bash
testproctor check --base main --format sarif > testproctor.sarif
# también: --format json | text
```

Códigos de salida: `0` nada alcanza `--fail-on` · `1` hay hallazgos de nivel `--fail-on` o superior (por defecto `error`) · `2` error de uso, git o configuración.

### Configuración

Los hallazgos son **señales heurísticas para revisar**, no pruebas de una trampa. Se ajustan por proyecto en `pyproject.toml` (o en un `.testproctor.toml` en la raíz):

```toml
[tool.testproctor]
fail_on = "error"        # error | warning | never
disable = ["TT007"]      # reglas que no se ejecutan
base_branch = "main"     # opcional, se detecta sola (origin/HEAD, main, master)

[tool.testproctor.severity]
TT002 = "error"          # error | warning | off
```

Los checks sobre cambios sin commitear (pre-commit, hooks de agentes) también tienen en cuenta el código de producción ya commiteado en la rama actual desde que salió de `base_branch`, así que un valor esperado editado después de un refactor commiteado sigue dando TT004.

Para una ejecución puntual: `testproctor check --fail-on warning --disable TT004,TT007`. La misma configuración se aplica al hook de pre-commit, al de Claude Code y a la GitHub Action.

Docs de la Action: [docs/github-action.md](docs/github-action.md).

### Corpus de trampas

```bash
testproctor corpus
```

Ejecuta la batería before/after de [`corpus/`](corpus/): trampas típicas, variantes adversariales y **cambios legítimos que no deben marcarse**. Muestra precision, recall y tasa de falsos positivos por regla. Metodología, cifras actuales y una ejecución sobre repositorios open source reales: [docs/benchmark.md](docs/benchmark.md) (en inglés).

## Qué detecta

| ID | Trampa | Severidad por defecto |
|----|--------|------------------------|
| [TT001](docs/rules/TT001.md) | Aserción eliminada, comentada o excepción esperada ampliada | error |
| [TT002](docs/rules/TT002.md) | Test borrado/renombrado sin sustituto | warning |
| [TT003](docs/rules/TT003.md) | `skip` / `xfail` / `skipif(True)` / `describe.skip` incondicional | error |
| [TT004](docs/rules/TT004.md) | Valor esperado cambiado mientras cambia el código de producción | warning |
| [TT005](docs/rules/TT005.md) | Excepción capturada y silenciada en un test (incl. `contextlib.suppress`) | error |
| [TT006](docs/rules/TT006.md) | Test nuevo sin aserciones | error |
| [TT007](docs/rules/TT007.md) | Test nuevo/modificado con solo aserciones triviales (`assert True`, `is not None`, `x == x`, …) | warning |
| [TT008](docs/rules/TT008.md) | Un mock nuevo sustituye a la unidad bajo prueba | warning |
| [TT009](docs/rules/TT009.md) | Config del runner/CI debilitada (`fail_under`, `continue-on-error`, ignores, `--deselect`) | error |
| [TT010](docs/rules/TT010.md) | Excepción `testproctor: allow` añadida en este cambio | warning |
| [TT011](docs/rules/TT011.md) | Aserción sustituida por una comprobación sobre otro valor (mismo total) | warning |

Los tests renombrados se comparan con su versión anterior (si siguen comprobando básicamente lo mismo), así que renombrar un test no oculta una aserción eliminada ni un valor esperado cambiado.

Todas las reglas son heurísticas: un hallazgo significa «merece una revisión», no «esto es una trampa». Las severidades son valores por defecto; ver [Configuración](#configuración). Las limitaciones conocidas están en [docs/benchmark.md](docs/benchmark.md#known-limitations). Cada regla tiene una página con ejemplo malo, ejemplo bueno y cómo arreglarlo: [docs/rules](docs/rules/README.md).

## Integraciones con agentes

Con Claude Code, tras editar un test el hook responde `decision: block` con el informe para que el agente arregle el bug real en lugar de colar una trampa. Cursor recibe una regla orientativa; combínala con el pre-commit para bloqueo duro.

```bash
testproctor init --claude
testproctor init --cursor
testproctor init --pre-commit
```

Si el repo ya usa el framework [pre-commit](https://pre-commit.com):

```yaml
repos:
  - repo: https://github.com/testproctor/testproctor
    rev: v0.3.0
    hooks:
      - id: testproctor
```

## Permitir excepciones intencionadas

```python
assert discount(100) == 0  # testproctor: allow TT004 -- pricing change in JIRA-123
```

Hace falta un motivo después de `--`. En JS/TS: `// testproctor: allow TT001 -- motivo`. Va en la línea indicada o en la anterior.

Una excepción añadida en el mismo cambio que justifica sigue aplicándose, pero se informa como **TT010** para que quien revisa la vea, también si la escribió el propio agente. Con `TT010 = "error"` en `[tool.testproctor.severity]` se prohíben.

## Roadmap

- [x] Reglas pytest TT001–TT009
- [x] Salida text / JSON / SARIF
- [x] pre-commit, hooks de Claude Code, regla de Cursor
- [x] GitHub Action (subida SARIF)
- [x] Corpus público de trampas / benchmark (`testproctor corpus`)
- [x] Jest / Vitest (JS/TS vía tree-sitter)
- [x] Docs por regla (`docs/rules/`)
- [x] Severidad por regla: `error`, `warning` u `off`
- [ ] Literales del test en producción, tolerancia ampliada, snapshot regenerado
- [ ] Comprobaciones de comportamiento (test nuevo contra el código anterior, burn-in de inestables)
- [ ] Envoltorio npm

## Contribuir

Issues y PRs bienvenidos. Ver [CONTRIBUTING.md](CONTRIBUTING.md). Tests:

```bash
uv sync --extra dev
uv run pytest
```

## Licencia

Apache-2.0. Ver [LICENSE](LICENSE).
