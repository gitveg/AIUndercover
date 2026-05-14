import uuid
from flask import Blueprint, request, jsonify
from game.engine import GameEngine
from game.state import GameMode
from game.roles import get_default_distribution

game_api = Blueprint('game_api', __name__)

games: dict[str, GameEngine] = {}
socketio_instance = None


def init_socketio(sio):
    global socketio_instance
    socketio_instance = sio


AI_NAMES = ["小明", "小红", "小刚", "小美", "小李", "小王", "小张", "小陈"]


def _get_next_ai_name(engine: GameEngine) -> str:
    used = {p.name for p in engine.get_state().players.values()}
    for name in AI_NAMES:
        if name not in used:
            return name
    return f"AI-{len(engine.get_state().players) + 1}"


@game_api.route('/api/create', methods=['POST'])
def create_game():
    data = request.json
    name = data.get('name', '').strip()
    if not name:
        return jsonify({"success": False, "error": "请输入名字"})

    game_id = uuid.uuid4().hex[:6].upper()
    player_id = f"p_{uuid.uuid4().hex[:8]}"

    engine = GameEngine(game_id)
    player = engine.add_player(player_id, name)
    player.is_gm = True
    games[game_id] = engine

    return jsonify({"success": True, "game_id": game_id, "player_id": player_id})


@game_api.route('/api/join', methods=['POST'])
def join_game():
    data = request.json
    name = data.get('name', '').strip()
    game_id = data.get('game_id', '').strip().upper()

    if not name:
        return jsonify({"success": False, "error": "请输入名字"})
    if game_id not in games:
        return jsonify({"success": False, "error": "房间不存在"})

    engine = games[game_id]
    player_id = f"p_{uuid.uuid4().hex[:8]}"
    engine.add_player(player_id, name)

    if socketio_instance:
        socketio_instance.emit('lobby_update', {}, room=f"game_{game_id}")

    return jsonify({"success": True, "game_id": game_id, "player_id": player_id})


@game_api.route('/api/add_ai', methods=['POST'])
def add_ai_player():
    data = request.json
    game_id = data.get('game_id', '')
    provider = data.get('provider', 'deepseek')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    if engine.get_state().phase.value != 'lobby':
        return jsonify({"success": False, "error": "游戏已开始，不能添加玩家"})

    name = _get_next_ai_name(engine)
    player_id = f"ai_{uuid.uuid4().hex[:8]}"
    player = engine.add_player(player_id, name, is_llm=True, llm_provider=provider)

    if socketio_instance:
        socketio_instance.emit('lobby_update', {}, room=f"game_{game_id}")

    return jsonify({"success": True, "player_id": player_id, "name": name})


@game_api.route('/api/remove_ai', methods=['POST'])
def remove_ai_player():
    data = request.json
    game_id = data.get('game_id', '')
    player_id = data.get('player_id', '')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    result = engine.remove_player(player_id)
    if result.get('success') and socketio_instance:
        socketio_instance.emit('lobby_update', {}, room=f"game_{game_id}")

    return jsonify(result)


@game_api.route('/api/mode', methods=['POST'])
def set_mode():
    data = request.json
    game_id = data.get('game_id', '')
    mode = data.get('mode', 'all_human')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    engine.get_state().mode = GameMode(mode)
    return jsonify({"success": True})


@game_api.route('/api/start', methods=['POST'])
def start_game():
    data = request.json
    game_id = data.get('game_id', '')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    result = engine.start_game()
    return jsonify(result)


@game_api.route('/api/set_roles', methods=['POST'])
def set_roles():
    data = request.json
    game_id = data.get('game_id', '')
    roles = data.get('roles', {})
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    engine.get_state().role_override = roles
    return jsonify({"success": True})


@game_api.route('/api/set_llm', methods=['POST'])
def set_llm_players():
    data = request.json
    game_id = data.get('game_id', '')
    llm_ids = data.get('llm_player_ids', [])
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    engine.set_llm_players(llm_ids)
    return jsonify({"success": True})


