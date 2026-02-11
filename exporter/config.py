import os
import sys


class Config:
    def __init__(self):
        self.github_token = os.environ.get("GITHUB_TOKEN", "")
        self.github_org = os.environ.get("GITHUB_ORG", "")
        self.api_mode = os.environ.get("API_MODE", "new")
        self.poll_interval_seconds = int(
            os.environ.get("POLL_INTERVAL_SECONDS", "3600")
        )
        self.otel_endpoint = os.environ.get(
            "OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"
        )

    def validate(self):
        if not self.github_token:
            print("ERROR: GITHUB_TOKEN is required")
            sys.exit(1)
        if not self.github_org:
            print("ERROR: GITHUB_ORG is required")
            sys.exit(1)
        if self.api_mode not in ("new", "legacy"):
            print(f"ERROR: API_MODE must be 'new' or 'legacy', got '{self.api_mode}'")
            sys.exit(1)
