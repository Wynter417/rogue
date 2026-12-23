# -*- coding: utf-8 -*-
"""shop.py —— 坊市买卖逻辑"""

from items import ITEMS


def buy(player, iid):
    """购买物品：灵石不足返回失败。"""
    cost = ITEMS[iid]["price"]
    if player.lingshi < cost:
        return False, f"灵石不足（需要 {cost}，当前 {player.lingshi}）"
    player.lingshi -= cost
    player.add_item(iid)
    return True, f"购买【{ITEMS[iid]['name']}】成功，花费 {cost} 灵石"
