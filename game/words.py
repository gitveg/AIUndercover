import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"


def load_word_pairs() -> list[dict]:
    path = DATA_DIR / "word_pairs.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_random_word_pair() -> tuple[str, str]:
    pairs = load_word_pairs()
    pair = random.choice(pairs)
    return pair["civilian_word"], pair["undercover_word"]


def get_word_hint(civilian_word: str) -> str:
    """Generate a one-word hint for Mr. White's 'disguise' ability."""
    hints = {
        "苹果": "水果", "梨": "水果", "篮球": "运动", "足球": "运动",
        "医生": "医院", "护士": "医院", "钢琴": "乐器", "吉他": "乐器",
        "咖啡": "饮料", "茶": "饮料", "书包": "学生", "背包": "旅行",
        "老师": "学校", "教授": "大学", "沙发": "家具", "椅子": "家具",
        "微信": "社交", "QQ": "社交", "火车": "交通", "高铁": "交通",
        "筷子": "餐具", "叉子": "餐具", "蛋糕": "甜品", "面包": "早餐",
        "眼镜": "视力", "墨镜": "阳光", "老虎": "猫科", "狮子": "猫科",
        "游泳": "水上", "跑步": "陆地", "玫瑰": "花", "百合": "花",
        "电梯": "楼层", "楼梯": "步行", "冰箱": "保鲜", "空调": "温度",
        "外卖": "配送", "堂食": "餐厅", "日出": "早晨", "日落": "傍晚",
    }
    return hints.get(civilian_word, "物品")
