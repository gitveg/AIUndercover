"""End-to-end test: 5 AI players, simple mode, full game via real server."""
import requests
import time
import json
import sys
import threading

BASE = "http://localhost:5000"

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

# 1. Create game
log("Creating game...")
r = requests.post(f"{BASE}/api/create", json={"name": "TestGM"}).json()
assert r["success"], f"Create failed: {r}"
game_id = r["game_id"]
gm_pid = r["player_id"]
log(f"Game: {game_id}")

# 2. Set simple mode
r = requests.post(f"{BASE}/api/set_simple_mode", json={"game_id": game_id, "simple": True}).json()
assert r["success"]
log("Simple mode: ON")

# 3. Add 5 AI players
ai_players = []
for i in range(5):
    r = requests.post(f"{BASE}/api/add_ai", json={"game_id": game_id}).json()
    assert r["success"], f"Add AI failed: {r}"
    ai_players.append({"id": r["player_id"], "name": r["name"]})
    log(f"AI {i+1}: {r['name']}")

# 4. Start game
r = requests.post(f"{BASE}/api/start", json={"game_id": game_id}).json()
assert r["success"], f"Start failed: {r}"
log("Game started!")

# Trigger the game started event (normally sent from lobby JS)
import socketio as sio_lib
sio = sio_lib.SimpleClient()
sio.connect(BASE)
time.sleep(1)
sio.emit('join_game', {"game_id": game_id, "player_id": "gm"})
time.sleep(0.5)

# Collect events
events = []
lock = threading.Lock()

@sio.client.on('chat_message')
def on_chat(data):
    sender = data.get("sender_name", "?")
    content = data.get("content", "")[:100]
    msg_type = data.get("message_type", "public")
    with lock:
        events.append({"type": "chat", "sender": sender, "content": content, "msg_type": msg_type})
    log(f"  CHAT [{msg_type}] {sender}: {content}")

@sio.client.on('phase_change')
def on_phase(data):
    phase = data.get("phase", "?")
    with lock:
        events.append({"type": "phase", "phase": phase})
    log(f"  PHASE -> {phase}")

@sio.client.on('game_over')
def on_gameover(data):
    winner = data.get("winner", "?")
    with lock:
        events.append({"type": "gameover", "winner": winner})
    log(f"  GAME OVER! Winner: {winner}")

@sio.client.on('state_update')
def on_state(data):
    pass  # suppress

@sio.client.on('gm_state_update')
def on_gm(data):
    pass

@sio.client.on('vote_required')
def on_vote(data):
    cands = [c.get("name","?") for c in data.get("candidates", [])]
    with lock:
        events.append({"type": "vote_required", "candidates": cands})
    log(f"  VOTE REQUIRED: {cands}")

# Trigger the game flow
sio.emit('game_started_llm', {"game_id": game_id})
log("Waiting for game to complete...")

# Wait up to 10 minutes
for i in range(120):
    time.sleep(5)
    with lock:
        gameovers = [e for e in events if e["type"] == "gameover"]
        if gameovers:
            break
    if i % 6 == 0:
        log(f"  ... still running ({i*5}s elapsed)")

# Final analysis
log("\n" + "=" * 60)
log("GAME ANALYSIS")
log("=" * 60)

with lock:
    phases = [e for e in events if e["type"] == "phase"]
    chats = [e for e in events if e["type"] == "chat"]
    gameovers = [e for e in events if e["type"] == "gameover"]
    votes = [e for e in events if e["type"] == "vote_required"]

# Get final state
r = requests.get(f"{BASE}/gm/{game_id}")
time.sleep(1)
sio.emit('request_gm_state', {"game_id": game_id})
time.sleep(2)

log(f"\nPhase transitions: {len(phases)}")
for p in phases:
    log(f"  -> {p['phase']}")

log(f"\nChat messages: {len(chats)}")
system_msgs = [c for c in chats if c["msg_type"] == "system"]
desc_msgs = [c for c in chats if c["msg_type"] == "description"]
disc_msgs = [c for c in chats if c["msg_type"] == "public"]
log(f"  System: {len(system_msgs)}, Descriptions: {len(desc_msgs)}, Discussion: {len(disc_msgs)}")

log(f"\nVote events: {len(votes)}")
for v in votes:
    log(f"  Candidates: {v['candidates']}")

log(f"\nGame over events: {len(gameovers)}")
for g in gameovers:
    log(f"  Winner: {g['winner']}")

# Check for issues
log("\n--- ISSUE CHECK ---")
issues = []

if len(desc_msgs) < 5:
    issues.append(f"Too few descriptions: {len(desc_msgs)} (expected 5)")
if len(votes) == 0:
    issues.append("No vote_required events emitted")
if len(gameovers) == 0:
    issues.append("Game never ended")

# Check for duplicate descriptions
speakers = [c["sender"] for c in desc_msgs]
dupes = [s for s in speakers if speakers.count(s) > 1]
if dupes:
    issues.append(f"Duplicate speakers in description: {set(dupes)}")

# Check for fallback messages
fallbacks = [c for c in desc_msgs if "日常生活中很常见" in c["content"]]
if fallbacks:
    issues.append(f"Fallback descriptions used: {len(fallbacks)}")

# Check for empty messages
empties = [c for c in chats if not c["content"].strip()]
if empties:
    issues.append(f"Empty messages: {len(empties)}")

if issues:
    log("ISSUES FOUND:")
    for issue in issues:
        log(f"  - {issue}")
else:
    log("No issues detected!")

sio.disconnect()
log("\nDone.")
