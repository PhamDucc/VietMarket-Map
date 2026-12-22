import logging


def setup_logging(level: str = "INFO") -> None:
    # Never emit query strings that may contain a provider token at DEBUG level.
    logging.getLogger("urllib3.connectionpool").setLevel(logging.WARNING)
    logging.basicConfig(
        level=level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
