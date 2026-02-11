import json
import logging
from datetime import datetime, timedelta, timezone

import requests

logger = logging.getLogger(__name__)

GITHUB_API_BASE = "https://api.github.com"


class GitHubCopilotClient:
    def __init__(self, token: str, org: str, api_mode: str = "new"):
        self.token = token
        self.org = org
        self.api_mode = api_mode
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def fetch_metrics(self) -> dict:
        if self.api_mode == "new":
            try:
                return self._fetch_new_api()
            except Exception:
                logger.warning(
                    "New API failed, falling back to legacy API", exc_info=True
                )
                return self._fetch_legacy_api()
        else:
            return self._fetch_legacy_api()

    def _fetch_new_api(self) -> dict:
        url = (
            f"{GITHUB_API_BASE}/orgs/{self.org}"
            f"/copilot/metrics/reports/organization-1-day"
        )
        logger.info("Fetching metrics from new API: %s", url)
        resp = self.session.get(url)
        resp.raise_for_status()
        report = resp.json()

        download_links = report.get("download_links", [])
        if not download_links:
            logger.warning("No download links found in report response")
            return self._empty_metrics()

        latest_link = download_links[-1]
        download_url = latest_link.get("url", "")
        if not download_url:
            logger.warning("Download link has no URL")
            return self._empty_metrics()

        logger.info("Downloading report from signed URL")
        dl_resp = requests.get(download_url, timeout=60)
        dl_resp.raise_for_status()

        return self._parse_ndjson_report(dl_resp.text)

    def _parse_ndjson_report(self, text: str) -> dict:
        metrics = self._empty_metrics()
        for line in text.strip().split("\n"):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                logger.warning("Skipping invalid JSON line: %s", line[:100])
                continue
            self._merge_record(metrics, record)
        return metrics

    def _merge_record(self, metrics: dict, record: dict) -> None:
        date = record.get("date", "")
        if date:
            metrics["date"] = date

        if "total_active_users" in record:
            metrics["total_active_users"] = record["total_active_users"]
        if "total_engaged_users" in record:
            metrics["total_engaged_users"] = record["total_engaged_users"]

        for feature in ("copilot_ide_code_completions", "copilot_ide_chat",
                        "copilot_dotcom_chat", "copilot_dotcom_pull_requests"):
            if feature not in record:
                continue
            feature_data = record[feature]
            if feature_data is None:
                continue

            if "total_engaged_users" in feature_data:
                metrics.setdefault("feature_engaged_users", {})[feature] = (
                    feature_data["total_engaged_users"]
                )

            if feature == "copilot_ide_code_completions":
                self._parse_completions(metrics, feature_data)
            elif feature in ("copilot_ide_chat", "copilot_dotcom_chat"):
                self._parse_chat(metrics, feature_data, feature)
            elif feature == "copilot_dotcom_pull_requests":
                self._parse_pr_summaries(metrics, feature_data)

    def _parse_completions(self, metrics: dict, data: dict) -> None:
        editors = data.get("editors", [])
        for editor in editors:
            ide = editor.get("name", "unknown")
            models = editor.get("models", [])
            for model_entry in models:
                model = model_entry.get("name", "unknown")
                languages = model_entry.get("languages", [])
                for lang_entry in languages:
                    language = lang_entry.get("name", "unknown")
                    key = (language, ide, model)
                    entry = metrics["completions"].get(key, {
                        "suggestions": 0,
                        "acceptances": 0,
                        "lines_suggested": 0,
                        "lines_accepted": 0,
                    })
                    entry["suggestions"] += lang_entry.get(
                        "total_code_suggestions", 0
                    )
                    entry["acceptances"] += lang_entry.get(
                        "total_code_acceptances", 0
                    )
                    entry["lines_suggested"] += lang_entry.get(
                        "total_code_lines_suggested", 0
                    )
                    entry["lines_accepted"] += lang_entry.get(
                        "total_code_lines_accepted", 0
                    )
                    metrics["completions"][key] = entry

    def _parse_chat(self, metrics: dict, data: dict, feature: str) -> None:
        chat_type = "ide" if "ide" in feature else "dotcom"
        editors = data.get("editors", data.get("models", []))
        if isinstance(editors, list):
            for editor in editors:
                ide = editor.get("name", chat_type)
                models = editor.get("models", [])
                if models:
                    for model_entry in models:
                        model = model_entry.get("name", "unknown")
                        key = (ide, model, chat_type)
                        count = model_entry.get("total_chats", 0)
                        existing = metrics["chat"].get(key, 0)
                        metrics["chat"][key] = existing + count
                else:
                    total = editor.get("total_chats", 0)
                    key = (ide, "unknown", chat_type)
                    existing = metrics["chat"].get(key, 0)
                    metrics["chat"][key] = existing + total

    def _parse_pr_summaries(self, metrics: dict, data: dict) -> None:
        repos = data.get("repositories", [])
        for repo in repos:
            repo_name = repo.get("name", "unknown")
            models = repo.get("models", [])
            total = sum(
                m.get("total_pr_summaries_created", 0) for m in models
            )
            existing = metrics["pr_summaries"].get(repo_name, 0)
            metrics["pr_summaries"][repo_name] = existing + total

    def _fetch_legacy_api(self) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(days=1)).strftime(
            "%Y-%m-%d"
        )
        url = f"{GITHUB_API_BASE}/orgs/{self.org}/copilot/metrics"
        logger.info("Fetching metrics from legacy API: %s (since=%s)", url, since)
        resp = self.session.get(url, params={"since": since})
        resp.raise_for_status()
        data = resp.json()
        return self._parse_legacy_response(data)

    def _parse_legacy_response(self, data: list | dict) -> dict:
        metrics = self._empty_metrics()
        if isinstance(data, dict):
            data = [data]

        for day in data:
            if "total_active_users" in day:
                metrics["total_active_users"] = day["total_active_users"]
            if "total_engaged_users" in day:
                metrics["total_engaged_users"] = day["total_engaged_users"]
            if "date" in day:
                metrics["date"] = day["date"]

            for feature in ("copilot_ide_code_completions", "copilot_ide_chat",
                            "copilot_dotcom_chat", "copilot_dotcom_pull_requests"):
                if feature not in day:
                    continue
                feature_data = day[feature]
                if feature_data is None:
                    continue

                if "total_engaged_users" in feature_data:
                    metrics.setdefault("feature_engaged_users", {})[feature] = (
                        feature_data["total_engaged_users"]
                    )

                if feature == "copilot_ide_code_completions":
                    self._parse_completions(metrics, feature_data)
                elif feature in ("copilot_ide_chat", "copilot_dotcom_chat"):
                    self._parse_chat(metrics, feature_data, feature)
                elif feature == "copilot_dotcom_pull_requests":
                    self._parse_pr_summaries(metrics, feature_data)

        return metrics

    def _empty_metrics(self) -> dict:
        return {
            "date": "",
            "total_active_users": 0,
            "total_engaged_users": 0,
            "feature_engaged_users": {},
            "completions": {},
            "chat": {},
            "pr_summaries": {},
        }