@game_api.route('/api/set_llm_provider', methods=['POST'])
def set_llm_provider():
    data = request.json
    game_id = data.get('game_id', '')
    player_id = data.get('player_id', '')
    provider = data.get('provider', 'deepseek')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    if provider not in ('deepseek', 'kimi'):
        return jsonify({"success": False, "error": "不支持的LLM提供者"})

    player = engine.get_state().players.get(player_id)
    if not player:
        return jsonify({"success": False, "error": "玩家不存在"})

    player.llm_provider = provider
    return jsonify({"success": True, "provider": provider})


@game_api.route('/api/gm_action', methods=['POST'])
def gm_action():
    data = request.json
    game_id = data.get('game_id', '')
    action = data.get('action', '')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    state = engine.get_state()

    if action == 'start_game':
        result = engine.start_game()
        if result.get('success') and socketio_instance:
            room = f"game_{game_id}"
            new_state = engine.get_state()
            socketio_instance.emit('phase_change', {"phase": "role_assignment"}, room=room)
            socketio_instance.emit('gm_state_update', new_state.get_gm_view(), room=f"gm_{game_id}")
            socketio_instance.emit('game_started', {}, room=room)
        return jsonify(result)

    elif action == 'start_round':
        result = engine.start_round()
        if result.get('success') and socketio_instance:
            room = f"game_{game_id}"
            new_state = engine.get_state()
            socketio_instance.emit('phase_change', {"phase": result.get('phase', new_state.phase.value)}, room=room)
            for pid in new_state.players:
                if not new_state.players[pid].is_gm:
                    socketio_instance.emit('state_update', new_state.get_player_view(pid),
                                          room=f"player_{game_id}_{pid}")
            socketio_instance.emit('gm_state_update', new_state.get_gm_view(), room=f"gm_{game_id}")
        return jsonify(result)

    elif action == 'advance':
        result = engine.force_advance_phase()
        if result.get('success') and socketio_instance:
            new_state = engine.get_state()
            room = f"game_{game_id}"
            socketio_instance.emit('phase_change', {"phase": new_state.phase.value}, room=room)
            for pid in new_state.players:
                if not new_state.players[pid].is_gm:
                    socketio_instance.emit('state_update', new_state.get_player_view(pid),
                                          room=f"player_{game_id}_{pid}")
            socketio_instance.emit('gm_state_update', new_state.get_gm_view(), room=f"gm_{game_id}")

            from llm.decision import trigger_description_with_watchdog, trigger_all_llm_votes
            from routes.socket_handlers import emit_vote_required
            phase_val = new_state.phase.value
            if phase_val == 'description':
                trigger_description_with_watchdog(socketio_instance, engine, game_id)
            elif phase_val == 'vote':
                emit_vote_required(socketio_instance, engine, game_id)
                trigger_all_llm_votes(socketio_instance, engine, game_id)
        return jsonify(result)

    elif action == 'end_game':
        from game.state import GamePhase
        state.phase = GamePhase.GAME_OVER
        state.winner = "gm_decided"
        engine._save_log()
        if socketio_instance:
            room = f"game_{game_id}"
            socketio_instance.emit('phase_change', {"phase": "game_over"}, room=room)
            socketio_instance.emit('game_over', {"winner": state.winner}, room=room)
            for pid in state.players:
                if not state.players[pid].is_gm:
                    socketio_instance.emit('state_update', state.get_player_view(pid),
                                          room=f"player_{game_id}_{pid}")
        return jsonify({"success": True, "winner": state.winner})

    return jsonify({"success": False, "error": "未知操作"})


@game_api.route('/api/guess', methods=['POST'])
def mr_white_guess():
    data = request.json
    game_id = data.get('game_id', '')
    player_id = data.get('player_id', '')
    guess = data.get('guess', '')
    engine = games.get(game_id)

    if not engine:
        return jsonify({"success": False, "error": "游戏不存在"})

    result = engine.mr_white_guess(player_id, guess)
    return jsonify(result)
