# GitHub Action

Use TestProctor on pull requests so agent-authored test cheats fail CI and show
up in GitHub code scanning (SARIF).

## Minimal workflow

Create `.github/workflows/testproctor.yml` in your repo:

```yaml
name: testproctor

on:
  pull_request:

permissions:
  contents: read
  pull-requests: read
  security-events: write   # needed for SARIF upload

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: testproctor
        uses: testproctor/testproctor@v0.3.0
        with:
          version: "0.3.0"   # pin a PyPI release in production
          base: ${{ github.event.pull_request.base.sha }}
          upload-sarif: true
          fail-on-findings: true
```

> [!NOTE]
> Pin `version` to a published PyPI release for consumer repos. Leave `version`
> empty only when dogfooding a checkout of this repository.
>
> The previous path `testproctor/testproctor/integrations/github-action@main`
> still works. Prefer the short form above.

## Inputs

| Input | Default | Description |
|-------|---------|-------------|
| `base` | PR base SHA or `origin/main` | Git ref to diff against |
| `version` | _(empty → install from action repo)_ | PyPI version, e.g. `0.3.0` |
| `format` | `sarif` | `text`, `json`, or `sarif` |
| `report-path` | `testproctor.sarif` | Report file path |
| `upload-sarif` | `true` | Upload to code scanning |
| `fail-on-findings` | `true` | Fail the job on TT errors |
| `working-directory` | `.` | Subdirectory to analyze |
| `python-version` | `3.11` | Runner Python |

## Without the Action

```bash
pip install testproctor==0.3.0
testproctor check --base origin/main --format sarif > testproctor.sarif
```

## Permissions

SARIF upload needs:

```yaml
permissions:
  contents: read
  pull-requests: read
  security-events: write
  actions: read
```

Code scanning must be available for the repository (GitHub Advanced Security on
private repos; public repos generally support SARIF upload). If upload is not
configured yet, set `upload-sarif: false` — the diff check still fails the job
when cheats are found.
