# GitHub Copilot Monitoring

[English](README.md)

GitHub Copilot の利用状況メトリクスをOrganizationレベルで収集し、Grafanaダッシュボードで可視化する監視システムです。

## アーキテクチャ

```
GitHub API  →  Python Exporter  →  OTel Collector  →  VictoriaMetrics  →  Grafana
               (OTLP gRPC:4317)    (OTLP HTTP)        (Prometheus互換)     (:3000)
```

すべてのコンポーネントはDocker Composeで管理されるコンテナとして動作します。

## 前提条件

- Docker および Docker Compose
- **Copilot Business** または **Copilot Enterprise** プランが有効なGitHub Organization
- Organization の Copilot メトリクス読み取り権限を持つ GitHub Personal Access Token

> **注意:** このシステムにはOrganizationレベルのCopilotプランが必要です。Individual/Pro/Freeプランではメトリクス APIが提供されていません。

## クイックスタート

1. リポジトリをクローンし、`.env` ファイルを作成:

```bash
cp .env.example .env
```

2. `.env` にGitHubトークンとOrganization名を設定:

```
GITHUB_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
GITHUB_ORG=your-organization
```

3. 全サービスを起動:

```bash
docker compose up --build -d
```

4. ダッシュボードにアクセス:
   - **Grafana**: http://localhost:3000 (admin / admin)
   - **VictoriaMetrics UI**: http://localhost:8428/vmui

## GitHubトークンの作成

### Fine-grained Personal Access Token（推奨）

1. https://github.com/settings/tokens?type=beta にアクセス
2. **「Generate new token」** をクリック
3. **Resource owner** に対象のOrganizationを選択
4. **Organization permissions** で **GitHub Copilot Business** を `Read-only` に設定
5. トークンを生成してコピー

### Classic Personal Access Token

1. https://github.com/settings/tokens にアクセス
2. **「Generate new token (classic)」** をクリック
3. スコープ `read:org`、`manage_billing:copilot` を選択
4. トークンを生成してコピー

## 設定

| 変数 | 必須 | デフォルト | 説明 |
|---|---|---|---|
| `GITHUB_TOKEN` | Yes | - | GitHub PAT（Org Copilot読み取り権限） |
| `GITHUB_ORG` | Yes | - | GitHub Organization名 |
| `API_MODE` | No | `new` | `new` または `legacy` |
| `POLL_INTERVAL_SECONDS` | No | `3600` | ポーリング間隔（秒） |

### APIモード

- **`new`**（デフォルト）: `/orgs/{org}/copilot/metrics/reports/organization-1-day` エンドポイントを使用。失敗時はlegacyにフォールバック。
- **`legacy`**: `/orgs/{org}/copilot/metrics` エンドポイントを使用。2026年4月2日に廃止予定。

## メトリクス

| メトリクス名 | 型 | 説明 | ラベル |
|---|---|---|---|
| `copilot.active_users` | Gauge | アクティブユーザー数 | `period` |
| `copilot.engaged_users` | Gauge | エンゲージユーザー数 | `period`, `feature` |
| `copilot.completions.suggestions` | Gauge | コード補完提案数 | `language`, `ide`, `model` |
| `copilot.completions.acceptances` | Gauge | コード補完受諾数 | `language`, `ide`, `model` |
| `copilot.completions.acceptance_rate` | Gauge | 受諾率(%) | `language`, `ide`, `model` |
| `copilot.completions.lines_suggested` | Gauge | 提案行数 | `language`, `ide`, `model` |
| `copilot.completions.lines_accepted` | Gauge | 受諾行数 | `language`, `ide`, `model` |
| `copilot.chat.interactions` | Gauge | チャット対話数 | `ide`, `model`, `chat_type` |
| `copilot.pr_summaries` | Gauge | PR要約作成数 | `repository` |

> PromQLクエリでは、ドットがアンダースコアに変換されます（例: `copilot_active_users`）。

## Grafanaダッシュボード

**GitHub Copilot Overview** ダッシュボードが自動プロビジョニングされます:

- **Row 1 - 概要**: アクティブユーザー数、エンゲージユーザー数、受諾率、チャット数
- **Row 2 - トレンド**: 提案数/受諾数推移、受諾率推移、提案行数/受諾行数推移
- **Row 3 - 内訳**: 言語別提案数（円）、IDE別提案数（円）、言語別受諾率（棒）
- **Row 4 - チャット & PR**: チャットタイプ別対話数、リポジトリ別PR要約数

テンプレート変数（`language`、`ide`）で全パネルをフィルタリングできます。

## コンポーネント

| サービス | イメージ | ポート |
|---|---|---|
| copilot-exporter | カスタム（Python 3.12） | - |
| otel-collector | `otel/opentelemetry-collector-contrib:0.117.0` | 4317, 4318 |
| victoriametrics | `victoriametrics/victoria-metrics:v1.108.0` | 8428 |
| grafana | `grafana/grafana:11.4.0` | 3000 |

VictoriaMetricsのデータ保持期間は180日です。

## ライセンス

MIT
