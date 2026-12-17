"""Starts the real backend and a production frontend build, then drives a browser.

    cd frontend && npm install
    pip install -r e2e/requirements.txt
    pytest e2e

To test an already running stack (e.g. docker compose) instead, set
E2E_BASE_URL and E2E_BACKEND_PORT, and start it with TOTAL_ROUNDS=1
TURN_SECONDS=20 REVEAL_SECONDS=2 DISCONNECT_GRACE_SECONDS=3.
"""
import os
import shutil
import socket
import subprocess
import sys
import time

import pytest
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Separate from the dev ports, so tests run next to a live stack.
BACKEND_PORT = int(os.environ.get("E2E_BACKEND_PORT", "8100"))
FRONTEND_PORT = int(os.environ.get("E2E_FRONTEND_PORT", "3100"))
EXTERNAL_URL = os.environ.get("E2E_BASE_URL")
BASE_URL = EXTERNAL_URL or f"http://localhost:{FRONTEND_PORT}"


def wait_for_port(port, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.2)
    raise RuntimeError(f"nothing is listening on port {port}")


def port_is_busy(port):
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


class Backend:
    def __init__(self):
        self.process = None

    def start(self):
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--port", str(BACKEND_PORT), "--log-level", "warning"],
            cwd=os.path.join(ROOT, "backend"),
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "CORS_ORIGINS": BASE_URL,
                # One short game: 1 round, turns long enough to draw and guess.
                "TOTAL_ROUNDS": "1",
                "TURN_SECONDS": "20",
                "REVEAL_SECONDS": "2",
                "DISCONNECT_GRACE_SECONDS": "3",
            },
        )
        wait_for_port(BACKEND_PORT)

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process = None


@pytest.fixture(scope="session")
def backend():
    if EXTERNAL_URL:
        yield None
        return
    assert not port_is_busy(BACKEND_PORT), f"port {BACKEND_PORT} is already in use"
    server = Backend()
    server.start()
    yield server
    server.stop()


@pytest.fixture(scope="session")
def frontend():
    if EXTERNAL_URL:
        yield
        return
    assert not port_is_busy(FRONTEND_PORT), f"port {FRONTEND_PORT} is already in use"
    frontend_dir = os.path.join(ROOT, "frontend")
    next_cli = [shutil.which("node"), "node_modules/next/dist/bin/next"]
    # The API address is compiled into the bundle, so build for the test port.
    subprocess.run(
        [*next_cli, "build"],
        cwd=frontend_dir,
        env={**os.environ, "NEXT_PUBLIC_API_URL": f"http://localhost:{BACKEND_PORT}"},
        stdout=subprocess.DEVNULL,
        check=True,
    )
    process = subprocess.Popen(
        [*next_cli, "start", "-p", str(FRONTEND_PORT)], cwd=frontend_dir, stdout=subprocess.DEVNULL
    )
    wait_for_port(FRONTEND_PORT)
    yield
    process.kill()
    process.wait()


@pytest.fixture(scope="session")
def browser(backend, frontend):
    with sync_playwright() as playwright:
        # E2E_BROWSER_CHANNEL=msedge or chrome uses an installed browser.
        browser = playwright.chromium.launch(channel=os.environ.get("E2E_BROWSER_CHANNEL") or None)
        yield browser
        browser.close()


@pytest.fixture
def new_player(browser):
    """Each call is a separate person: own storage, own socket."""
    contexts = []

    def factory():
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        contexts.append(context)
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda error, page=page: page.errors.append(str(error)))
        page.goto(BASE_URL)
        return page

    yield factory
    for context in contexts:
        context.close()


def create_room(page, username):
    page.get_by_label("Username").fill(username)
    page.get_by_role("button", name="Create Room").click()
    page.wait_for_url("**/lobby/**")
    return page.url.rsplit("/", 1)[1]


def join_room(page, username, code):
    page.get_by_label("Username").fill(username)
    page.get_by_label("Room code").fill(code)
    page.get_by_role("button", name="Join").click()
    page.wait_for_url("**/lobby/**")
