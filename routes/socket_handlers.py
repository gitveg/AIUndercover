from flask_socketio import emit, join_room
from routes.game_api import games


def register_socket_handlers(socketio):
    @socketio.on('connect')
    def handle_connect():
        pass

    @socketio.on('join_game')
    def handle_join_game(data):
        game_id = data.get('game_id', '')
        player_id = data.get('player_id', '')
        room = f"game_{game_id}"
        join_room(room)

        if player_id == 'gm':
            join_room(f"gm_{game_id}")
        else:
            join_room(f"player_{game_id}_{player_id}")

    @socketio.on('request_state')
    def handle_request_state(data):
        game_id = data.get('game_id', '')
        player_id = data.get('player_id', '')
        engine = games.get(game_id)

        if not engine:
            return

        state = engine.get_state()
        view = state.get_player_view(player_id)
        emit('state_update', view)

    @socketio.on('request_gm_state')
    def handle_request_gm_state(data):
        game_id = data.get('game_id', '')
        engine = games.get(game_id)

        if not engine:
            return

        state = engine.get_state()
        view = state.get_gm_view()
        emit('gm_state_update', view)

    @socketio.on('submit_description')
    def handle_description(data):
        game_id = data.get('game_id', '')
        player_id = data.get('player_id', '')
        text = data.get('text', '')
        engine = games.get(game_id)

        if not engine:
            return

        result = engine.submit_description(player_id, text)
        room = f"game_{game_id}"

        if not result.get('success'):
            socketio.emit('description_error', {"error": result.get('error', '描述失败')},
                          room=f"player_{game_id}_{player_id}")
            return

        if result.get('success'):
            state = engine.get_state()
            msg = state.chat_log[-1]
            socketio.emit('chat_message', msg.to_dict(), room=room)

            for pid, p in state.players.items():
                if not p.is_gm:
                    socketio.emit('state_update', state.get_player_view(pid),
                                  room=f"player_{game_id}_{pid}")

            if result.get('all_done'):
                # Description done -> vote
                engine.advance_to_vote()
                socketio.emit('phase_change', {"phase": "vote"}, room=room)
                emit_vote_required(socketio, engine, game_id)
                from llm.decision import trigger_all_llm_votes
                trigger_all_llm_votes(socketio, engine, game_id)
            else:
                from llm.decision import trigger_description_with_watchdog
                trigger_description_with_watchdog(socketio, engine, game_id)

    @socketio.on('submit_vote')
    def handle_vote(data):
        game_id = data.get('game_id', '')
        player_id = data.get('player_id', '')
        target_id = data.get('target_id', '')
        engine = games.get(game_id)

        if not engine:
            return

        result = engine.submit_vote(player_id, target_id)
        room = f"game_{game_id}"

        if result.get('success'):
            state = engine.get_state()
            for msg in state.chat_log[-3:]:
                socketio.emit('chat_message', msg.to_dict(), room=room)

            if result.get('game_over'):
                # Send vote result detail before game over
                socketio.emit('vote_result', {
                    "vote_detail": result.get('vote_detail', []),
                    "eliminated_name": result.get('eliminated_name', ''),
                    "eliminated_role": result.get('eliminated_role', ''),
                    "game_over": True,
                }, room=room)
                socketio.emit('phase_change', {"phase": "game_over"}, room=room)
                socketio.emit('game_over', {"winner": result['winner']}, room=room)
                socketio.emit('gm_state_update', state.get_gm_view(), room=f"gm_{game_id}")
            elif result.get('all_voted', False) is False:
                socketio.emit('state_update', state.get_player_view(player_id),
                              room=f"player_{game_id}_{player_id}")
            else:
                # All voted, show vote result then elimination
                socketio.emit('vote_result', {
                    "vote_detail": result.get('vote_detail', []),
                    "eliminated_name": result.get('eliminated_name', ''),
                    "eliminated_role": result.get('eliminated_role', ''),
                    "game_over": False,
                }, room=room)
                socketio.emit('phase_change', {"phase": "elimination"}, room=room)
                for pid, p in state.players.items():
                    if not p.is_gm:
                        socketio.emit('state_update', state.get_player_view(pid),
                                      room=f"player_{game_id}_{pid}")
                socketio.emit('gm_state_update', state.get_gm_view(), room=f"gm_{game_id}")


def emit_vote_required(socketio, engine, game_id):
    state = engine.get_state()

    for voter_pid, voter in state.players.items():
        if not voter.is_alive or voter.is_gm:
            continue
        already_voted = voter_pid in state.vote_record
        candidates = []
        for pid, p in state.players.items():
            if p.is_alive and pid != voter_pid and not p.is_gm:
                candidates.append({"player_id": pid, "name": p.name})
        socketio.emit('vote_required', {
            "candidates": candidates,
            "already_voted": already_voted,
        }, room=f"player_{game_id}_{voter_pid}")
