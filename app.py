import os
import sys
from pathlib import Path
from dotenv import load_dotenv

env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)

from flask import Flask
from flask_socketio import SocketIO
from config import SECRET_KEY

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

from routes.main import main_bp
from routes.game_api import game_api, init_socketio

app.register_blueprint(main_bp)
app.register_blueprint(game_api)

from routes.socket_handlers import register_socket_handlers
register_socket_handlers(socketio)
init_socketio(socketio)

from routes.game_api import games
from llm.decision import trigger_all_llm_votes, trigger_description_with_watchdog
from routes.socket_handlers import emit_vote_required


@socketio.on('advance_phase_llm')
def handle_advance_with_llm(data):
    game_id = data.get('game_id', '')
    engine = games.get(game_id)
    if not engine:
        return

    state = engine.get_state()
    phase = state.phase.value

    if phase == 'description':
        trigger_description_with_watchdog(socketio, engine, game_id)

    elif phase == 'vote':
        emit_vote_required(socketio, engine, game_id)
        trigger_all_llm_votes(socketio, engine, game_id)


@socketio.on('game_started_llm')
def handle_game_started_llm(data):
    game_id = data.get('game_id', '')
    engine = games.get(game_id)
    if not engine:
        return

    engine.start_round()
    room = f"game_{game_id}"
    socketio.emit('phase_change', {"phase": "description"}, room=room)

    state = engine.get_state()
    for pid, p in state.players.items():
        if not p.is_gm:
            socketio.emit('state_update', state.get_player_view(pid),
                          room=f"player_{game_id}_{pid}")
    trigger_description_with_watchdog(socketio, engine, game_id)


if __name__ == '__main__':
    print("=" * 50)
    print("  谁是卧底")
    print("  访问 http://localhost:5000 开始游戏")
    print("=" * 50)
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
