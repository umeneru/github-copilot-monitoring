# GitHub Copilot Monitoring

[日本語版](README.ja.md)

A monitoring system that collects GitHub Copilot usage metrics at the Organization level and visualizes them through Grafana dashboards.

## Architecture

```
GitHub API  →  Python Exporter  →  OTel Collector  →  VictoriaMetrics  →  Grafana
               (OTLP gRPC:4317)    (OTLP HTTP)        (Prometheus)        (:3000)
```

All components run as Docker containers managed by Docker Compose.

## Prerequisites

- Docker and Docker Compose
- GitHub Organization with **Copilot Business** or **Copilot Enterprise** plan
- GitHub Personal Access Token with Organization Copilot metrics read access

> **Note:** This system requires an Organization-level Copilot plan. Individual/Pro/Free plans do not provide the metrics API.

## Quick Start

1. Clone the repository and create your `.env` file:

```bash
cp .env.example .env
```

2. Edit `.env` with your GitHub token and Organization name:

```
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GITHUB_ORG=your-organization
```

3. Start all services:

```bash
docker compose up --build -d
```

4. Access the dashboards:
   - **Grafana**: http://localhost:3000 (admin / admin)
   - **VictoriaMetrics UI**: http://localhost:8428/vmui

## Creating a GitHub Token

### Fine-grained Personal Access Token (Recommended)

1. Go to https://github.com/settings/tokens?type=beta
2. Click **"Generate new token"**
3. Set **Resource owner** to your Organization
4. Under **Organization permissions**, set **GitHub Copilot Business** to `Read-only`
5. Generate and copy the token

### Classic Personal Access Token

1. Go to https://github.com/settings/tokens
2. Click **"Generate new token (classic)"**
3. Select scopes: `read:org`, `manage_billing:copilot`
4. Generate and copy the token

## Configuration

| Variable | Required | Default | Description |
|---|---|---|---|
| `GITHUB_TOKEN` | Yes | - | GitHub PAT with org Copilot read access |
| `GITHUB_ORG` | Yes | - | GitHub Organization name |
| `API_MODE` | No | `new` | `new` or `legacy` |
| `POLL_INTERVAL_SECONDS` | No | `3600` | Polling interval in seconds |

### API Modes

- **`new`** (default): Uses `/orgs/{org}/copilot/metrics/reports/organization-1-day` endpoint. Falls back to legacy on failure.
- **`legacy`**: Uses `/orgs/{org}/copilot/metrics` endpoint. Scheduled for deprecation on April 2, 2026.

## Metrics

| Metric | Type | Description | Labels |
|---|---|---|---|
| `copilot.active_users` | Gauge | Active users | `period` |
| `copilot.engaged_users` | Gauge | Engaged users | `period`, `feature` |
| `copilot.completions.suggestions` | Gauge | Code suggestions | `language`, `ide`, `model` |
| `copilot.completions.acceptances` | Gauge | Code acceptances | `language`, `ide`, `model` |
| `copilot.completions.acceptance_rate` | Gauge | Acceptance rate (%) | `language`, `ide`, `model` |
| `copilot.completions.lines_suggested` | Gauge | Lines suggested | `language`, `ide`, `model` |
| `copilot.completions.lines_accepted` | Gauge | Lines accepted | `language`, `ide`, `model` |
| `copilot.chat.interactions` | Gauge | Chat interactions | `ide`, `model`, `chat_type` |
| `copilot.pr_summaries` | Gauge | PR summaries created | `repository` |

> In PromQL queries, dots are converted to underscores (e.g., `copilot_active_users`).

## Grafana Dashboard

The **GitHub Copilot Overview** dashboard is automatically provisioned with:

- **Row 1 - Overview**: Active users, Engaged users, Acceptance rate, Chat interactions
- **Row 2 - Trends**: Suggestions/Acceptances over time, Acceptance rate trend, Lines suggested/accepted
- **Row 3 - Breakdown**: Suggestions by language (pie), Suggestions by IDE (pie), Acceptance rate by language (bar)
- **Row 4 - Chat & PRs**: Chat interactions by type, PR summaries by repository

Template variables (`language`, `ide`) allow filtering across all panels.

## Components

| Service | Image | Port |
|---|---|---|
| copilot-exporter | Custom (Python 3.12) | - |
| otel-collector | `otel/opentelemetry-collector-contrib:0.117.0` | 4317, 4318 |
| victoriametrics | `victoriametrics/victoria-metrics:v1.108.0` | 8428 |
| grafana | `grafana/grafana:11.4.0` | 3000 |

VictoriaMetrics retains data for 180 days.

## License

MIT
