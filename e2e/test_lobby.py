from playwright.sync_api import expect

from conftest import BASE_URL, create_room, join_room


def test_two_players_share_a_lobby_and_start(new_player):
    host, guest = new_player(), new_player()
    code = create_room(host, "alice")
    join_room(guest, "bob", code)

    # Pushed to the host without a reload.
    expect(host.get_by_role("listitem")).to_have_count(2)
    expect(guest.get_by_role("listitem")).to_have_count(2)
    expect(guest.get_by_text("Waiting for host")).to_be_visible()

    host.get_by_role("button", name="Start Game").click()
    host.wait_for_url("**/game?roomCode=*")
    guest.wait_for_url("**/game?roomCode=*")
    assert host.errors == [] and guest.errors == []


def test_refresh_keeps_the_same_player(new_player):
    host = new_player()
    create_room(host, "alice")
    expect(host.get_by_role("listitem")).to_have_count(1)
    host.reload()
    expect(host.get_by_role("listitem")).to_have_count(1)
    expect(host.get_by_text("You")).to_be_visible()


def test_lobby_link_without_a_session_asks_for_a_name(new_player):
    host, visitor = new_player(), new_player()
    code = create_room(host, "alice")
    visitor.goto(f"{BASE_URL}/lobby/{code}")
    visitor.wait_for_url(f"**/?room={code}")
    expect(visitor.get_by_label("Room code")).to_have_value(code)
