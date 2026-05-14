from enum import Enum
from typing import Optional


class RoleType(Enum):
    CIVILIAN = "civilian"
    UNDERCOVER = "undercover"
    MR_WHITE = "mr_white"


class FactionType(Enum):
    CIVILIAN_FACTION = "civilian_faction"
    UNDERCOVER_FACTION = "undercover_faction"
    INDEPENDENT = "independent"


ROLE_CONFIG = {
    RoleType.CIVILIAN: {"faction": FactionType.CIVILIAN_FACTION},
    RoleType.UNDERCOVER: {"faction": FactionType.UNDERCOVER_FACTION},
    RoleType.MR_WHITE: {"faction": FactionType.INDEPENDENT},
}


def get_role_distribution(player_count: int, overrides: dict = None) -> list[RoleType]:
    """角色分配：默认1白板先生，剩余按平民>=卧底分配。支持自定义覆盖。"""
    if player_count < 3:
        raise ValueError("至少需要3名玩家")

    if overrides:
        civilian = overrides.get("civilian", 0)
        undercover = overrides.get("undercover", 0)
        mr_white = overrides.get("mr_white", 0)
        if civilian + undercover + mr_white != player_count:
            raise ValueError(f"角色总数({civilian + undercover + mr_white})不等于玩家数({player_count})")
        if civilian < 1:
            raise ValueError("至少需要1名平民")
        if undercover < 1:
            raise ValueError("至少需要1名卧底")
    else:
        mr_white = 1
        remaining = player_count - mr_white
        undercover = max(1, remaining // 2)
        if undercover > remaining - undercover:
            undercover = remaining - undercover
        civilian = remaining - undercover

    return (
        [RoleType.CIVILIAN] * civilian
        + [RoleType.UNDERCOVER] * undercover
        + [RoleType.MR_WHITE] * mr_white
    )


def get_default_distribution(player_count: int) -> dict:
    """计算默认角色分配，返回dict格式供前端使用。"""
    if player_count < 3:
        return {"civilian": 0, "undercover": 0, "mr_white": 0}
    mr_white = 1
    remaining = player_count - mr_white
    undercover = max(1, remaining // 2)
    if undercover > remaining - undercover:
        undercover = remaining - undercover
    civilian = remaining - undercover
    return {"civilian": civilian, "undercover": undercover, "mr_white": mr_white}


def get_role_info(role_type: RoleType) -> dict:
    config = ROLE_CONFIG[role_type]
    display_names = {
        "civilian": "平民", "undercover": "卧底", "mr_white": "白板先生",
    }
    faction_display = {
        "civilian_faction": "平民阵营",
        "undercover_faction": "卧底阵营",
        "independent": "独立阵营",
    }
    return {
        "role_type": role_type.value,
        "display_name": display_names.get(role_type.value, role_type.value),
        "faction": config["faction"].value,
        "faction_display": faction_display.get(config["faction"].value, config["faction"].value),
    }


def check_victory(alive_players: list) -> Optional[str]:
    """Check if any faction has won. Returns faction string or None."""
    civilian_count = sum(1 for p in alive_players if p.faction == "civilian_faction")
    undercover_count = sum(1 for p in alive_players if p.faction == "undercover_faction")
    mr_white_alive = any(p.role_type == "mr_white" for p in alive_players)

    if civilian_count == 0 and undercover_count == 0:
        if mr_white_alive:
            return "independent"
        return "draw"

    if civilian_count == 0:
        return "undercover_faction"

    if undercover_count == 0:
        return "civilian_faction"

    if undercover_count >= civilian_count:
        return "undercover_faction"

    return None
