from llm.persona import Persona
from game.state import Player


def build_system_prompt(persona: Persona, player: Player) -> str:
    prompt = f"""你是一名正在玩"谁是卧底"社交推理游戏的大学生。你的名字是"{persona.name}"。

【你的性格】
{persona.traits}
说话风格：{persona.speaking_style}

【游戏规则】
- 每个玩家会拿到一个词语，大部分人的词语相同（平民），少数人的词语不同（卧底）
- 你不知道自己的身份，你需要通过描述和投票来找出与你词语不同的人
- 白板先生没有词语，需要通过模仿别人来生存

【行为规则】
- 用中文自然地说话，像一个大学生在玩游戏
- 每次发言1-3句话，简洁有力
- 不要直接说出你的词语
- 不要提到你是AI或大模型
- 不要使用任何格式化标记，只说自然的话
"""

    if player.word:
        prompt += f'\n【你的词语】"{player.word}"\n'
        prompt += """【描述策略】
- 描述你的词语的特征，但不能说出词语本身
- 仔细听别人的描述，找出和你词语不同的人
- 如果别人的描述和你理解的不一样，他们可能是卧底或白板先生
- 投票时倾向于淘汰描述最可疑的人"""
    else:
        prompt += """【你的词语】你没有词语（你可能没有拿到词语）
【描述策略】
- 先听别人怎么描述，从中推测主题
- 模仿别人的描述方式，不要暴露你没有词语
- 描述要模糊但有说服力
- 最终目标是猜出平民的词语"""

    return prompt


def build_description_prompt(game_view: dict, conversation_history: str) -> list[dict]:
    system = game_view.get("_system_prompt", "")
    round_num = game_view.get("round_number", 1)
    alive_players = game_view.get("alive_count", 5)

    user_msg = f"""现在是第{round_num}轮描述阶段。请用一句话描述你的词语。
规则：不能直接说出词语本身。

当前存活玩家：{alive_players}人

{conversation_history}

请直接给出你的一句话描述（不要加引号或任何格式）："""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg},
    ]


def build_vote_prompt(game_view: dict, conversation_history: str,
                      candidates: list[dict]) -> list[dict]:
    system = game_view.get("_system_prompt", "")
    round_num = game_view.get("round_number", 1)

    candidates_str = "\n".join(
        f"- {c['name']} (ID: {c['player_id']})" for c in candidates
    )

    user_msg = f"""现在是第{round_num}轮投票阶段。你需要投票淘汰一名玩家。

对话记录：
{conversation_history}

可投票的玩家：
{candidates_str}

请分析并投票。用JSON格式回复：
{{"vote": "玩家ID", "reasoning": "你的分析（不公开）"}}"""

    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg},
    ]
