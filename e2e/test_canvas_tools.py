import json

from playwright.sync_api import expect

from test_drawing import BLACK, WHITE, draw_line, expect_pixel, start_game


def sent_strokes(page):
    """Reconnect with a listener and collect the stroke messages this tab sends."""
    frames = []
    page.on(
        "websocket",
        lambda ws: "/ws/" in ws.url and ws.on("framesent", lambda data: frames.append(json.loads(data))),
    )
    page.reload()
    expect(page.get_by_test_id("board")).to_be_visible()
    return lambda: [f for f in frames if f.get("type") == "stroke"]


def test_eraser_and_brush_size_sync(new_player):
    (alice, bob), _ = start_game(new_player, "alice", "bob")
    alice.get_by_label("Brush size").fill("30")
    draw_line(alice, (100, 250), (700, 250))
    expect_pixel(bob, (400, 260), BLACK)  # 30px wide, so 10px off-centre is inked

    alice.get_by_role("button", name="Eraser").click()
    draw_line(alice, (400, 200), (400, 300))
    for page in (alice, bob):
        expect_pixel(page, (400, 250), WHITE)
        expect_pixel(page, (200, 250), BLACK)


def test_many_pointer_events_become_few_messages(new_player):
    (alice, bob), _ = start_game(new_player, "alice", "bob")
    strokes = sent_strokes(alice)

    box = alice.get_by_test_id("board").bounding_box()
    alice.mouse.move(box["x"] + 10, box["y"] + 10)
    alice.mouse.down()
    # 200 move events inside one frame.
    alice.evaluate(
        """([x, y]) => {
            const board = document.querySelector('[data-testid=board]');
            for (let i = 1; i <= 200; i++) {
                board.dispatchEvent(new PointerEvent('pointermove',
                    {bubbles: true, pointerId: 1, clientX: x + 10 + i, clientY: y + 10 + i / 2}));
            }
        }""",
        [box["x"], box["y"]],
    )
    alice.mouse.up()
    alice.wait_for_timeout(300)

    messages = strokes()
    assert sum(len(m["points"]) for m in messages) == 201  # nothing dropped
    assert len(messages) <= 3, f"{len(messages)} messages for 201 events"
    assert alice.errors == []
