# -*- coding: utf-8 -*-
"""events.py —— 挂机期间的随机奇遇事件（权重均分触发）"""

import random
import time

from items import item_name


def roll_event(player, rng):
    """随机抽取一个奇遇事件，应用到角色并返回描述文本。"""
    r = rng.random()
    if r < 0.30:
        ls = rng.randint(20, 60)
        player.lingshi += ls
        return f"【奇遇】路边拾获储物袋，得到 {ls} 灵石"
    if r < 0.45:
        iid = rng.choice(["huiqi", "ningshen", "xiuwei", "tupo"])
        player.add_item(iid)
        return f"【奇遇】路遇仙人，赠予你【{item_name(iid)}】×1"
    if r < 0.60:
        lost = int(player.cultivation * 0.05)
        player.cultivation = max(0.0, player.cultivation - lost)
        return f"【心魔】修炼时心魔来袭，修为损失 {lost} 点"
    if r < 0.80:
        player.speed_buff_until = time.time() + 60
        return "【灵气潮汐】天地灵气涌动，60 秒内修炼速度 ×2"
    return "【平静】闭关无事，一切如常"
