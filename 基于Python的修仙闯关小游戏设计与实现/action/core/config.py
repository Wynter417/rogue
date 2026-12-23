# -*- coding: utf-8 -*-
"""config.py —— 全局配置与数值公式
包含境界体系、成长公式、秘境节点权重、离线收益参数等全局常量。
"""

# ---------- 主循环 ----------
TICK_MS = 1000            # 心跳间隔：每秒结算一次挂机收益
MEDITATE_SECONDS = 60     # 打坐持续时长（秒）
MEDITATE_MULTI = 3        # 打坐期间修炼速度倍率

# ---------- 离线收益 ----------
OFFLINE_CAP_SECONDS = 8 * 3600   # 离线收益最长结算 8 小时
OFFLINE_EFFICIENCY = 0.5         # 离线修炼效率为在线的 50%

# ---------- 境界体系 ----------
REALMS = ["炼气", "筑基", "金丹", "元婴", "化神",
          "炼虚", "合体", "大乘", "渡劫"]
SUB_LEVELS = 9            # 每个大境界分九重，九重圆满后需突破大境界


def realm_req(realm_idx, sub):
    """到达指定大境界第 sub 重（0~8）所需的累计修为。"""
    return int(100 * (realm_idx + 1) ** 1.6 * (sub + 1))


def breakthrough_rate(realm_idx):
    """大境界突破基础成功率，境界越高越难。"""
    return max(0.35, round(0.92 - 0.07 * realm_idx, 2))


# ---------- 秘境 ----------
DUNGEON_LAYERS = 15       # 秘境共 15 层
BOSS_LAYERS = (5, 10, 15)  # 第 5、10、15 层为 Boss 层（最后一层是最终 Boss）

NODE_WEIGHTS = {"battle": 45, "elite": 15, "chest": 15, "shrine": 15, "rest": 10}
NODE_NAMES = {
    "battle": "战斗 · 小怪拦路",
    "elite": "精英 · 强敌出没",
    "chest": "宝箱 · 无主之藏",
    "shrine": "赐福 · 神仙赠礼",
    "rest": "歇脚 · 灵泉回复",
}
