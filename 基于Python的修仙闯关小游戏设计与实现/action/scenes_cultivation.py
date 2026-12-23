# -*- coding: utf-8 -*-
"""scenes_cultivation.py —— 主界面：打坐修炼、境界突破、进入秘境"""
import math
import random
import time

import pygame

import config
from backdrop import build_sky, build_vignette
from effects import QiOrb, FloatingText
from scene_base import Scene
from settings import (GOLD, GOLD_DIM, HEIGHT, PANEL, QI_CYAN, TEXT, TEXT_DIM,
                      WHITE, WIDTH, draw_text, draw_text_right)
from ui import Button, draw_bar, draw_panel

# 在线自动修炼的速度系数：调小后修为增长更慢，需要靠打坐/丹药加速
IDLE_RATE = 0.35


class CultivationScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0
        self.orbs = [QiOrb(WIDTH, HEIGHT) for _ in range(46)]
        self.spark_t = 0.0
        self.floaters = []
        self.last_realm = None

        bx1, bx2 = 764, 1016
        by = 486
        self.buttons = [
            Button((bx1, by, 236, 52), '打坐修炼（60秒×3）', self.do_meditate, 18),
            Button((bx2, by, 208, 52), '突破境界', self.do_breakthrough, 18),
            Button((bx1, by + 66, 236, 52), '进入秘境', self.enter_dungeon, 18),
            Button((bx2, by + 66, 208, 52), '坊市', lambda: self.game.goto('shop'), 18),
            Button((bx1, by + 132, 236, 52), '背包与法宝', lambda: self.game.goto('bag'), 18),
            Button((bx2, by + 132, 208, 52), '保存进度', self.do_save, 18),
            Button((62, 150, 132, 34), '新建存档', self.ask_new_save, 15),
        ]
        self.confirm_new = False
        self.confirm_buttons = [
            Button((400, 402, 196, 50), '确定新建', self.do_new_save, 19),
            Button((616, 402, 196, 50), '取消', self.cancel_new, 19),
        ]
        self.last_realm = self.game.player.realm_name()

    # ---------------- 新建存档 ----------------
    def ask_new_save(self):
        self.confirm_new = True

    def cancel_new(self):
        self.confirm_new = False

    def do_new_save(self):
        self.confirm_new = False
        ok, bak = self.game.new_save()
        if ok:
            self.last_realm = self.game.player.realm_name()
            msg = '已新建存档，从头开始修行'
            if bak:
                msg += f'（旧存档已备份为 {bak}）'
            self.game.notify(msg, QI_CYAN, 4.0)
        else:
            self.game.notify('新建存档失败：旧存档备份不成功', (220, 120, 120))

    def handle_event(self, event):
        if self.confirm_new:
            for b in self.confirm_buttons:
                if b.handle_event(event):
                    return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.confirm_new = False
            return
        super().handle_event(event)

    # ---------------- 交互 ----------------
    def do_meditate(self):
        p = self.game.player
        if time.time() < p.meditate_until:
            self.game.notify('已在打坐中，静心凝神……', QI_CYAN)
            return
        p.meditate_until = time.time() + config.MEDITATE_SECONDS
        self.game.notify(f'入定打坐，修炼速度 ×{config.MEDITATE_MULTI}，持续 {config.MEDITATE_SECONDS} 秒', QI_CYAN)

    def do_breakthrough(self):
        p = self.game.player
        if not p.can_breakthrough():
            self.game.notify('修为未至九重圆满，尚不可强行突破', (220, 170, 150))
            return
        ok, msg = p.do_breakthrough()
        self.game.notify(msg, GOLD if ok else (220, 130, 120))
        if ok:
            self.game.shake(6, 0.3)

    def enter_dungeon(self):
        p = self.game.player
        p.hp = 1.0
        p.mp = 1.0
        self.game.start_dungeon()

    def do_save(self):
        ok = self.game.save()
        self.game.notify('进度已保存' if ok else '保存失败', QI_CYAN if ok else (220, 120, 120))

    # ---------------- 更新 ----------------
    def update(self, dt):
        self.t += dt
        p = self.game.player
        gain = p.cultivation_speed() * IDLE_RATE * dt
        p.gain(gain)
        for orb in self.orbs:
            orb.update(dt)

        if p.realm_name() != self.last_realm:
            self.last_realm = p.realm_name()
            self.game.notify(f'修为精进，境界提升至 {p.realm_name()}！', GOLD)
            self.floaters.append(FloatingText(400, 400, '境界提升', GOLD, 30, -40, 1.6))

        meditating = time.time() < p.meditate_until
        self.spark_t += dt
        rate = 12 if meditating else 4
        if self.spark_t > 1.0 / rate:
            self.spark_t = 0
            ang = random.uniform(0, math.tau)
            rad = random.uniform(34, 96)
            x = 400 + math.cos(ang) * rad
            y = 528 + math.sin(ang) * rad * 0.35
            self.floaters.append(FloatingText(x, y, '+%d' % max(1, int(gain * 12)),
                                              QI_CYAN, 14, -44, 0.85))

        self.floaters = [f for f in self.floaters if f.update(dt)]
        self.game.save_timer += dt

    # ---------------- 绘制 ----------------
    def draw(self, surf):
        surf.blit(build_sky(), (0, 0))
        surf.blit(build_vignette(), (0, 0))
        p = self.game.player
        meditating = time.time() < p.meditate_until

        # 灵气光点
        for orb in self.orbs:
            orb.draw(surf)

        # 打坐光环
        cx, cy = 400, 552
        ring = pygame.Surface((360, 150), pygame.SRCALPHA)
        pulse = 0.5 + 0.5 * math.sin(self.t * 2)
        for i in range(4):
            rw = int(110 + i * 26 + pulse * 8)
            rh = int(30 + i * 8)
            pygame.draw.ellipse(ring, (QI_CYAN[0], QI_CYAN[1], QI_CYAN[2], 26 - i * 5),
                                (180 - rw, 75 - rh, rw * 2, rh * 2), 2)
        surf.blit(ring, (cx - 180, cy - 75))

        # 主角（站着吐纳 / 打坐时盘膝入定）
        bob = math.sin(self.t * 2.2) * (1.2 if meditating else 3)
        glow = 40 + (30 * pulse if meditating else 0)
        aura_y = cy - (152 if meditating else 190)
        aura = pygame.Surface((260, 260), pygame.SRCALPHA)
        for i in range(6):
            pygame.draw.circle(aura, (140, 230, 220, 8), (130, 130), glow + i * 6)
        surf.blit(aura, (cx - 130, aura_y))
        pose = 'meditate' if meditating else 'idle'
        img = self.game.player_images.get(pose) or self.game.player_images['idle']
        if meditating:
            # 入定时随呼吸轻微起伏
            bh = max(1, int(img.get_height() * (1 + 0.012 * math.sin(self.t * 1.9))))
            img = pygame.transform.scale(img, (img.get_width(), bh))
        rect = img.get_rect(midbottom=(cx, int(cy + 8 + bob)))
        surf.blit(img, rect)

        # 打坐时的剑光
        if meditating:
            k = (self.t * 0.6) % 1.0
            arc = pygame.Surface((220, 220), pygame.SRCALPHA)
            pygame.draw.arc(arc, (200, 250, 245, int(90 * (1 - k))),
                            (20, 20, 180, 180), 0.4 + k * 3, 1.4 + k * 3, 3)
            surf.blit(arc, (cx - 110, cy - 160))

        # 标题
        draw_text(surf, '修 仙 · 放 置 秘 境', (60, 46), 34, GOLD, True)
        draw_text(surf, '动作秘境版 · 打坐养气，挥剑入局', (62, 92), 17, TEXT_DIM)
        draw_text(surf, f'最高探索：第 {p.records["max_layer"]} 层    击杀 {p.records["kills"]}', (62, 118), 15, TEXT_DIM)

        self.draw_panel(surf, meditating)
        for f in self.floaters:
            f.draw(surf)
        for b in self.buttons:
            b.draw(surf)

        if self.confirm_new:
            self.draw_confirm(surf)

        # 打坐倒计时
        if meditating:
            left = max(0, int(p.meditate_until - time.time()))
            draw_text(surf, f'入定中 {left:02d}s  ·  修炼 ×{config.MEDITATE_MULTI}',
                      (400, 640), 18, QI_CYAN, center=True)

    def draw_confirm(self, surf):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 160))
        surf.blit(overlay, (0, 0))
        box = pygame.Rect(360, 280, 560, 200)
        draw_panel(surf, box, alpha=240)
        draw_text(surf, '新 建 存 档', (640, 306), 26, GOLD, True, center=True)
        draw_text(surf, '将清空当前进度：境界、修为、灵石、法宝、战绩', (640, 348), 17, TEXT,
                  center=True)
        draw_text(surf, '旧存档会自动备份成「存档_备份_时间.json」，可手动找回', (640, 374), 15,
                  TEXT_DIM, center=True)
        for b in self.confirm_buttons:
            b.draw(surf)

    def draw_panel(self, surf, meditating):
        p = self.game.player
        panel = pygame.Rect(736, 96, 504, 580)
        draw_panel(surf, panel, alpha=205)

        draw_text(surf, p.realm_name(), (764, 118), 28, GOLD, True)
        draw_text_right(surf, '战力：%d' % int(p.atk() * 1.6 + p.def_() * 1.2 + p.max_hp() * 0.12),
                        (1222, 128), 14, TEXT_DIM)

        req = config.realm_req(p.realm, min(p.sub + 1, config.SUB_LEVELS - 1))
        cur = p.cultivation
        prev = config.realm_req(p.realm, p.sub) if p.sub > 0 else 0
        ratio = 1.0 if p.can_breakthrough() else (
            0 if req <= prev else (cur - prev) / (req - prev))
        draw_bar(surf, pygame.Rect(764, 160, 448, 18), ratio, QI_CYAN)
        draw_text(surf, f'修为 {int(cur)} / {int(req)}', (764, 184), 15, TEXT_DIM)
        draw_text_right(surf, f'气血 {int(p.hp * 100)}%    灵石 {p.lingshi}', (1222, 184), 15, TEXT_DIM)

        # 属性四格
        stats = [
            ('攻击', str(p.atk())), ('防御', str(p.def_())),
            ('气血', str(p.max_hp())), ('灵力', str(p.max_mp())),
        ]
        for i, (k, v) in enumerate(stats):
            x = 764 + (i % 2) * 232
            y = 218 + (i // 2) * 52
            box = pygame.Rect(x, y, 216, 44)
            s = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.rect(s, (24, 28, 42, 180), s.get_rect(), border_radius=6)
            surf.blit(s, box.topleft)
            draw_text(surf, k, (x + 14, y + 12), 15, TEXT_DIM)
            draw_text_right(surf, v, (box.right - 16, y + 11), 20, TEXT, True)

        # 装备
        from items import ARTIFACT_SLOTS, item_name
        slot_name = {'weapon': '武器', 'armor': '护甲',
                     'accessory': '饰品', 'boots': '鞋子'}
        y = 328
        draw_text(surf, '随身法宝', (764, y), 16, GOLD)
        y += 26
        for slot in ARTIFACT_SLOTS:
            iid = p.equipped.get(slot)
            text = item_name(iid) if iid else '—— 空 ——'
            if iid and slot == 'weapon':
                star = p.star_of(iid)
                if star:
                    text += ' ' + '★' * star
            draw_text(surf, f'{slot_name[slot]}：{text}', (764, y), 15,
                      TEXT if iid else (110, 116, 132))
            y += 22

        # 战绩
        draw_text(surf, f'击杀 {p.records["kills"]}    突破 {p.records["breakthroughs"]} 次',
                  (764, 452), 15, TEXT_DIM)

        # 状态
        state = '打坐入定中' if meditating else '吐纳修炼中'
        draw_text(surf, '状态：' + state, (1016, 452), 15, QI_CYAN if meditating else TEXT_DIM)