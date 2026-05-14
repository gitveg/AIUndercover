import random
import json
from pathlib import Path
from game.state import GameState, GamePhase, Player, ChatMessage
from game.roles import RoleType, get_role_info, get_role_distribution, get_default_distribution, check_victory
from game.words import get_random_word_pair
from game.scoring import calculate_survival_bonus, calculate_elimination_bonus, calculate_game_end_bonus, apply_scores
from game.validator import validate_description, validate_vote


class GameEngine:
    def _build_speaker_order(self) -> list:
        alive = [p for p in self.state.get_alive_players() if not p.is_gm]
        alive.sort(key=lambda p: p.seat_number)
        if not alive:
            return []
        # mr_white is never first
        mr_white_idx = next(
            (i for i, p in enumerate(alive) if p.role_type == "mr_white"), -1
        )
        if mr_white_idx == 0 and len(alive) > 1:
            alive.append(alive.pop(0))
        return [p.player_id for p in alive]

    def __init__(self, game_id: str):
        self.state = GameState(game_id=game_id)
        self.llm_player_ids: set = set()
        self.logs_dir = Path(__file__).parent.parent / "logs"
        self.logs_dir.mkdir(exist_ok=True)

    def add_player(self, player_id: str, name: str, is_llm: bool = False,
                   llm_provider: str = "deepseek") -> Player:
        player = Player(
            player_id=player_id,
            name=name,
            is_llm=is_llm,
            seat_number=len(self.state.players) + 1,
            llm_provider=llm_provider if is_llm else "deepseek",
        )
        self.state.players[player_id] = player
        if is_llm:
            self.llm_player_ids.add(player_id)
        return player

    def remove_player(self, player_id: str) -> dict:
        if self.state.phase != GamePhase.LOBBY:
            return {"success": False, "error": "游戏已开始，不能移除玩家"}
        player = self.state.players.get(player_id)
        if not player:
            return {"success": False, "error": "玩家不存在"}
        if player.is_gm:
            return {"success": False, "error": "不能移除GM"}
        del self.state.players[player_id]
        self.llm_player_ids.discard(player_id)
        # Renumber seats
        for i, p in enumerate(sorted(self.state.players.values(), key=lambda x: x.seat_number), 1):
            p.seat_number = i
        return {"success": True}

    def set_llm_players(self, player_ids: list[str]):
        self.llm_player_ids.clear()
        for pid in player_ids:
            if pid in self.state.players:
                self.state.players[pid].is_llm = True
                self.llm_player_ids.add(pid)
        for pid in self.state.players:
            if pid not in self.llm_player_ids:
                self.state.players[pid].is_llm = False

    def start_game(self) -> dict:
        player_list = [p for p in self.state.players.values() if not p.is_gm]
        player_count = len(player_list)
        if player_count < 3:
            return {"success": False, "error": f"需要至少3名玩家才能开始（当前{player_count}人）"}

        civilian_word, undercover_word = get_random_word_pair()
        self.state.civilian_word = civilian_word
        self.state.undercover_word = undercover_word

        role_distribution = get_role_distribution(
            player_count,
            self.state.role_override if self.state.role_override else None
        )
        random.shuffle(role_distribution)

        random.shuffle(player_list)

        for i, player in enumerate(player_list):
            role_type = role_distribution[i]
            info = get_role_info(role_type)

            player.role_type = role_type.value
            player.faction = info["faction"]
            player.seat_number = i + 1

            if role_type == RoleType.CIVILIAN:
                player.word = civilian_word
            elif role_type == RoleType.UNDERCOVER:
                player.word = undercover_word
            elif role_type == RoleType.MR_WHITE:
                player.word = ""

        self.state.phase = GamePhase.ROLE_ASSIGNMENT
        self.state.round_number = 0
        self._add_system_message("游戏开始！角色已分配，请查看你的身份。")

        return {
            "success": True,
            "assignments": {
                p.player_id: {
                    "role": p.role_type,
                    "word": p.word,
                    "faction": p.faction,
                } for p in player_list
            },
        }

    def get_private_info_message(self, player_id: str) -> str:
        p = self.state.players.get(player_id)
        if not p:
            return ""

        role_display = {
            "civilian": "平民", "undercover": "卧底", "mr_white": "白板先生",
        }
        faction_display = {
            "civilian_faction": "平民阵营",
            "undercover_faction": "卧底阵营",
            "independent": "独立阵营",
        }

        msg = f"你的身份是：【{role_display.get(p.role_type, p.role_type)}】\n"
        msg += f"阵营：{faction_display.get(p.faction, p.faction)}\n"
        if p.word:
            msg += f"你的词语：{p.word}\n"
        else:
            msg += "你没有词语（白板先生）\n"
        return msg

    def start_round(self) -> dict:
        self.state.round_number += 1
        self.state.round_descriptions = []
        self.state.vote_record = {}
        self.state.speaker_order = self._build_speaker_order()
        self.state.phase = GamePhase.DESCRIPTION
        self.state.current_speaker_id = self.state.speaker_order[0] if self.state.speaker_order else ""
        self._add_system_message(f"=== 第 {self.state.round_number} 轮开始 === 请按顺序描述你的词语")
        return {
            "success": True,
            "phase": "description",
            "round": self.state.round_number,
            "current_speaker": self.state.current_speaker_id,
        }

    def submit_description(self, player_id: str, text: str) -> dict:
        valid, err = validate_description(self.state, player_id, text)
        if not valid:
            return {"success": False, "error": err}

        player = self.state.players[player_id]
        self.state.round_descriptions.append({
            "player_id": player_id,
            "player_name": player.name,
            "content": text,
        })
        self._add_message(player_id, player.name, text, "description")

        order = self.state.speaker_order
        current_idx = next(
            (i for i, pid in enumerate(order) if pid == player_id), -1
        )
        next_idx = current_idx + 1

        if next_idx >= len(order):
            self.state.current_speaker_id = ""
            return {"success": True, "all_done": True, "next_phase": "vote"}

        next_speaker_id = order[next_idx]
        self.state.current_speaker_id = next_speaker_id
        return {"success": True, "all_done": False, "next_speaker": next_speaker_id}

    def advance_to_vote(self) -> dict:
        self.state.phase = GamePhase.VOTE
        self.state.vote_record = {}
        self._add_system_message("投票阶段！请投票选择要淘汰的玩家。")
        return {
            "success": True,
            "phase": "vote",
            "candidates": [pid for pid in self.state.get_alive_player_ids()
                           if not self.state.players[pid].is_gm],
        }

    def submit_vote(self, voter_id: str, target_id: str) -> dict:
        valid, err = validate_vote(self.state, voter_id, target_id)
        if not valid:
            return {"success": False, "error": err}

        self.state.vote_record[voter_id] = target_id
        voter = self.state.players[voter_id]
        target = self.state.players[target_id]
        self._add_system_message(f"{voter.name} 已投票")

        alive_non_gm = [p for p in self.state.get_alive_players() if not p.is_gm]
        all_voted = len(self.state.vote_record) == len(alive_non_gm)

        if all_voted:
            return self.resolve_elimination()

        return {"success": True, "all_voted": False}

    def resolve_elimination(self) -> dict:
        vote_counts: dict[str, int] = {}
        for target_id in self.state.vote_record.values():
            vote_counts[target_id] = vote_counts.get(target_id, 0) + 1

        max_votes = max(vote_counts.values())
        top_targets = [tid for tid, cnt in vote_counts.items() if cnt == max_votes]

        if len(top_targets) > 1:
            eliminated_id = random.choice(top_targets)
            self._add_system_message(f"平票！随机淘汰：{self.state.players[eliminated_id].name}")
        else:
            eliminated_id = top_targets[0]

        eliminated = self.state.players[eliminated_id]
        eliminated.is_alive = False
        self.state.eliminated_players.append(eliminated_id)

        role_display = {"civilian": "平民", "undercover": "卧底", "mr_white": "白板先生"}
        role_name = role_display.get(eliminated.role_type, eliminated.role_type)
        self._add_system_message(f"{eliminated.name} 被淘汰！身份是：【{role_name}】")

        # Build vote detail for front-end
        vote_detail = []
        for voter_id, target_id in self.state.vote_record.items():
            voter = self.state.players.get(voter_id)
            target = self.state.players.get(target_id)
            if voter and target:
                vote_detail.append({"voter_name": voter.name, "target_name": target.name})

        bonuses = calculate_elimination_bonus(self.state, eliminated_id)
        apply_scores(self.state, bonuses)
        survivor_bonuses = calculate_survival_bonus(self.state)
        apply_scores(self.state, survivor_bonuses)

        winner = check_victory(self.state.get_alive_players())
        if winner:
            self.state.winner = winner
            self.state.phase = GamePhase.GAME_OVER
            end_bonuses = calculate_game_end_bonus(self.state)
            apply_scores(self.state, end_bonuses)
            self._add_system_message(f"游戏结束！{winner} 获胜！")
            self._save_log()
            return {
                "success": True,
                "eliminated_id": eliminated_id,
                "eliminated_name": eliminated.name,
                "eliminated_role": eliminated.role_type,
                "game_over": True,
                "winner": winner,
                "vote_detail": vote_detail,
            }

        self.state.phase = GamePhase.ELIMINATION
        return {
            "success": True,
            "eliminated_id": eliminated_id,
            "eliminated_name": eliminated.name,
            "eliminated_role": eliminated.role_type,
            "game_over": False,
            "vote_detail": vote_detail,
        }

    def force_advance_phase(self, target_phase: str = None) -> dict:
        phase_order = [GamePhase.DESCRIPTION, GamePhase.VOTE]
        current_idx = -1
        for i, p in enumerate(phase_order):
            if self.state.phase == p:
                current_idx = i
                break

        if target_phase:
            target = GamePhase(target_phase)
            if target == GamePhase.DESCRIPTION:
                return self.start_round()
            elif target == GamePhase.VOTE:
                return self.advance_to_vote()
            self.state.phase = target
        elif current_idx >= 0 and current_idx < len(phase_order) - 1:
            next_phase = phase_order[current_idx + 1]
            if next_phase == GamePhase.VOTE:
                return self.advance_to_vote()
            self.state.phase = next_phase
        else:
            return {"success": False, "error": "无法推进阶段"}

        return {"success": True, "phase": self.state.phase.value}

    def mr_white_guess(self, player_id: str, guess: str) -> dict:
        player = self.state.players.get(player_id)
        if not player or player.role_type != "mr_white":
            return {"success": False, "error": "只有白板先生可以猜词"}
        correct = guess.strip() == self.state.civilian_word
        if correct:
            player.score += 3
        return {"success": True, "correct": correct, "word": self.state.civilian_word}

    def get_state(self) -> GameState:
        return self.state

    def _add_system_message(self, content: str):
        self.state.chat_log.append(ChatMessage(
            sender_id="system", sender_name="系统",
            content=content, message_type="system",
        ))

    def _add_message(self, sender_id: str, sender_name: str,
                     content: str, msg_type: str = "public"):
        self.state.chat_log.append(ChatMessage(
            sender_id=sender_id, sender_name=sender_name,
            content=content, message_type=msg_type,
        ))

    def _save_log(self):
        log_data = self.state.serialize_log()
        log_path = self.logs_dir / f"{self.state.game_id}.json"
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(log_data, f, ensure_ascii=False, indent=2)
