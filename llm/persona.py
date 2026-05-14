import json
import random
from pathlib import Path
from dataclasses import dataclass


@dataclass
class Persona:
    id: str
    name: str
    traits: str
    speaking_style: str
    strategy_bias: str


def load_personas() -> list[Persona]:
    path = Path(__file__).parent.parent / "data" / "personas.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [Persona(**p) for p in data]


_personas = None
_assignments: dict[str, Persona] = {}


def get_persona(player_id: str) -> Persona:
    global _personas
    if _personas is None:
        _personas = load_personas()

    if player_id not in _assignments:
        used = set(p.id for p in _assignments.values())
        available = [p for p in _personas if p.id not in used]
        if not available:
            available = _personas
        _assignments[player_id] = random.choice(available)

    return _assignments[player_id]


def reset_assignments():
    global _assignments
    _assignments = {}
