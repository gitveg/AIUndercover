from flask import Blueprint, render_template, request
from routes.game_api import games
from game.roles import get_default_distribution

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    return render_template('lobby.html')


@main_bp.route('/rules')
def rules():
    return render_template('rules.html')


@main_bp.route('/lobby/<game_id>')
def lobby(game_id):
    pid = request.args.get('pid', '')
    engine = games.get(game_id)
    if not engine:
        return render_template('lobby.html', error="房间不存在")

    state = engine.get_state()
    player = state.players.get(pid)

    is_gm = player.is_gm if player else False

    players_list = []
    for p in state.players.values():
        if not p.is_gm:
            players_list.append(p.to_dict_public())

    player_count = len(players_list)
    default_roles = get_default_distribution(player_count) if player_count >= 3 else {"civilian": 0, "undercover": 0, "mr_white": 0}

    return render_template('lobby.html',
                           game_id=game_id,
                           my_id=pid,
                           is_gm=is_gm,
                           players=players_list,
                           player_count=player_count,
                           mode=state.mode.value,
                           default_roles=default_roles)


@main_bp.route('/game/<game_id>')
def game_page(game_id):
    pid = request.args.get('pid', '')
    engine = games.get(game_id)
    if not engine:
        return "游戏不存在", 404
    return render_template('game.html', game_id=game_id, my_id=pid)


@main_bp.route('/gm/<game_id>')
def gm_page(game_id):
    engine = games.get(game_id)
    if not engine:
        return "游戏不存在", 404
    return render_template('gm.html', game_id=game_id)


@main_bp.route('/results/<game_id>')
def results_page(game_id):
    import json
    pid = request.args.get('pid', '')
    engine = games.get(game_id)

    if engine:
        log_data = json.dumps(engine.get_state().serialize_log(), ensure_ascii=False)
    else:
        from pathlib import Path
        log_path = Path(__file__).parent.parent / "logs" / f"{game_id}.json"
        if log_path.exists():
            with open(log_path, "r", encoding="utf-8") as f:
                log_data = json.dumps(json.load(f), ensure_ascii=False)
        else:
            return "游戏记录不存在", 404

    return render_template('results.html', game_id=game_id, log_data=log_data)
