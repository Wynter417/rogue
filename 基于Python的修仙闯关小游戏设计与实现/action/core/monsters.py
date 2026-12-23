# -*- coding: utf-8 -*-
"""monsters.py —— 怪物模板与属性成长（随秘境层数缩放）"""

# sprite 字段用于动作版：对应 assets/monsters 下的精灵图键名
MONSTER_TEMPLATES = [
    {"name": "妖猪",     "hp": 40, "atk": 8,  "def": 2, "spd": 12, "sprite": "boar",     "scale": 1.00, "flying": False},
    {"name": "绿皮妖",   "hp": 35, "atk": 10, "def": 1, "spd": 10, "sprite": "goblin",   "scale": 1.00, "flying": False},
    {"name": "骷髅修士", "hp": 50, "atk": 9,  "def": 4, "spd": 8,  "sprite": "skeleton", "scale": 1.05, "flying": False},
    {"name": "浮游魔眼", "hp": 30, "atk": 12, "def": 1, "spd": 14, "sprite": "eyeball",  "scale": 0.95, "flying": True},
    {"name": "山魈",     "hp": 60, "atk": 11, "def": 3, "spd": 6,  "sprite": "orc",      "scale": 1.10, "flying": False},
    {"name": "石魔",     "hp": 80, "atk": 7,  "def": 8, "spd": 4,  "sprite": "orc",      "scale": 1.20, "flying": False,
     "tint": (188, 188, 198)},
    {"name": "幽魂",     "hp": 45, "atk": 11, "def": 2, "spd": 9,  "sprite": "ghost",    "scale": 1.00, "flying": True},
]

BOSSES = {
    5: {"name": "守宫兽·玄甲",   "hp": 130, "atk": 14, "def": 6, "spd": 9,  "sprite": "orc",   "scale": 1.55, "flying": False},
    10: {"name": "秘境之主·心魔", "hp": 200, "atk": 18, "def": 8, "spd": 11, "sprite": "eyeball", "scale": 1.70, "flying": True,
         "tint": (238, 168, 245)},
    # 最终 Boss：与主角一般模样的黑化镜像，单人决斗，不给随从
    15: {"name": "镜中之我·玄影", "hp": 420, "atk": 22, "def": 10, "spd": 12, "sprite": "shadow", "scale": 1.18, "flying": False,
         "solo": True, "aura": (120, 40, 90)},
    }

REWARD_MULT = {"battle": 1, "elite": 2, "boss": 3}


def make_monster(kind, layer, rng):
    """kind: battle / elite / boss；layer: 1~15
    属性随层数线性成长，精英、Boss 再乘额外系数。"""
    if kind == "boss":
        # 旧存档里可能残留非 Boss 层的 boss 节点，就近挑一个 Boss 模板兜底
        t = BOSSES.get(layer) or BOSSES[min(BOSSES, key=lambda k: abs(k - layer))]
        extra = 1.0
    else:
        t = rng.choice(MONSTER_TEMPLATES)
        extra = 2.2 if kind == "elite" else 1.0
    m = 1 + 0.35 * (layer - 1)
    return {
        "name": ("精英·" if kind == "elite" else "") + t["name"],
        "kind": kind,
        "layer": layer,
        "hp": int(t["hp"] * m * extra),
        "atk": int(t["atk"] * (1 + 0.30 * (layer - 1)) * extra),
        "def": int(t["def"] * (1 + 0.20 * (layer - 1)) * extra),
        "spd": t["spd"],
        "sprite": t.get("sprite", "skeleton"),
        "scale": t.get("scale", 1.0),
        "flying": t.get("flying", False),
        "tint": t.get("tint"),
        "solo": bool(t.get("solo")),
        "aura": t.get("aura"),
    }


def battle_reward(kind, layer, rng):
    """战斗奖励：灵石随机浮动，修为固定。"""
    mult = REWARD_MULT[kind]
    lingshi = int((12 + 6 * layer) * mult * rng.uniform(0.8, 1.2))
    cultivation = int((25 + 10 * layer) * mult)
    return lingshi, cultivation
