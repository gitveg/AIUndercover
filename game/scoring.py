from game.state import GameState


def calculate_survival_bonus(state: GameState) -> dict[str, int]:
    bonuses = {}
    for p in state.players.values():
        if p.is_alive and p.faction == "civilian_faction":
            bonuses[p.player_id] = bonuses.get(p.player_id, 0) + 1
    return bonuses


def calculate_elimination_bonus(state: GameState, eliminated_id: str) -> dict[str, int]:
    bonuses = {}
    eliminated = state.players.get(eliminated_id)
    if not eliminated:
        return bonuses

    if eliminated.role_type == "undercover":
        for p in state.players.values():
            if p.is_alive and p.faction == "civilian_faction":
                bonuses[p.player_id] = bonuses.get(p.player_id, 0) + 3

    return bonuses


def calculate_game_end_bonus(state: GameState) -> dict[str, int]:
    bonuses = {}

    if state.winner == "civilian_faction":
        for p in state.players.values():
            if p.faction == "civilian_faction":
                bonuses[p.player_id] = bonuses.get(p.player_id, 0) + 5
    elif state.winner == "undercover_faction":
        for p in state.players.values():
            if p.faction == "undercover_faction":
                bonuses[p.player_id] = bonuses.get(p.player_id, 0) + 5
    elif state.winner == "independent":
        for p in state.players.values():
            if p.role_type == "mr_white" and p.is_alive:
                bonuses[p.player_id] = bonuses.get(p.player_id, 0) + 4

    return bonuses


def apply_scores(state: GameState, bonuses: dict[str, int]):
    for player_id, bonus in bonuses.items():
        if player_id in state.players:
            state.players[player_id].score += bonus
