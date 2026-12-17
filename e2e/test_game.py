import re

from playwright.sync_api import expect

from test_drawing import BLACK, WHITE, draw_line, expect_pixel, start_game


def say(page, text):
    page.get_by_label("Message").fill(text)
    page.get_by_label("Message").press("Enter")


def test_a_full_game(new_player):
    (alice, bob), _ = start_game(new_player, "alice", "bob")

    for drawer, guesser, guesser_name in ((alice, bob, "bob"), (bob, alice, "alice")):
        expect(drawer.get_by_role("button", name="Undo")).to_be_visible(timeout=10_000)
        expect(guesser.get_by_role("button", name="Undo")).to_have_count(0)
        word = drawer.get_by_test_id("word").inner_text()
        expect(guesser.get_by_test_id("word")).to_have_text(re.compile(r"^[_ ]+$"))

        # Guessers cannot draw; the drawer can.
        draw_line(guesser, (100, 400), (600, 400))
        draw_line(drawer, (100, 100), (600, 100))
        expect_pixel(guesser, (300, 100), BLACK)
        expect_pixel(drawer, (300, 400), WHITE)

        say(guesser, "not it")
        expect(drawer.get_by_test_id("messages")).to_contain_text("not it")
        say(guesser, word)
        expect(drawer.get_by_test_id("messages")).to_contain_text(f"{guesser_name} guessed the word!")
        expect(drawer.get_by_test_id("messages")).to_contain_text(f"The word was {word}.")

    for page in (alice, bob):
        expect(page.get_by_test_id("scoreboard")).to_be_visible(timeout=10_000)
    assert int(alice.get_by_test_id("score-bob").inner_text()) > 0

    alice.get_by_role("button", name="Play again").click()
    for page in (alice, bob):
        expect(page.get_by_test_id("score-bob")).to_have_text("0")
        expect(page.get_by_test_id("word")).to_be_visible()
    assert alice.errors == bob.errors == []
