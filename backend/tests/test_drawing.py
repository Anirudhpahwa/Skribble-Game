from conftest import auth, create_room, join_room, receive_until, start_game


def stroke(stroke_id="s1", points=([10, 10], [20, 30]), color="#ff0000", size=4):
    return {"type": "stroke", "id": stroke_id, "color": color, "size": size, "points": list(points)}


def test_strokes_reach_every_other_client(client):
    host = create_room(client)
    code = host["roomCode"]
    guests = [join_room(client, code, name) for name in ("bob", "carol")]

    with client.websocket_connect(f"/ws/{code}") as a, client.websocket_connect(
        f"/ws/{code}"
    ) as b, client.websocket_connect(f"/ws/{code}") as c:
        for socket, session in zip((a, b, c), [host, *guests]):
            auth(socket, session)
            receive_until(socket, "canvas")
        start_game(client, host)
        for socket in (a, b, c):
            receive_until(socket, "state", lambda m: m["room"]["status"] == "playing")

        # Only the drawer (the host takes the first turn) can draw.
        b.send_json(stroke("intruder"))
        b.send_json({"type": "clear"})
        a.send_json(stroke())
        for socket in (b, c):
            assert receive_until(socket, "stroke") == stroke()

        a.send_json({"type": "undo"})
        for socket in (a, b, c):
            assert receive_until(socket, "undo")["id"] == "s1"


def test_late_joiner_receives_the_whole_drawing(client):
    host = create_room(client)
    code = host["roomCode"]
    late = join_room(client, code)  # in the room, but not connected yet
    with client.websocket_connect(f"/ws/{code}") as a:
        auth(a, host)
        receive_until(a, "canvas")
        start_game(client, host)
        receive_until(a, "state", lambda m: m["room"]["status"] == "playing")
        a.send_json(stroke(points=[[1, 1], [2, 2]]))
        a.send_json(stroke(points=[[3, 3]]))  # same stroke, next batch
        a.send_json(stroke("s2"))
        a.send_json({"type": "undo"})
        receive_until(a, "undo")

        with client.websocket_connect(f"/ws/{code}") as b:
            auth(b, late)
            canvas = receive_until(b, "canvas")
    assert [s["id"] for s in canvas["strokes"]] == ["s1"]
    assert canvas["strokes"][0]["points"] == [[1, 1], [2, 2], [3, 3]]


def test_malformed_drawing_messages_are_ignored(client):
    host = create_room(client)
    join_room(client, host["roomCode"])
    with client.websocket_connect(f"/ws/{host['roomCode']}") as a:
        auth(a, host)
        receive_until(a, "canvas")
        start_game(client, host)
        receive_until(a, "state", lambda m: m["room"]["status"] == "playing")
        for bad in (
            stroke(color="red"),
            stroke(size=999),
            stroke(points=[]),
            stroke(points=[["x", 1]]),
            {"type": "stroke"},
        ):
            a.send_json(bad)
        a.send_text("not json")
        a.send_json([1, 2])
        a.send_json(stroke("ok", points=[[-50, 9999]]))
        a.send_json({"type": "clear"})  # round trip: everything above was handled
        receive_until(a, "clear")
        a.send_json(stroke("after"))
        a.send_json({"type": "undo"})
        assert receive_until(a, "undo")["id"] == "after"
