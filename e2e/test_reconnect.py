import json

from playwright.sync_api import expect

from conftest import BASE_URL, create_room
from test_drawing import BLACK, draw_line, expect_pixel, start_game

# Lets a test cut one tab's connection and hold it offline.
CONTROLLABLE_SOCKET = """
window.__sockets = [];
const Real = window.WebSocket;
window.WebSocket = class extends Real {
    constructor(url) {
        const ours = String(url).includes('/ws/');
        super(ours && window.__offline ? 'ws://localhost:1/' : url);
        if (ours) window.__sockets.push(this);
    }
};
"""


def test_reconnect_resyncs_the_canvas(new_player):
    (alice, bob), _ = start_game(new_player, "alice", "bob")
    bob.add_init_script(CONTROLLABLE_SOCKET)
    bob.reload()
    expect(bob.get_by_test_id("board")).to_be_visible()

    bob.evaluate("() => { window.__offline = true; window.__sockets.forEach(s => s.close()); }")
    expect(bob.get_by_role("alert").filter(has_text="Reconnecting")).to_be_visible()
    draw_line(alice, (100, 150), (600, 150))  # bob misses this
    bob.evaluate("() => { window.__offline = false; }")

    expect_pixel(bob, (350, 150), BLACK)
    expect(bob.get_by_role("alert").filter(has_text="Reconnecting")).to_have_count(0)


def test_a_duplicated_tab_takes_over_without_fighting(new_player):
    alice = new_player()
    code = create_room(alice, "alice")
    session = alice.evaluate("code => sessionStorage.getItem('scribble:session:' + code)", code)
    assert json.loads(session)["roomCode"] == code

    copy = alice.context.new_page()
    copy.goto(BASE_URL)
    copy.evaluate("([code, s]) => sessionStorage.setItem('scribble:session:' + code, s)", [code, session])
    copy.goto(f"{BASE_URL}/lobby/{code}")

    expect(alice.get_by_role("alert").filter(has_text="another tab")).to_be_visible()
    expect(copy.get_by_role("listitem")).to_have_count(1)
    copy.wait_for_timeout(1500)
    expect(copy.get_by_role("alert").filter(has_text="another tab")).to_have_count(0)


def test_a_server_restart_without_storage_is_explained(new_player, backend):
    if backend is None:
        return  # an external stack persists rooms; docker_smoke.py covers it
    alice = new_player()
    create_room(alice, "alice")
    expect(alice.get_by_role("listitem")).to_have_count(1)
    backend.stop()
    expect(alice.get_by_role("alert").filter(has_text="Reconnecting")).to_be_visible()
    backend.start()
    expect(alice.get_by_role("alert").filter(has_text="no longer exists")).to_be_visible(timeout=20_000)
