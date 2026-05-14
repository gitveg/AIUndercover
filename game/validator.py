from game.state import GameState, GamePhase


def validate_description(state: GameState, player_id: str, text: str) -> tuple[bool, str]:
    if state.phase != GamePhase.DESCRIPTION:
        return False, "当前不是描述阶段"

    player = state.players.get(player_id)
    if not player or not player.is_alive:
        return False, "玩家不存在或已淘汰"

    if state.current_speaker_id != player_id:
        if state.current_speaker_id:
            return False, "还没轮到你发言"
        else:
            return False, "本轮发言已结束"

    if not text or len(text.strip()) == 0:
        return False, "描述不能为空"

    if len(text) > 100:
        return False, "描述不能超过100个字符"

    if player.word and player.word in text:
        return False, "描述中不能包含你的词语"

    return True, ""


def validate_vote(state: GameState, voter_id: str, target_id: str) -> tuple[bool, str]:
    if state.phase != GamePhase.VOTE:
        return False, "当前不是投票阶段"

    voter = state.players.get(voter_id)
    if not voter or not voter.is_alive:
        return False, "投票者不存在或已淘汰"

    if voter_id in state.vote_record:
        return False, "你已经投过票了"

    target = state.players.get(target_id)
    if not target or not target.is_alive:
        return False, "目标玩家不存在或已淘汰"

    if target_id == voter_id:
        return False, "不能投票给自己"

    return True, ""
