import logging
import time

import schedule

from config import Config
from github_client import GitHubCopilotClient
from metrics import MetricsState, setup_meter_provider

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def collect_metrics(client: GitHubCopilotClient, state: MetricsState) -> None:
    logger.info("Collecting Copilot metrics...")
    try:
        data = client.fetch_metrics()
        state.update(data)
        date = data.get("date", "unknown")
        active = data.get("total_active_users", 0)
        completions_count = len(data.get("completions", {}))
        logger.info(
            "Processed metrics for %s: active_users=%d, completion_entries=%d",
            date,
            active,
            completions_count,
        )
    except Exception:
        logger.error("Failed to collect metrics", exc_info=True)


def main() -> None:
    config = Config()
    config.validate()

    logger.info(
        "Starting Copilot exporter (org=%s, mode=%s, interval=%ds)",
        config.github_org,
        config.api_mode,
        config.poll_interval_seconds,
    )

    state = MetricsState()
    provider = setup_meter_provider(config.otel_endpoint, state)

    client = GitHubCopilotClient(
        token=config.github_token,
        org=config.github_org,
        api_mode=config.api_mode,
    )

    # Collect immediately on startup
    collect_metrics(client, state)

    # Schedule periodic collection
    schedule.every(config.poll_interval_seconds).seconds.do(
        collect_metrics, client, state
    )

    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()
