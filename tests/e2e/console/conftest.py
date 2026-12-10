"""Run the development console over real loopback HTTP for Chromium tests."""

from collections.abc import Iterator
from socket import AF_INET, SOCK_STREAM, socket
from threading import Thread
from time import monotonic, sleep

import pytest
import uvicorn
from playwright.sync_api import Page, sync_playwright

from campus_reuse_desk.console.dev_app import create_app


@pytest.fixture
def page() -> Iterator[Page]:
    """Close Chromium and its event loop before pytest returns to backend tests."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser.new_page(viewport={"width": 1440, "height": 900})
        finally:
            browser.close()


@pytest.fixture(scope="session")
def console_url() -> Iterator[str]:
    """Start a disposable fixture app with a short scripted planning pause."""
    with socket(AF_INET, SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(interval=0.5), log_level="error"))
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = monotonic() + 5
            while not server.started and worker.is_alive() and monotonic() < deadline:
                sleep(0.02)
            if not server.started:
                pytest.fail("The local fixture console failed to start.")
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            worker.join(timeout=5)
