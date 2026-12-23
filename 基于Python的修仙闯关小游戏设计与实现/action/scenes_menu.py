# -*- coding: utf-8 -*-
"""scenes_menu.py —— 天赋三选一、坊市、背包、秘境结算"""
import math

import pygame

import config
from backdrop import build_dark_panel_bg
from items import ARTIFACT_SLOTS, ITEMS, TYPE_CN, item_name
from scene_base import Scene
from settings import (GOLD, GOLD_DIM, HEIGHT, PANEL, QI_CYAN, TEXT, TEXT_DIM,
                      WHITE, WIDTH, draw_text, draw_text_right, get_font, mouse_pos)
from shop import buy
from ui import Button, draw_bar, draw_panel

_CN_DIGITS = '零一二三四五六七八九'


def cn_num(n):
    """1~99 转中文数字，用于「踏破十五层秘境」这类文案。"""
    if n < 10:
        return _CN_DIGITS[n]
    if n < 20:
        return '十' + (_CN_DIGITS[n % 10] if n % 10 else '')
    if n < 100:
        return _CN_DIGITS[n // 10] + '十' + (_CN_DIGITS[n % 10] if n % 10 else '')
    return str(n)


class TalentScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0
        self.talents = []
        self.cards = []
        self.sel = 0                      # 键盘选中项：0~2 为卡牌，3 为「跳过」
        self.using_keys = False           # 最近一次操作是键盘时，不再叠加鼠标悬停高亮
        self.buttons = [Button((540, 606, 200, 48), '跳过（不取）', self.skip, 18)]

    def on_enter(self, **kwargs):
        run = self.game.run
        self.talents = run.offer_talents() if run else []
        gap = 330
        start = WIDTH // 2 - gap
        self.cards = [pygame.Rect(start + i * gap - 150, 190, 300, 372) for i in range(3)]
        self.sel = 0
        self.using_keys = False

    def skip(self):
        self.game.goto('dungeon')

    def activate(self, idx):
        if idx < len(self.talents):
            self.choose(self.talents[idx])
        else:
            self.skip()

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.using_keys = False
        super().handle_event(event)
        if event.type == pygame.KEYDOWN:
            self.using_keys = True
            total = len(self.talents) + 1
            if total <= 1:
                return
            if event.key in (pygame.K_a, pygame.K_LEFT):
                self.sel = (self.sel - 1) % total
            elif event.key in (pygame.K_d, pygame.K_RIGHT):
                self.sel = (self.sel + 1) % total
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.activate(self.sel)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self.cards):
                if rect.collidepoint(event.pos) and i < len(self.talents):
                    self.choose(self.talents[i])
                    return

    def choose(self, talent):
        run = self.game.run
        if run:
            run.add_talent(talent)
        self.game.notify(f'获得机缘【{talent["name"]}】：{talent["desc"]}', QI_CYAN, 3)
        self.game.goto('dungeon')

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        surf.blit(build_dark_panel_bg(), (0, 0))
        draw_text(surf, '机 缘 抉 择', (WIDTH // 2, 78), 40, GOLD, True, center=True)
        draw_text(surf, '秘境之中偶得残卷，可参悟其中一式（本局有效）',
                  (WIDTH // 2, 132), 17, TEXT_DIM, center=True)

        mouse = mouse_pos()
        for i, rect in enumerate(self.cards):
            if i >= len(self.talents):
                continue
            t = self.talents[i]
            hover = rect.collidepoint(mouse) and not self.using_keys
            picked = (i == self.sel)
            lift = -8 if hover else 0
            r = rect.move(0, lift)
            s = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(s, (32, 38, 54, 240), s.get_rect(), border_radius=14)
            if picked:
                border, bw = (255, 226, 150), 4
            else:
                border, bw = (GOLD if hover else GOLD_DIM), (3 if hover else 2)
            pygame.draw.rect(s, (*border, 245), s.get_rect(),
                             width=bw, border_radius=14)
            surf.blit(s, r.topleft)

            # 顶部光晕
            glow = pygame.Surface((r.width, 160), pygame.SRCALPHA)
            for k in range(14):
                pygame.draw.circle(glow, (220, 190, 110, 5),
                                   (r.width // 2, 62), 26 + k * 4)
            surf.blit(glow, (r.x, r.y + 20))

            # 图标
            cx, cy = r.centerx, r.y + 92
            ang = self.t * 0.8 + i
            pts = []
            for k in range(4):
                a = ang + k * math.pi / 2
                pts.append((cx + math.cos(a) * 34, cy + math.sin(a) * 34))
            pygame.draw.polygon(surf, (230, 205, 140), pts, 2)
            pygame.draw.circle(surf, (250, 232, 180), (cx, cy), 9)

            draw_text(surf, t['name'], (cx, r.y + 178), 34, GOLD, True, center=True)
            draw_text(surf, t['desc'], (cx, r.y + 232), 19, TEXT, center=True)
            draw_text(surf, '点击参悟', (cx, r.y + 310), 16,
                      QI_CYAN if hover else TEXT_DIM, center=True)

        for b in self.buttons:
            b.draw(surf)
            if self.sel >= len(self.talents):     # 键盘选中「跳过」时加一圈金边
                pygame.draw.rect(surf, (255, 226, 150), b.rect.inflate(10, 10), 2,
                                 border_radius=10)


class ShopScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.buttons = [Button((60, 650, 200, 44), '返回洞府', self.back, 18)]
        self.rows = []
        self.buy_buttons = []
        self.build()

    def build(self):
        ids = list(ITEMS)
        self.buy_buttons = []
        x0, y0 = 60, 150
        for i, iid in enumerate(ids):
            col = i % 3
            row = i // 3
            x = x0 + col * 392
            y = y0 + row * 118
            btn = Button((x + 262, y + 26, 88, 40), '购买', None, 16)
            btn.item_id = iid
            btn.callback = (lambda iid=iid: self.do_buy(iid))
            self.buy_buttons.append(btn)
            self.rows.append((iid, x, y))

    def back(self):
        self.game.goto('cultivation')

    def do_buy(self, iid):
        ok, msg = buy(self.game.player, iid)
        self.game.notify(msg, QI_CYAN if ok else (220, 130, 120))
        if ok:
            self.game.save()

    def handle_event(self, event):
        for b in self.buy_buttons:
            if b.handle_event(event):
                return
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surf):
        surf.blit(build_dark_panel_bg(), (0, 0))
        p = self.game.player
        draw_text(surf, '坊 市', (60, 44), 36, GOLD, True)
        draw_text(surf, '修士以灵石易物，丹药护身，法宝助力', (60, 92), 16, TEXT_DIM)
        draw_text_right(surf, f'灵石：{p.lingshi}', (WIDTH - 60, 50), 22, (240, 220, 150))
        draw_text_right(surf, f'气血 {int(p.hp * 100)}%    灵力 {int(p.mp * 100)}%',
                        (WIDTH - 60, 88), 15, TEXT_DIM)

        for iid, x, y in self.rows:
            item = ITEMS[iid]
            rect = pygame.Rect(x, y, 366, 92)
            draw_panel(surf, rect, alpha=200, radius=8)
            color = (230, 200, 130) if item['type'] != 'potion' else (150, 210, 200)
            name_w = get_font(20, True).size(item['name'])[0]
            draw_text(surf, item['name'], (x + 16, y + 10), 20, color, True)
            draw_text(surf, TYPE_CN[item['type']], (x + 24 + name_w, y + 14),
                      13, TEXT_DIM)
            draw_text(surf, item['desc'], (x + 16, y + 40), 13, TEXT_DIM)
            draw_text(surf, f'{item["price"]} 灵石', (x + 16, y + 62), 15, (240, 216, 150))

        for b in self.buy_buttons:
            iid = b.item_id
            b.enabled = self.game.player.lingshi >= ITEMS[iid]['price']
            b.draw(surf)
        for b in self.buttons:
            b.draw(surf)


class BagScene(Scene):
    PAGE_SIZE = 7

    def __init__(self, game):
        super().__init__(game)
        self.buttons = [Button((60, 672, 200, 40), '返回洞府', self.back, 18)]
        self.item_buttons = []
        self.page = 0
        self.pages = 1
        self.pager = [
            Button((80, 626, 110, 36), '‹ 上一页', self.prev_page, 15),
            Button((506, 626, 110, 36), '下一页 ›', self.next_page, 15),
        ]

    def prev_page(self):
        if self.page > 0:
            self.page -= 1
            self.rebuild()

    def next_page(self):
        if self.page < self.pages - 1:
            self.page += 1
            self.rebuild()

    def back(self):
        self.game.goto('cultivation')

    def on_enter(self, **kwargs):
        self.rebuild()

    def rebuild(self):
        p = self.game.player
        self.item_buttons = []
        ids = [i for i in p.bag if p.bag[i] > 0]
        self.pages = max(1, (len(ids) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.page = max(0, min(self.page, self.pages - 1))
        start = self.page * self.PAGE_SIZE
        y = 160
        for iid in ids[start:start + self.PAGE_SIZE]:
            item = ITEMS.get(iid)
            if not item:
                continue
            label = '装备' if item['type'] != 'potion' else '使用'
            if iid == 'fuhuo':
                label = '留着'
            btn = Button((496, y + 10, 112, 40), label, None, 16)
            btn.item_id = iid
            btn.callback = (lambda iid=iid: self.use(iid))
            self.item_buttons.append(btn)
            if item['type'] == 'weapon':
                fb = Button((386, y + 10, 96, 40), '融合', None, 15)
                fb.item_id = iid
                fb.enabled = p.fusion_ready(iid)
                fb.callback = (lambda iid=iid: self.fuse(iid))
                self.item_buttons.append(fb)
            y += 66

    def fuse(self, iid):
        p = self.game.player
        ok, star = p.fuse(iid)
        if ok:
            self.game.notify(f'【{item_name(iid)}】融合成功，升至 {star} 星'
                             f'（攻击加成 +{int(star * 30)}%）', GOLD)
            self.game.save()
        else:
            self.game.notify('融合失败：需 3 把同名武器，或已满 3 星', (220, 130, 120))
        self.rebuild()

    def use(self, iid):
        p = self.game.player
        item = ITEMS[iid]
        if item['type'] != 'potion':
            old = p.equip(iid)
            msg = f'已装备【{item["name"]}】'
            if old:
                msg += f'，替换下【{item_name(old)}】'
            self.game.notify(msg, GOLD)
        else:
            msg = p.use_item(iid)
            self.game.notify(msg, QI_CYAN)
        self.rebuild()
        self.game.save()

    def handle_event(self, event):
        for b in self.item_buttons:
            if b.handle_event(event):
                return
        for b in self.pager:
            if b.handle_event(event):
                return
        for b in self.buttons:
            b.handle_event(event)

    def draw(self, surf):
        surf.blit(build_dark_panel_bg(), (0, 0))
        p = self.game.player
        draw_text(surf, '背 包 与 法 宝', (60, 44), 36, GOLD, True)
        draw_text(surf, '丹药点了即用，法宝点击即装备；武器 3 把同名可融合升星', (60, 92), 16, TEXT_DIM)
        draw_text_right(surf, f'灵石 {p.lingshi}', (WIDTH - 60, 50), 20, (240, 220, 150))
        draw_text(surf, f'气血 {int(p.hp * 100)}%   灵力 {int(p.mp * 100)}%',
                  (60, 120), 15, TEXT_DIM)

        ids = [i for i in p.bag if p.bag[i] > 0]
        if not ids:
            draw_text(surf, '行囊空空，去坊市逛逛吧', (376, 320), 22, TEXT_DIM, center=True)

        y = 160
        start = self.page * self.PAGE_SIZE
        for iid in ids[start:start + self.PAGE_SIZE]:
            item = ITEMS.get(iid)
            if not item:
                continue
            rect = pygame.Rect(80, y, 536, 60)
            draw_panel(surf, rect, alpha=190, radius=8)
            star = p.star_of(iid) if item['type'] == 'weapon' else 0
            title = item['name'] + ((' ' + '★' * star) if star else '')
            draw_text(surf, title, (98, y + 10), 20,
                      (230, 200, 130) if item['type'] != 'potion' else (150, 210, 200), True)
            draw_text(surf, f'×{p.bag[iid]}', (250, y + 16), 15, TEXT_DIM)
            draw_text(surf, item['desc'], (98, y + 36), 13, TEXT_DIM)
            y += 66
        for b in self.item_buttons:
            b.draw(surf)

        # 分页
        self.pager[0].enabled = self.page > 0
        self.pager[1].enabled = self.page < self.pages - 1
        for b in self.pager:
            b.draw(surf)
        draw_text(surf, f'{self.page + 1} / {self.pages} 页', (348, 632), 15,
                  TEXT_DIM, center=True)

        # 已装备
        px = 700
        draw_panel(surf, pygame.Rect(px, 160, 500, 300), alpha=200)
        draw_text(surf, '当 前 法 宝', (px + 20, 174), 18, GOLD, True)
        slot_cn = {'weapon': '武器', 'armor': '护甲',
                   'accessory': '饰品', 'boots': '鞋子'}
        yy = 212
        for slot in ARTIFACT_SLOTS:
            iid = p.equipped.get(slot)
            draw_text(surf, f'{slot_cn[slot]}', (px + 24, yy), 16, TEXT_DIM)
            if iid:
                txt = item_name(iid)
                star = p.star_of(iid) if slot == 'weapon' else 0
                if star:
                    txt += ' ' + '★' * star
            else:
                txt = '空'
            draw_text(surf, txt, (px + 110, yy - 2), 20,
                      TEXT if iid else (100, 104, 118), True)
            yy += 42
        draw_text(surf, f'攻击 {p.atk()}    防御 {p.def_()}   气血 {p.max_hp()}',
                  (px + 24, 372), 15, TEXT_DIM)
        draw_text(surf, f'身法 {p.spd()}    灵力上限 {p.max_mp()}',
                  (px + 24, 396), 15, TEXT_DIM)

        for b in self.buttons:
            b.draw(surf)


class ResultScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.win = True
        self.bonus = 0
        self.lost = 0
        self.buttons = [Button((WIDTH // 2 - 120, 520, 240, 56), '返回洞府', self.back, 20)]
        self.t = 0.0

    def on_enter(self, win=True, bonus=0, lost_lingshi=0, **kwargs):
        self.win = win
        self.bonus = bonus
        self.lost = lost_lingshi
        self.t = 0.0

    def back(self):
        self.game.run = None
        self.game.goto('cultivation')

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        surf.blit(build_dark_panel_bg(), (0, 0))
        p = self.game.player
        if self.win:
            draw_text(surf, '秘 境 通 关', (WIDTH // 2, 168), 54, GOLD, True, center=True)
            draw_text(surf, f'你已踏破{cn_num(config.DUNGEON_LAYERS)}层秘境，剑气所至，万魔辟易',
                      (WIDTH // 2, 236), 19, TEXT, center=True)
            lines = [
                f'通关奖励：{self.bonus} 灵石',
                f'当前境界：{p.realm_name()}    灵石：{p.lingshi}',
                f'累计击杀：{p.records["kills"]}    最高层数：{p.records["max_layer"]}',
            ]
        else:
            draw_text(surf, '秘 境 止 步', (WIDTH // 2, 168), 54, (220, 110, 100), True, center=True)
            draw_text(surf, '道心未稳，被秘境之力逐出', (WIDTH // 2, 236), 19, TEXT, center=True)
            lines = [
                f'损失灵石：{self.lost}',
                f'当前境界：{p.realm_name()}    灵石：{p.lingshi}',
                f'最高层数：{p.records["max_layer"]}    击杀：{p.records["kills"]}',
            ]
        y = 320
        for line in lines:
            draw_text(surf, line, (WIDTH // 2, y), 20, TEXT_DIM, center=True)
            y += 44
        for b in self.buttons:
            b.draw(surf)