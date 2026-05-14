from enum import Enum
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


class GamePhase(Enum):
    LOBBY = "lobby"
    ROLE_ASSIGNMENT = "role_assignment"
    DESCRIPTION = "description"
    VOTE = "vote"
    ELIMINATION = "elimination"
    GAME_OVER = "game_over"


class GameMode(Enum):
    ALL_HUMAN = "all_human"
    MIXED = "mixed"
    ALL_LLM = "all_llm"


@dataclass
class ChatMessage:
    sender_id: str
    sender_name: str
    content: str
    message_type: str  # "public", "system", "description"
    timestamp: str = ""
    recipient_id: Optional[str] = None

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().strftime("%H:%M:%S")

    def to_dict(self):
        return {
            "sender_id": self.sender_id,
            "sender_name": self.sender_name,
            "content": self.content,
            "message_type": self.message_type,
            "timestamp": self.timestamp,
            "recipient_id": self.recipient_id,
        }


@dataclass
class Player:
    player_id: str
    name: str
    is_llm: bool = False
    is_alive: bool = True
    is_gm: bool = False
    role_type: str = ""  # civilian, undercover, mr_white
    faction: str = ""  # civilian_faction, undercover_faction, independent
    word: str = ""
    score: int = 0
    seat_number: int = 0
    llm_provider: str = "deepseek"

    def to_dict_public(self):
        return {
            "player_id": self.player_id,
            "name": self.name,
            "is_alive": self.is_alive,
            "is_llm": self.is_llm,
            "is_gm": self.is_gm,
            "score": self.score,
            "seat_number": self.seat_number,
            "llm_provider": self.llm_provider,
        }

    def to_dict_private(self):
        return {
            **self.to_dict_public(),
            "role_type": self.role_type,
            "faction": self.faction,
            "word": self.word,
        }


@dataclass
class GameState:
    game_id: str
    phase: GamePhase = GamePhase.LOBBY
    round_number: int = 0
    mode: GameMode = GameMode.ALL_HUMAN
    players: dict = field(default_factory=dict)
    chat_log: list = field(default_factory=list)
    current_speaker_id: str = ""
    speaker_order: list = field(default_factory=list)
    vote_record: dict = field(default_factory=dict)
    eliminated_players: list = field(default_factory=list)
    civilian_word: str = ""
    undercover_word: str = ""
    winner: str = ""
    round_descriptions: list = field(default_factory=list)
    role_override: dict = field(default_factory=dict)

    def get_alive_players(self) -> list:
        return [p for p in self.players.values() if p.is_alive]

    def get_alive_player_ids(self) -> list:
        return [pid for pid, p in self.players.items() if p.is_alive]

    def get_players_by_faction(self, faction: str) -> list:
        return [p for p in self.players.values() if p.faction == faction and p.is_alive]

    def get_public_view(self) -> dict:
        return {
            "game_id": self.game_id,
            "phase": self.phase.value,
            "round_number": self.round_number,
            "players": {pid: p.to_dict_public() for pid, p in self.players.items()},
            "alive_count": len(self.get_alive_players()),
            "eliminated_count": len(self.eliminated_players),
            "current_speaker_id": self.current_speaker_id,
            "speaker_order": self.speaker_order,
            "winner": self.winner,
        }

    def get_player_view(self, player_id: str) -> dict:
        view = self.get_public_view()
        if player_id in self.players:
            p = self.players[player_id]
            # Hide role/faction from player — only show word
            view["my_info"] = {
                "player_id": p.player_id,
                "name": p.name,
                "is_alive": p.is_alive,
                "is_llm": p.is_llm,
                "is_gm": p.is_gm,
                "score": p.score,
                "seat_number": p.seat_number,
                "word": p.word,
            }
        view["chat_log"] = [
            m.to_dict() for m in self.chat_log
            if m.message_type in ("public", "system", "description")
        ]
        return view

    def get_gm_view(self) -> dict:
        return {
            "game_id": self.game_id,
            "phase": self.phase.value,
            "round_number": self.round_number,
            "players": {pid: p.to_dict_private() for pid, p in self.players.items()},
            "civilian_word": self.civilian_word,
            "undercover_word": self.undercover_word,
            "chat_log": [m.to_dict() for m in self.chat_log],
            "vote_record": self.vote_record,
            "eliminated_players": self.eliminated_players,
            "winner": self.winner,
        }

    def serialize_log(self) -> dict:
        return {
            "game_id": self.game_id,
            "civilian_word": self.civilian_word,
            "undercover_word": self.undercover_word,
            "players": {
                pid: {**p.to_dict_private(), "final_score": p.score}
                for pid, p in self.players.items()
            },
            "rounds": self.round_number,
            "chat_log": [m.to_dict() for m in self.chat_log],
            "vote_record": self.vote_record,
            "eliminated_players": self.eliminated_players,
            "winner": self.winner,
        }
