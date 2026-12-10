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
        uses: testproctor/testproctor/integrations/github-action@main
        with:
          version: "0.0.1"   # pin a PyPI release in production
          base: ${{ github.event.pull_request.base.sha }}
          upload-sarif: true
          fail-on-findings: true
```

> [!NOTE]
> Pin `version` to a published PyPI release for consumer repos. Leave `version`
> empty only when dogfooding a checkout of this repository.

## Inputs

| Input | Default | Description |
|-------|---------|-------------|
| `base` | PR base SHA or `origin/main` | Git ref to diff against |
| `version` | _(empty → install from action repo)_ | PyPI version, e.g. `0.0.1` |
| `format` | `sarif` | `text`, `json`, or `sarif` |
| `report-path` | `testproctor.sarif` | Report file path |
| `upload-sarif` | `true` | Upload to code scanning |
| `fail-on-findings` | `true` | Fail the job on TT errors |
| `working-directory` | `.` | Subdirectory to analyze |
| `python-version` | `3.11` | Runner Python |

## Without the Action

```bash
pip install testproctor==0.0.1
testproctor check --base origin/main --format sarif > testproctor.sarif
```

## Permissions

SARIF upload needs `security-events: write`. Private repos and orgs may also need
code scanning enabled.
