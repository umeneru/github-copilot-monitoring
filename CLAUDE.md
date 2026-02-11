# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## プロジェクト概要

GitHub Copilot のOrganizationレベル利用メトリクスを監視するシステム。Python製エクスポーターがGitHub APIからデータを取得し、OpenTelemetry → VictoriaMetrics → Grafana で可視化する。

## コマンド

```bash
# 起動（全サービスビルド＆起動）
docker compose up --build

# バックグラウンド起動
docker compose up -d --build

# ログ確認
docker compose logs -f copilot-exporter

# 停止
docker compose down

# Python構文チェック（ローカル）
python3 -m py_compile exporter/main.py
```

テストフレームワーク・リンターは未導入。

## アーキテクチャ

```
GitHub API → copilot-exporter → otel-collector → VictoriaMetrics → Grafana
              (OTLP gRPC:4317)   (OTLP HTTP)      (Prometheus互換)     (:3000)
```

4コンテナすべて `docker-compose.yml` で管理。

### データフロー

1. **exporter/github_client.py** がGitHub APIからメトリクスを取得し、正規化された辞書に変換
2. **exporter/metrics.py** の `MetricsState`（スレッドセーフ辞書）にポーリング結果を格納。ObservableGaugeコールバックが読み取り、OTel SDKがOTLP gRPCでCollectorへ送信
3. **otel-collector** がbatch処理してVictoriaMetricsのOTLPエンドポイントへ転送
4. **Grafana** がVictoriaMetricsをPrometheusデータソースとしてクエリ

### GitHub API戦略（github_client.py）

- `API_MODE=new`（デフォルト）: `/orgs/{org}/copilot/metrics/reports/organization-1-day` → 署名付きURL → NDJSON。失敗時はlegacyにフォールバック
- `API_MODE=legacy`: `/orgs/{org}/copilot/metrics`（2026年4月廃止予定）

### OTelメトリクス名のマッピング

OTelのドット区切り名はVictoriaMetrics/PromQLではアンダースコアに変換される：
- `copilot.active_users` → `copilot_active_users`
- `copilot.completions.suggestions` → `copilot_completions_suggestions`

## 環境変数（.envに設定）

| 変数 | 必須 | デフォルト | 説明 |
|---|---|---|---|
| `GITHUB_TOKEN` | Yes | - | GitHub PAT（`read:org`スコープ） |
| `GITHUB_ORG` | Yes | - | Organization名 |
| `API_MODE` | No | `new` | `new` or `legacy` |
| `POLL_INTERVAL_SECONDS` | No | `3600` | ポーリング間隔（秒） |

## アクセスURL

- Grafana: http://localhost:3000（admin/admin）
- VictoriaMetrics UI: http://localhost:8428/vmui
- OTel Collector gRPC: localhost:4317

## 制約・注意事項

- Premium Requests使用量はAPIで取得不可（将来対応待ち）
- Legacy APIは2026年4月2日に廃止予定
- ダッシュボードJSONのデータソースUIDは `victoriametrics`（provisioning YAMLと一致させること）
