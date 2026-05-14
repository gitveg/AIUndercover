import threading
import time
import random
from game.state import GameState, Player, ChatMessage
from llm.client import chat, chat_json
from llm.persona import get_persona
from llm.prompt_builder import build_system_prompt, build_description_prompt, build_vote_prompt
from llm.memory import ConversationMemory

_memory = ConversationMemory()

_desc_generation: dict[str, int] = {}
_llm_lock = threading.Lock()
_active_speakers: dict[str, float] = {}  # player_id -> start_timestamp
_active_lock = threading.Lock()
_ACTIVE_TIMEOUT = 90  # seconds before allowing retry


def trigger_llm_action(socketio, engine, game_id: str, player_id: str, phase: str):
    state = engine.get_state()
    player = state.players.get(player_id)

    if not player or not player.is_llm or not player.is_alive:
        return

    def _run():
        try:
            if phase == 'description':
                time.sleep(0.5)
                _do_description(socketio, engine, game_id, player_id)
            elif phase == 'vote':
                time.sleep(random.uniform(0.5, 2.0))
                _do_vote(socketio, engine, game_id, player_id)
        except Exception as e:
            print(f"LLM action error for {player_id}: {e}")

    t = threading.Thread(target=_run, daemon=True)
    t.start()


def _get_system_prompt(player: Player) -> str:
    persona = get_persona(player.player_id)
    return build_system_prompt(persona, player)


def _get_history(state: GameState) -> str:
    return _memory.build_history(state.chat_log, state.round_number)


def _do_description(socketio, engine, game_id, player_id):
    state = engine.get_state()
    player = state.players.get(player_id)
    if not player or not player.is_alive:
        print(f"[LLM] {player_id} not alive or not found, skipping description")
        return

    if state.current_speaker_id and state.current_speaker_id != player_id:
        print(f"[LLM] Not {player_id}'s turn (current: {state.current_speaker_id}), skipping")
        return

    with _active_lock:
        now = time.time()
        if player_id in _active_speakers:
            elapsed = now - _active_speakers[player_id]
            if elapsed < _ACTIVE_TIMEOUT:
                print(f"[LLM] {player.name} already being processed ({elapsed:.0f}s), skipping")
                return
            print(f"[LLM] {player.name} stuck for {elapsed:.0f}s, clearing and retrying")
        _active_speakers[player_id] = now

    try:
        _do_description_inner(socketio, engine, game_id, player_id)
    finally:
        with _active_lock:
            _active_speakers.pop(player_id, None)


def _do_description_inner(socketio, engine, game_id, player_id):
    state = engine.get_state()
    player = state.players.get(player_id)
    if not player or not player.is_alive:
        return

    print(f"[LLM] {player.name} ({player_id}) generating description...")
    system_prompt = _get_system_prompt(player)
    view = state.get_player_view(player_id)
    view["_system_prompt"] = system_prompt
    history = _get_history(state)

    messages = build_description_prompt(view, history)

    submitted = False
    fresh = engine.get_state()
    if fresh.current_speaker_id != player_id:
        print(f"[LLM] {player.name} lost turn before generating, aborting")
        return

    try:
        acquired = _llm_lock.acquire(timeout=70)
        if not acquired:
            print(f"[LLM] {player.name} lock timeout, using fallback")
            raw = None
        else:
            try:
                raw = chat(messages, temperature=0.8, provider=player.llm_provider)
            finally:
                _llm_lock.release()
        if raw and raw.strip():
            raw = raw.strip().strip('"').strip("'")[:100]
            if raw:
                if player.word and player.word in raw:
                    print(f"[LLM] {player.name} word leaked, stripping")
                    raw = raw.replace(player.word, "***")

                result = engine.submit_description(player_id, raw)
                if result.get('success'):
                    print(f"[LLM] {player.name} description: {raw}")
                    submitted = True
                else:
                    print(f"[LLM] {player.name} rejected: {result.get('error')}")
        else:
            print(f"[LLM] {player.name} got empty response")
    except Exception as e:
        print(f"[LLM] {player.name} API error: {e}")

    if not submitted:
        fresh_state = engine.get_state()
        if fresh_state.current_speaker_id != player_id:
            print(f"[LLM] {player.name} fallback skipped - no longer current speaker")
            return
        fallback = "这个东西在日常生活中很常见。"
        result = engine.submit_description(player_id, fallback)
        print(f"[LLM] {player.name} using fallback -> {result.get('success', result.get('error'))}")

    state = engine.get_state()
    room = f"game_{game_id}"
    if state.chat_log:
        socketio.emit('chat_message', state.chat_log[-1].to_dict(), room=room)
    for pid, p in state.players.items():
        if not p.is_gm:
            socketio.emit('state_update', state.get_player_view(pid),
                          room=f"player_{game_id}_{pid}")
    socketio.emit('gm_state_update', state.get_gm_view(), room=f"gm_{game_id}")

    if not state.current_speaker_id:
        # All done - advance to vote
        engine.advance_to_vote()
        socketio.emit('phase_change', {"phase": "vote"}, room=room)
        from routes.socket_handlers import emit_vote_required
        emit_vote_required(socketio, engine, game_id)
        trigger_all_llm_votes(socketio, engine, game_id)
    else:
        next_id = state.current_speaker_id
        np = state.players.get(next_id)
        print(f"[LLM] Next speaker: {np.name if np else next_id}")
        if np and np.is_llm:
            trigger_description_with_watchdog(socketio, engine, game_id)


