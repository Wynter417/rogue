# -*- coding: utf-8 -*-
"""items.py —— 物品定义（丹药 / 法宝）"""

ITEMS = {
    # ---------- 丹药 ----------
    "huiqi":    {"name": "回气丹", "type": "potion", "price": 50,
                 "desc": "回复 50% 气血"},
    "ningshen": {"name": "凝神丹", "type": "potion", "price": 40,
                 "desc": "回复全部灵力"},
    "tupo":     {"name": "突破丹", "type": "potion", "price": 200,
                 "desc": "下一次大境界突破成功率 +20%"},
    "xiuwei":   {"name": "修为丹", "type": "potion", "price": 150,
                 "desc": "直接增加 800 点修为"},
    "fuhuo":    {"name": "复活丹", "type": "potion", "price": 500,
                 "desc": "秘境战败时原地复活（自动询问使用）"},
    # ---------- 法宝（武器/防具/饰品/鞋子各 1 格） ----------
    "jian":     {"name": "青锋剑", "type": "weapon", "price": 500,
                 "desc": "攻击 +20%（可融合至 ★★★）"},
    "dun":      {"name": "玄龟盾", "type": "armor", "price": 550,
                 "desc": "防御 +25%"},
    "jia":      {"name": "混元甲", "type": "armor", "price": 550,
                 "desc": "气血上限 +30%"},
    "xue":      {"name": "踏云靴", "type": "boots", "price": 600,
                 "desc": "身法 +4"},
    "feng":     {"name": "疾风履", "type": "boots", "price": 700,
                 "desc": "身法 +8"},
    "yun":      {"name": "云纹靴", "type": "boots", "price": 800,
                 "desc": "气血上限 +15%，身法 +2"},
    "zhu":      {"name": "聚灵珠", "type": "accessory", "price": 600,
                 "desc": "修炼速度 ×1.5"},
}

ARTIFACT_SLOTS = ("weapon", "armor", "accessory", "boots")
TYPE_CN = {"potion": "丹药", "weapon": "武器", "armor": "防具",
           "accessory": "饰品", "boots": "鞋子"}

# 武器融合：3 把同名 → 升 1 星，最高 3 星，每星额外 +30%
FUSE_COST = 3
FUSE_MAX_STAR = 3
FUSE_BONUS = 0.30


def item_name(iid):
    return ITEMS[iid]["name"] if iid in ITEMS else iid
