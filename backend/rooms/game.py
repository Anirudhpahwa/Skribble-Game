"""Turn, timer and scoring rules. No I/O here: the caller passes the time in."""
import os
import random
from typing import List, Optional

from rooms.words import WORDS

TOTAL_ROUNDS = int(os.getenv("TOTAL_ROUNDS", "3"))
TURN_SECONDS = float(os.getenv("TURN_SECONDS", "60"))
REVEAL_SECONDS = float(os.getenv("REVEAL_SECONDS", "5"))
MIN_PLAYERS = 2


class Game:
    def __init__(self):
        self.round = 1
        self.turn = 0  # increases every turn; lets stale timers recognise themselves
        self.phase = "drawing"  # drawing, reveal
        self.drawer_id: Optional[str] = None
        self.word = ""
        self.deadline = 0.0
        self.guessed: List[str] = []
        self.drawn: List[str] = []  # who has drawn this round
        self.used_words: List[str] = []

    def next_turn(self, players, now: float) -> bool:
        """Set up the next drawer. False once every round has been played."""
        waiting = [p for p in players if p.id not in self.drawn]
        # Skip people who are away, unless nobody at all is connected.
        if any(p.connected for p in players):
            waiting = [p for p in waiting if p.connected]
        if not waiting:
            if self.round >= TOTAL_ROUNDS:
                return False
            self.round += 1
            self.drawn = []
            return self.next_turn(players, now)

        self.drawer_id = waiting[0].id
        self.drawn.append(self.drawer_id)
        fresh = [w for w in WORDS if w not in self.used_words] or WORDS
        self.word = random.choice(fresh)
        self.used_words.append(self.word)
        self.guessed = []
        self.turn += 1
        self.phase = "drawing"
        self.deadline = now + TURN_SECONDS
        return True

    def reveal(self, now: float) -> None:
        self.phase = "reveal"
        self.deadline = now + REVEAL_SECONDS

    def knows_word(self, player_id: str) -> bool:
        return player_id == self.drawer_id or player_id in self.guessed

    def can_draw(self, player_id: str) -> bool:
        return self.phase == "drawing" and player_id == self.drawer_id

    def guess(self, players, player, text: str, now: float) -> bool:
        """Score a correct guess. Faster guesses are worth more."""
        if self.phase != "drawing" or self.knows_word(player.id):
            return False
        if " ".join(text.split()).casefold() != self.word.casefold():
            return False
        remaining = max(0.0, self.deadline - now) / TURN_SECONDS
        player.score += 50 + round(100 * min(remaining, 1.0))
        drawer = next((p for p in players if p.id == self.drawer_id), None)
        if drawer:
            drawer.score += 25
        self.guessed.append(player.id)
        return True

    def everyone_guessed(self, players) -> bool:
        guessers = [p for p in players if p.id != self.drawer_id and p.connected]
        return bool(guessers) and all(p.id in self.guessed for p in guessers)

    def to_public(self, viewer_id: Optional[str], now: float) -> dict:
        visible = self.phase == "reveal" or (viewer_id is not None and self.knows_word(viewer_id))
        return {
            "round": self.round,
            "totalRounds": TOTAL_ROUNDS,
            "turn": self.turn,
            "phase": self.phase,
            "drawerId": self.drawer_id,
            # The word itself is only sent to people allowed to see it.
            "word": self.word if visible else None,
            "hint": " ".join("_" if c.isalpha() else c for c in self.word),
            "guessed": self.guessed,
            "secondsLeft": round(max(0.0, self.deadline - now), 1),
        }