def _do_vote(socketio, engine, game_id, player_id):
    state = engine.get_state()
    player = state.players.get(player_id)
    if not player or not player.is_alive:
        return
    if state.phase.value != 'vote':
        return

    system_prompt = _get_system_prompt(player)
    view = state.get_player_view(player_id)
    view["_system_prompt"] = system_prompt
    history = _get_history(state)

    candidates = [
        {"player_id": pid, "name": p.name}
        for pid, p in state.players.items()
        if p.is_alive and pid != player_id and not p.is_gm
    ]

    messages = build_vote_prompt(view, history, candidates)
    target_id = None
    try:
        result = chat_json(messages, temperature=0.6, provider=player.llm_provider)
        raw_target = result.get("vote", "")
        if raw_target in [c["player_id"] for c in candidates]:
            target_id = raw_target
        else:
            print(f"[LLM] {player.name} invalid vote '{raw_target}', picking random")
    except Exception as e:
        print(f"[LLM] {player.name} vote API error: {e}")

    if not target_id:
        target_id = random.choice(candidates)["player_id"]

    print(f"[LLM] {player.name} voting for {state.players.get(target_id, target_id).name if target_id in state.players else target_id}")

    vote_result = engine.submit_vote(player_id, target_id)
    if vote_result.get('success'):
        updated_state = engine.get_state()
        room = f"game_{game_id}"

        for msg in updated_state.chat_log[-3:]:
            socketio.emit('chat_message', msg.to_dict(), room=room)

        if vote_result.get('all_voted', False) is not False or vote_result.get('game_over'):
            socketio.emit('vote_result', {
                "vote_detail": vote_result.get('vote_detail', []),
                "eliminated_name": vote_result.get('eliminated_name', ''),
                "eliminated_role": vote_result.get('eliminated_role', ''),
                "game_over": vote_result.get('game_over', False),
            }, room=room)

        if vote_result.get('game_over'):
            socketio.emit('phase_change', {"phase": "game_over"}, room=room)
            socketio.emit('game_over', {"winner": vote_result['winner']}, room=room)
        elif vote_result.get('all_voted', False) is not False:
            socketio.emit('phase_change', {"phase": "elimination"}, room=room)
            for pid, p in updated_state.players.items():
                if not p.is_gm:
                    socketio.emit('state_update', updated_state.get_player_view(pid),
                                  room=f"player_{game_id}_{pid}")

        socketio.emit('gm_state_update', engine.get_state().get_gm_view(), room=f"gm_{game_id}")


def trigger_all_llm_votes(socketio, engine, game_id):
    state = engine.get_state()
    for pid, player in state.players.items():
        if player.is_llm and player.is_alive and pid not in state.vote_record and not player.is_gm:
            trigger_llm_action(socketio, engine, game_id, pid, 'vote')


def trigger_description_with_watchdog(socketio, engine, game_id):
    state = engine.get_state()
    speaker_id = state.current_speaker_id
    if not speaker_id:
        return

    player = state.players.get(speaker_id)
    if not player:
        return

    print(f"[LLM] Triggering description for {player.name} (is_llm={player.is_llm})")

    if player.is_llm:
        gen = _desc_generation.get(game_id, 0) + 1
        _desc_generation[game_id] = gen
        trigger_llm_action(socketio, engine, game_id, speaker_id, 'description')
        _start_description_watchdog(socketio, engine, game_id, speaker_id, gen)


def _start_description_watchdog(socketio, engine, game_id, expected_speaker, gen):
    def _watch():
        time.sleep(25)
        if _desc_generation.get(game_id, 0) != gen:
            return
        state = engine.get_state()
        if state.phase.value == 'description' and state.current_speaker_id == expected_speaker:
            player = state.players.get(expected_speaker)
            name = player.name if player else expected_speaker
            print(f"[Watchdog] {name} hasn't spoken in 25s, retrying...")
            if player and player.is_llm:
                trigger_llm_action(socketio, engine, game_id, expected_speaker, 'description')
                new_gen = _desc_generation.get(game_id, 0) + 1
                _desc_generation[game_id] = new_gen
                _start_description_watchdog(socketio, engine, game_id, expected_speaker, new_gen)

    t = threading.Thread(target=_watch, daemon=True)
    t.start()


def _broadcast_phase_change(socketio, engine, game_id, phase_name):
    state = engine.get_state()
    room = f"game_{game_id}"
    socketio.emit('phase_change', {"phase": phase_name}, room=room)
    socketio.emit('gm_state_update', state.get_gm_view(), room=f"gm_{game_id}")
    for pid in state.players:
        if not state.players[pid].is_gm:
            socketio.emit('state_update', state.get_player_view(pid),
                          room=f"player_{game_id}_{pid}")
