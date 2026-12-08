"""Run the HTTP process on the port provided by Cloud Run."""

import logging
import os
import sys

import uvicorn


def main() -> None:
    """Start the backend with Cloud Run's listener settings."""
    app_logger = logging.getLogger("campus_reuse_desk")
    app_logger.addHandler(logging.StreamHandler(sys.stdout))
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    # Cloud Run routes requests through its IAM-protected ingress.
    host = "0.0.0.0"  # nosec B104
    uvicorn.run(
        "campus_reuse_desk.app:app",
        host=host,
        port=int(os.environ.get("PORT", "8080")),
    )


if __name__ == "__main__":
    main()
