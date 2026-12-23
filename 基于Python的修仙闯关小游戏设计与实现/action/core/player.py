# -*- coding: utf-8 -*-
"""player.py —— 玩家角色模块
负责角色属性成长、修炼收益结算、大境界突破、背包与装备管理。
"""

import random
import time

import config
from items import ITEMS, FUSE_BONUS, FUSE_COST, FUSE_MAX_STAR

CN_NUM = "一二三四五六七八九"


class Player:
    def __init__(self):
        self.realm = 0                  # 大境界下标（0~8）
        self.sub = 0                    # 重数下标（0~8，对应一重~九重）
        self.cultivation = 0.0          # 累计修为
        self.lingshi = 100              # 灵石（通用货币）
        self.hp = 1.0                   # 气血比例 0~1
        self.mp = 1.0                   # 灵力比例 0~1
        self.bag = {}                   # 背包 {物品id: 数量}
        self.equipped = {"weapon": None, "armor": None, "accessory": None,
                         "boots": None}
        self.weapon_star = {}           # 武器融合星级 {武器id: 0~3}
        self.breakthrough_buff = False  # 突破丹增益标记
        self.meditate_until = 0.0       # 打坐截止时间戳（不存档）
        self.speed_buff_until = 0.0     # 灵气潮汐截止时间戳（不存档）
        self.records = {"max_layer": 0, "kills": 0, "breakthroughs": 0}

    # ================= 展示 =================
    def realm_name(self):
        return f"{config.REALMS[self.realm]}{CN_NUM[self.sub]}重"

    # ================= 修炼 =================
    def cultivation_speed(self):
        """每秒修炼速度 = 基础速度 × 法宝/状态倍率。"""
        base = 5 + self.realm * 4 + self.sub * 0.5
        mult = 1.0
        if self.equipped["accessory"] == "zhu":
            mult *= 1.5
        now = time.time()
        if now < self.meditate_until:
            mult *= config.MEDITATE_MULTI
        if now < self.speed_buff_until:
            mult *= 2.0
        return base * mult

    def gain(self, amount):
        """增加修为，并自动完成小境界（重数）提升。"""
        self.cultivation += amount
        while (self.sub < config.SUB_LEVELS - 1
               and self.cultivation >= config.realm_req(self.realm, self.sub + 1)):
            self.sub += 1

    # ================= 突破 =================
    def can_breakthrough(self):
        return (self.sub == config.SUB_LEVELS - 1
                and self.cultivation >= config.realm_req(self.realm, config.SUB_LEVELS - 1))

    def do_breakthrough(self):
        rate = config.breakthrough_rate(self.realm)
        if self.breakthrough_buff:
            rate = min(0.95, rate + 0.20)
            self.breakthrough_buff = False
        success = random.random() < rate
        cost = config.realm_req(self.realm, config.SUB_LEVELS - 1)
        if success:
            self.cultivation -= cost
            self.realm += 1
            self.sub = 0
            self.records["breakthroughs"] += 1
            return True, f"突破成功！晋升【{self.realm_name()}】"
        self.cultivation *= 0.7
        return False, f"突破失败，走火入魔损失 30% 修为（本次成功率 {rate:.0%}）"

    # ================= 战斗属性 =================
    def max_hp(self):
        v = 120 + self.realm * 180 + self.sub * 20
        if self.equipped["armor"] == "jia":
            v = int(v * 1.30)
        if self.equipped["boots"] == "yun":
            v = int(v * 1.15)
        return v

    def atk(self):
        v = 12 + self.realm * 14 + self.sub * 1.5
        if self.equipped["weapon"] == "jian":
            v = v * (1.20 + FUSE_BONUS * self.weapon_star.get("jian", 0))
        return int(v)

    def def_(self):
        v = 6 + self.realm * 7 + self.sub * 0.8
        if self.equipped["armor"] == "dun":
            v = v * 1.25
        return int(v)

    def spd(self):
        v = 10 + self.realm * 2
        boots = self.equipped.get("boots")
        if boots == "xue":
            v += 4
        elif boots == "feng":
            v += 8
        elif boots == "yun":
            v += 2
        return v

    def crit(self):
        return 0.05

    def max_mp(self):
        return 30 + self.realm * 10

    # ================= 物品 =================
    def add_item(self, iid, n=1):
        self.bag[iid] = self.bag.get(iid, 0) + n

    def remove_item(self, iid, n=1):
        c = self.bag.get(iid, 0)
        if c <= n:
            self.bag.pop(iid, None)
        else:
            self.bag[iid] = c - n

    def equip(self, iid):
        """穿上法宝，返回被替换下来的旧法宝 id。"""
        slot = ITEMS[iid]["type"]
        old = self.equipped.get(slot)
        self.equipped[slot] = iid
        return old

    # ---------- 武器融合 ----------
    def star_of(self, iid):
        return self.weapon_star.get(iid, 0)

    def fusion_ready(self, iid):
        """还能不能融合：是武器、未满 3 星、背包里够 3 把。"""
        item = ITEMS.get(iid)
        return (bool(item) and item["type"] == "weapon"
                and self.star_of(iid) < FUSE_MAX_STAR
                and self.bag.get(iid, 0) >= FUSE_COST)

    def fuse(self, iid):
        """3 把同名武器 → 升 1 星。返回 (成功, 星级)。"""
        if not self.fusion_ready(iid):
            return False, self.star_of(iid)
        self.remove_item(iid, FUSE_COST)
        star = self.star_of(iid) + 1
        self.weapon_star[iid] = star
        return True, star

    def use_item(self, iid):
        """平时使用物品（战斗内使用由 battle 模块处理）。"""
        if iid == "huiqi":
            self.hp = min(1.0, self.hp + 0.5)
            self.remove_item(iid)
            return "服下回气丹，气血回复 50%"
        if iid == "ningshen":
            self.mp = 1.0
            self.remove_item(iid)
            return "服下凝神丹，灵力全满"
        if iid == "tupo":
            self.breakthrough_buff = True
            self.remove_item(iid)
            return "突破丹已服下，下次突破成功率 +20%"
        if iid == "xiuwei":
            self.gain(800)
            self.remove_item(iid)
            return "服下修为丹，修为 +800"
        if iid == "fuhuo":
            return "复活丹会在秘境战败时自动询问使用"
        return "该物品无法直接使用"

    # ================= 存档 =================
    def to_dict(self):
        return {
            "realm": self.realm, "sub": self.sub,
            "cultivation": self.cultivation, "lingshi": self.lingshi,
            "hp": self.hp, "mp": self.mp,
            "bag": self.bag, "equipped": self.equipped,
            "weapon_star": self.weapon_star,
            "breakthrough_buff": self.breakthrough_buff,
            "records": self.records,
        }

    @classmethod
    def from_dict(cls, d):
        p = cls()
        for k in ("realm", "sub", "cultivation", "lingshi", "hp", "mp",
                  "bag", "equipped", "breakthrough_buff", "records"):
            if k in d:
                setattr(p, k, d[k])
        # 旧存档兼容：补齐装备栏，踏云靴从「饰品」挪到「鞋子」
        eq = dict(p.equipped or {})
        for slot in ("weapon", "armor", "accessory", "boots"):
            eq.setdefault(slot, None)
        if ITEMS.get(eq.get("accessory") or "", {}).get("type") == "boots":
            if not eq.get("boots"):
                eq["boots"] = eq["accessory"]
            eq["accessory"] = None
        for slot in ("weapon", "armor", "accessory", "boots"):
            iid = eq.get(slot)
            if iid and ITEMS.get(iid, {}).get("type") != slot:
                eq[slot] = None
        p.equipped = eq
        stars = d.get("weapon_star") or {}
        p.weapon_star = {k: int(v) for k, v in stars.items() if int(v) > 0}
        p.meditate_until = 0.0
        p.speed_buff_until = 0.0
        return p
