# -*- coding: utf-8 -*-
"""save.py —— 存档读写与离线收益结算"""
import json
import os
import time

import config

SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "存档.json")


def _read_raw():
    if not os.path.exists(SAVE_PATH):
        return {}
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_game(player, run=None, preserve_run=False):
    """写存档。

    run 为空且 preserve_run=True 时，保留文件里原有的秘境进度（定时存盘用）。
    run 已结束（通关/战败）时写入空进度，等于清掉旧进度。
    """
    data = {"save_time": time.time(), "player": player.to_dict()}
    if run is not None:
        if not run.finished and not run.result:
            data["run"] = run.to_dict()
    elif preserve_run:
        old = _read_raw().get("run")
        if old:
            data["run"] = old
    with open(SAVE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_game():
    """返回 (player 或 None, 离线收益描述文本, 未完成的秘境进度或 None)。"""
    if not os.path.exists(SAVE_PATH):
        return None, "", None
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return None, "", None
    from player import Player
    p = Player.from_dict(data.get("player", {}))
    elapsed = max(0, time.time() - data.get("save_time", time.time()))
    elapsed = min(elapsed, config.OFFLINE_CAP_SECONDS)
    run_data = data.get("run") or None
    if elapsed < 60:
        return p, "", run_data
    speed = p.cultivation_speed()
    gain = speed * elapsed * config.OFFLINE_EFFICIENCY
    ls_gain = int(elapsed * (0.5 + p.realm * 0.2))
    p.gain(gain)
    p.lingshi += ls_gain
    h, m = int(elapsed // 3600), int(elapsed % 3600 // 60)
    desc = f'【离线收益】离开 {h} 小时 {m} 分：修为 +{int(gain)}，灵石 +{ls_gain}（效率 {config.OFFLINE_EFFICIENCY:.0%}）'
    return p, desc, run_data