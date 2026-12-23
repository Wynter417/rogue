# -*- coding: utf-8 -*-
"""talents.py —— 秘境局内肉鸽增益（三选一）"""

TALENTS = [
    {"id": "atk15",     "name": "剑意", "desc": "攻击 +15%",
     "mod": {"atk_mult": 1.15}},
    {"id": "def20",     "name": "铁骨", "desc": "防御 +20%",
     "mod": {"def_mult": 1.20}},
    {"id": "hp25",      "name": "体魄", "desc": "气血上限 +25%",
     "mod": {"hp_mult": 1.25}},
    {"id": "crit10",    "name": "天命", "desc": "暴击率 +10%",
     "mod": {"crit_add": 0.10}},
    {"id": "lifesteal", "name": "噬灵", "desc": "击杀敌人后回复 10% 气血",
     "mod": {"lifesteal": 0.10}},
    {"id": "thorns",    "name": "棘甲", "desc": "反弹受到伤害的 15%",
     "mod": {"thorns": 0.15}},
    {"id": "potion",    "name": "丹道", "desc": "丹药效果 ×1.5",
     "mod": {"potion_mult": 1.5}},
    {"id": "cheap",     "name": "残卷", "desc": "施法灵力消耗减半",
     "mod": {"cast_cost_mult": 0.5}},
    {"id": "spd3",      "name": "疾风", "desc": "身法 +3",
     "mod": {"spd_add": 3}},
]


def roll3(rng):
    """随机抽取 3 个不重复的增益供玩家三选一。"""
    return rng.sample(TALENTS, 3)
