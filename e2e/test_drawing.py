from playwright.sync_api import expect

from conftest import create_room, join_room

# Empty while the board is not on screen yet, so waits keep polling.
PIXEL = """([x, y]) => Array.from(
    document.querySelector('[data-testid=board]')?.getContext('2d').getImageData(x, y, 1, 1).data ?? []
).slice(0, 3)"""


def start_game(new_player, *names):
    pages = [new_player() for _ in names]
    code = create_room(pages[0], names[0])
    for page, name in zip(pages[1:], names[1:]):
        join_room(page, name, code)
    expect(pages[0].get_by_role("listitem")).to_have_count(len(names))
    pages[0].get_by_role("button", name="Start Game").click()
    for page in pages:
        page.wait_for_url("**/game?roomCode=*")
        expect(page.get_by_test_id("board")).to_be_visible()
    return pages, code


def draw_line(page, start, end):
    """Drag across the canvas, in board (800x500) coordinates."""
    box = page.get_by_test_id("board").bounding_box()

    def screen(point):
        return box["x"] + point[0] * box["width"] / 800, box["y"] + point[1] * box["height"] / 500

    page.mouse.move(*screen(start))
    page.mouse.down()
    page.mouse.move(*screen(end), steps=20)
    page.mouse.up()


def expect_pixel(page, point, colour):
    page.wait_for_function(
        f"([p, c]) => String(({PIXEL})(p)) === String(c)", arg=[list(point), list(colour)], timeout=5000
    )


RED, BLACK, WHITE = (255, 0, 0), (0, 0, 0), (255, 255, 255)


def test_drawing_appears_on_every_client_and_stays_in_sync(new_player):
    (alice, bob, carol), _ = start_game(new_player, "alice", "bob", "carol")

    draw_line(alice, (100, 100), (400, 100))
    for page in (alice, bob, carol):
        expect_pixel(page, (250, 100), BLACK)

    alice.locator('button[style*="rgb(255, 0, 0)"]').click()
    draw_line(alice, (100, 300), (400, 300))
    for page in (alice, bob, carol):
        expect_pixel(page, (250, 300), RED)

    # Undo and clear reach everyone too.
    alice.get_by_role("button", name="Undo").click()
    for page in (alice, bob, carol):
        expect_pixel(page, (250, 300), WHITE)
        expect_pixel(page, (250, 100), BLACK)
    alice.get_by_role("button", name="Clear").click()
    for page in (alice, bob, carol):
        expect_pixel(page, (250, 100), WHITE)
    assert alice.errors == bob.errors == carol.errors == []


def test_refresh_restores_the_canvas(new_player):
    (alice, bob), _ = start_game(new_player, "alice", "bob")
    draw_line(alice, (100, 200), (600, 200))
    expect_pixel(bob, (350, 200), BLACK)
    bob.reload()
    expect_pixel(bob, (350, 200), BLACK)
