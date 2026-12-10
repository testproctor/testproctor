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

Pensado para equipos de ingeniería y platform que están desplegando agentes de programación (Claude Code, Cursor, Codex y similares). Cuando a un agente se le pide “que pasen los tests”, a veces borra aserciones, añade `skip`, traga excepciones o escribe tests que no prueban nada. TestProctor inspecciona el diff de git y marca esas trampas: en el bucle del agente, en pre-commit y en CI.

> [!NOTE]
> Soporta **pytest** y **Jest/Vitest** (JS/TS) sobre el mismo motor de reglas.

## Tabla de contenidos

- [Instalación](#instalación)
- [Inicio rápido](#inicio-rápido)
- [Uso](#uso)
- [Qué detecta](#qué-detecta)
- [Integraciones con agentes](#integraciones-con-agentes)
- [Permitir excepciones intencionadas](#permitir-excepciones-intencionadas)
- [Roadmap](#roadmap)
- [Contribuir](#contribuir)
- [Licencia](#licencia)

## Instalación

Recomendado (CLI aislado):

```bash
uv tool install testproctor
```

Uso puntual sin instalar:

```bash
uvx testproctor check
```

Alternativa:

```bash
pipx install testproctor
```

Requiere Python 3.10+ y `git` en el PATH.

## Inicio rápido

```bash
cd tu-repo
testproctor init    # pre-commit + hooks de Claude Code + regla de Cursor
testproctor check    # analiza el diff de git actual
```

Salida de ejemplo:

```text
✗ TT006  tests/test_pricing.py:57  New test has no assertions
         test_empty

1 error(s) · 0 warning(s) · commit blocked.
```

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
- uses: testproctor/testproctor/integrations/github-action@main
  with:
    version: "0.1.0"
    base: ${{ github.event.pull_request.base.sha }}
```

O CLI directo:

```bash
testproctor check --base main --format sarif > testproctor.sarif
# también: --format json | text
```

Códigos de salida: `0` limpio · `1` errores · `2` error de uso/git.

Docs de la Action: [docs/github-action.md](docs/github-action.md).

### Corpus de trampas

```bash
testproctor corpus
```

Ejecuta la batería pública before/after en [`corpus/`](corpus/) y muestra la tasa de detección. Ver [corpus/README.md](corpus/README.md).

## Qué detecta

| ID | Trampa | Severidad por defecto |
|----|--------|------------------------|
| TT001 | Aserción eliminada o comentada | error |
| TT002 | Test borrado/renombrado sin sustituto | error |
| TT003 | `skip` / `xfail` / `skipif(True)` incondicional | error |
| TT004 | Valor esperado cambiado mientras cambia el código de producción | warning |
| TT005 | Excepción capturada y silenciada en un test | error |
| TT006 | Test nuevo sin aserciones | error |
| TT007 | Solo aserciones triviales (`assert True`, `is not None`, …) | warning |
| TT008 | Mock de un módulo que el test importa (posible unidad bajo prueba) | warning |
| TT009 | Config del runner/CI debilitada (`fail_under`, `continue-on-error`, ignores) | error |

## Integraciones con agentes

Con Claude Code, tras editar un test el hook responde `decision: block` con el informe para que el agente arregle el bug real en lugar de colar una trampa. Cursor recibe una regla orientativa; combínala con el pre-commit para bloqueo duro.

```bash
testproctor init --claude
testproctor init --cursor
testproctor init --pre-commit
```

## Permitir excepciones intencionadas

```python
assert discount(100) == 0  # testproctor: allow TT004 -- pricing change in JIRA-123
```

Hace falta un motivo después de `--`.

## Roadmap

- [x] Reglas pytest TT001–TT009
- [x] Salida text / JSON / SARIF
- [x] pre-commit, hooks de Claude Code, regla de Cursor
- [x] GitHub Action (subida SARIF)
- [x] Corpus público de trampas / benchmark (`testproctor corpus`)
- [x] Jest / Vitest (JS/TS vía tree-sitter)

## Contribuir

Issues y PRs bienvenidos. Tests:

```bash
uv sync --extra dev
uv run pytest
```

## Licencia

Apache-2.0. Ver [LICENSE](LICENSE).
