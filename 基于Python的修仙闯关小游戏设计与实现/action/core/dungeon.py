# -*- coding: utf-8 -*-
"""dungeon.py —— 秘境跑图：随机节点生成、层数推进、局内肉鸽增益管理"""

import random

import config
from talents import roll3
from monsters import battle_reward
from items import item_name


class DungeonRun:
    """一次秘境探险。局内增益（mods）仅在本局有效，出局即清零。"""

    def __init__(self, player):
        self.player = player
        self.rng = random.Random()
        self.layer = 1
        self.nodes = []            # 当前层待处理节点（按序探索）
        self.mods = {}             # 局内增益汇总（Battle 直接消费）
        self.talent_names = []     # 已获增益名称（界面展示用）
        self.finished = False
        self.result = None         # clear / lose
        self._gen_layer()

    def _gen_layer(self):
        if self.layer in config.BOSS_LAYERS:
            self.nodes = ["boss"]
            return
        k = self.rng.randint(2, 3)
        types = list(config.NODE_WEIGHTS)
        weights = [config.NODE_WEIGHTS[t] for t in types]
        self.nodes = self.rng.choices(types, weights=weights, k=k)
        # 动作版每层至少安排一场战斗，避免整层无怪可打
        if not any(n in ("battle", "elite") for n in self.nodes):
            self.nodes[0] = self.rng.choice(["battle", "battle", "elite"])

    def next_node(self):
        return self.nodes[0] if self.nodes else None

    def pop_node(self):
        if self.nodes:
            self.nodes.pop(0)

    def advance(self):
        """当前节点处理完毕后调用：本层清空则推进层数或通关。"""
        if self.nodes:
            return
        if self.layer >= config.DUNGEON_LAYERS:
            self.finished = True
            self.result = "clear"
            self.player.records["max_layer"] = max(
                self.player.records["max_layer"], config.DUNGEON_LAYERS)
        else:
            self.layer += 1
            self.player.records["max_layer"] = max(
                self.player.records["max_layer"], self.layer - 1)
            self._gen_layer()

    # ---------- 局内增益 ----------
    def add_talent(self, talent):
        """叠加增益：倍率类相乘，数值类相加。"""
        for k, v in talent["mod"].items():
            if k.endswith("_mult"):
                self.mods[k] = self.mods.get(k, 1.0) * v
            else:
                self.mods[k] = self.mods.get(k, 0) + v
        self.talent_names.append(talent["name"])

    def offer_talents(self):
        return roll3(self.rng)

    # ---------- 存档 ----------
    def to_dict(self):
        """把当前秘境进度序列化成可写入存档的字典。"""
        state = self.rng.getstate()
        return {
            "layer": self.layer,
            "nodes": list(self.nodes),
            "mods": dict(self.mods),
            "talent_names": list(self.talent_names),
            "rng": [state[0], list(state[1]), state[2]],
            "hp": round(float(self.player.hp), 4),
            "mp": round(float(self.player.mp), 4),
        }

    @classmethod
    def from_dict(cls, player, data):
        """从存档恢复秘境进度（层数、剩余节点、局内增益、气血灵力）。"""
        run = cls.__new__(cls)
        run.player = player
        run.rng = random.Random()
        try:
            st = data.get("rng")
            if st and len(st) == 3:
                run.rng.setstate((st[0], tuple(st[1]), st[2]))
        except Exception:
            pass
        run.layer = max(1, min(config.DUNGEON_LAYERS, int(data.get("layer", 1))))
        run.nodes = [n for n in data.get("nodes", []) if isinstance(n, str)]
        run.mods = dict(data.get("mods", {}) or {})
        run.talent_names = list(data.get("talent_names", []) or [])
        run.finished = False
        run.result = None
        try:
            player.hp = min(1.0, max(0.05, float(data.get("hp", player.hp))))
            player.mp = min(1.0, max(0.0, float(data.get("mp", player.mp))))
        except (TypeError, ValueError):
            pass
        if not run.nodes:
            run._gen_layer()
        # 版本兼容：旧存档里可能是 8 层体系下的 Boss 层（4 / 8），节点对不上就重排本层
        if "boss" in run.nodes and run.layer not in config.BOSS_LAYERS:
            run._gen_layer()
        return run

    # ---------- 非战斗节点 ----------
    def open_chest(self):
        ls = self.rng.randint(30, 80)
        self.player.lingshi += ls
        msg = f"打开宝箱，获得 {ls} 灵石"
        if self.rng.random() < 0.35:
            iid = self.rng.choice(["huiqi", "ningshen", "xiuwei"])
            self.player.add_item(iid)
            msg += f"，还摸到了一颗【{item_name(iid)}】"
        return msg

    def shrine(self):
        t = self.rng.choice(roll3(self.rng))
        self.add_talent(t)
        return f"仙人拂尘一挥，赐下增益【{t['name']}】：{t['desc']}"

    def rest(self):
        self.player.hp = min(1.0, self.player.hp + 0.3)
        self.player.mp = 1.0
        return "在灵泉边歇脚：气血回复 30%，灵力全满"

    # ---------- 战斗结算 ----------
    def battle_win(self, monster):
        ls, cw = battle_reward(monster["kind"], monster["layer"], self.rng)
        self.player.lingshi += ls
        self.player.gain(cw)
        self.player.records["kills"] += 1
        drop = None
        if self.rng.random() < 0.30:
            drop = self.rng.choice(["huiqi", "ningshen"])
            self.player.add_item(drop)
        return ls, cw, drop

    def on_lose(self):
        """战败惩罚：损失 20% 灵石，局内增益清零；境界法宝不受影响。"""
        lost = int(self.player.lingshi * 0.2)
        self.player.lingshi -= lost
        self.player.records["max_layer"] = max(
            self.player.records["max_layer"], self.layer - 1)
        self.finished = True
        self.result = "lose"
        return lost

    def on_clear(self):
        bonus = 500 + self.layer * 50
        self.player.lingshi += bonus
        return bonus
