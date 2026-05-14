from game.state import ChatMessage


class ConversationMemory:
    def __init__(self):
        pass

    def build_history(self, chat_log: list[ChatMessage], current_round: int) -> str:
        if not chat_log:
            return "（暂无对话记录）"

        relevant = [
            m for m in chat_log
            if m.message_type in ("public", "system", "description")
        ]

        # Split by round boundaries
        rounds: list[list[ChatMessage]] = []
        current: list[ChatMessage] = []
        for msg in relevant:
            if msg.message_type == "system" and msg.content.startswith("===") and msg.content.endswith("==="):
                if current:
                    rounds.append(current)
                current = []
            current.append(msg)
        if current:
            rounds.append(current)

        if not rounds:
            return "（暂无对话记录）"

        # Past rounds → compressed summary, current round → full
        parts = []
        for i, msgs in enumerate(rounds):
            is_current = (i == len(rounds) - 1)
            if is_current:
                parts.append(self._render_full(msgs))
            else:
                parts.append(self._compress_round(msgs))

        result = "\n".join(parts)
        return result or "（暂无对话记录）"

    def _compress_round(self, msgs: list[ChatMessage]) -> str:
        """Compress a past round into a compact summary."""
        descs = []
        eliminations = []
        votes = []

        for msg in msgs:
            if msg.message_type == "description":
                descs.append(f"  {msg.sender_name}: {msg.content}")
            elif msg.message_type == "system":
                c = msg.content
                if "被淘汰" in c:
                    eliminations.append(c)
                elif "已投票" in c:
                    votes.append(c)

        lines = []
        if descs:
            lines.append("[上轮描述]")
            lines.extend(descs)
        if votes:
            lines.append(f"[投票] 共{len(votes)}人投票")
        if eliminations:
            lines.extend(f"[{e}]" for e in eliminations)

        return "\n".join(lines)

    def _render_full(self, msgs: list[ChatMessage]) -> str:
        """Render current round messages in full."""
        lines = []
        for msg in msgs:
            if msg.message_type == "system":
                lines.append(f"[系统] {msg.content}")
            else:
                lines.append(f"[{msg.sender_name}] {msg.content}")
        return "\n".join(lines)
