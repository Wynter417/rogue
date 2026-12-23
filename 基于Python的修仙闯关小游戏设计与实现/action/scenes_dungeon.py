# -*- coding: utf-8 -*-
"""scenes_dungeon.py —— 秘境路线图：选择并推进节点"""
import math
import random

import pygame

import config
from backdrop import build_map, build_vignette
from scene_base import Scene
from settings import (GOLD, GOLD_DIM, HEIGHT, PANEL, QI_CYAN, TEXT, TEXT_DIM,
                      WIDTH, draw_text, mouse_pos)
from ui import Button, buff_tokens, draw_bar, draw_panel, wrap_buffs

NODE_ICON_COLOR = {
    'battle': (208, 128, 96),
    'elite': (196, 96, 132),
    'boss': (226, 120, 90),
    'chest': (226, 192, 108),
    'shrine': (140, 210, 220),
    'rest': (130, 200, 150),
}

NODE_NAMES = dict(config.NODE_NAMES)
NODE_NAMES['boss'] = '守关 · 魔物盘踞'


def draw_node_icon(surf, kind, center, color, size=34):
    cx, cy = center
    s = size
    if kind in ('battle', 'elite'):
        for d in (-1, 1):
            pygame.draw.line(surf, color, (cx - s * 0.5 * d, cy - s * 0.6),
                             (cx + s * 0.5 * d, cy + s * 0.6), max(2, s // 9))
        pygame.draw.line(surf, color, (cx - s * 0.6, cy + s * 0.35),
                         (cx + s * 0.6, cy + s * 0.35), max(2, s // 10))
    elif kind == 'boss':
        pts = [(cx - s * 0.7, cy - s * 0.25), (cx - s * 0.7, cy + s * 0.55),
               (cx + s * 0.7, cy + s * 0.55), (cx + s * 0.7, cy - s * 0.25),
               (cx + s * 0.35, cy + s * 0.05), (cx, cy - s * 0.4),
               (cx - s * 0.35, cy + s * 0.05)]
        pygame.draw.polygon(surf, color, pts, max(2, s // 10))
    elif kind == 'chest':
        body = pygame.Rect(cx - s * 0.65, cy - s * 0.2, s * 1.3, s * 0.85)
        pygame.draw.rect(surf, color, body, max(2, s // 10), border_radius=4)
        pygame.draw.line(surf, color, (cx, cy - s * 0.2), (cx, cy + s * 0.65), max(2, s // 10))
        pygame.draw.arc(surf, color, (cx - s * 0.65, cy - s * 0.75, s * 1.3, s * 1.0),
                        0, math.pi, max(2, s // 10))
    elif kind == 'shrine':
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = s * (0.8 if i % 2 == 0 else 0.34)
            pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
        pygame.draw.polygon(surf, color, pts, max(2, s // 12))
    elif kind == 'rest':
        pygame.draw.circle(surf, color, (cx, cy + s * 0.15), int(s * 0.55), max(2, s // 10))
        pygame.draw.polygon(surf, color, [(cx, cy - s * 0.75), (cx - s * 0.42, cy + s * 0.1),
                                         (cx + s * 0.42, cy + s * 0.1)])


class DungeonScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.t = 0.0
        self.buttons = [
            Button((430, 578, 250, 56), '前  进', self.advance, 22),
            Button((700, 578, 190, 56), '离开秘境', self.leave, 20),
        ]
        self.reset_timer = 0.0
        self.sel = 0
        self.node_rects = []
        self.prompt = None
        self.prompt_buttons = []

    def on_enter(self, resume=None, **kwargs):
        self.t = 0.0
        self.sel = 0
        self.prompt = resume
        self.prompt_buttons = []
        if resume:
            self.prompt_buttons = [
                Button((420, 438, 210, 56), '继续秘境', self.confirm_resume, 20),
                Button((652, 438, 210, 56), '重新开始', self.confirm_new, 20),
            ]

    def confirm_resume(self):
        data = self.prompt
        self.prompt = None
        self.prompt_buttons = []
        self.game.resume_run(data)

    def confirm_new(self):
        self.prompt = None
        self.prompt_buttons = []
        self.game.start_new_run()

    @property
    def run(self):
        return self.game.run

    def move_sel(self, step):
        nodes = self.run.nodes if self.run else []
        if not nodes:
            return
        self.sel = (self.sel + step) % len(nodes)

    def handle_event(self, event):
        if self.prompt:
            for b in self.prompt_buttons:
                if b.handle_event(event):
                    return
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.move_sel(-1)
                return
            if event.key in (pygame.K_RIGHT, pygame.K_d):
                self.move_sel(1)
                return
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.advance()
                return
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, idx in self.node_rects:
                if rect.collidepoint(event.pos):
                    self.sel = idx
                    return
        super().handle_event(event)

    def advance(self):
        run = self.run
        if run is None:
            self.game.goto('cultivation')
            return
        nodes = run.nodes
        if not nodes:
            run.advance()
            if run.finished:
                self.finish_run()
            return
        # 把玩家选中的节点挪到队首，后续战斗/宝箱都按队首结算
        self.sel = max(0, min(self.sel, len(nodes) - 1))
        if self.sel:
            run.nodes.insert(0, run.nodes.pop(self.sel))
            self.sel = 0
        node = run.next_node()
        if node is None:
            run.advance()
            if run.finished:
                self.finish_run()
            return
        if node in ('battle', 'elite', 'boss'):
            self.game.start_battle(node)
        else:
            if node == 'chest':
                msg = run.open_chest()
            elif node == 'shrine':
                msg = run.shrine()
            else:
                msg = run.rest()
            run.pop_node()
            run.advance()
            self.game.notify(msg, QI_CYAN, 3.2)
            if run.finished:
                self.finish_run()

    def finish_run(self):
        run = self.run
        self.game.pending_run = None
        if run.result == 'clear':
            bonus = run.on_clear()
            self.game.goto('result', win=True, bonus=bonus)
        else:
            self.game.goto('result', win=False, lost_lingshi=0)

    def leave(self):
        run = self.game.run
        if run is not None and not run.finished and not run.result:
            self.game.pending_run = run.to_dict()
            self.game.save()          # 离开秘境时写盘，下次可继续
            self.game.notify('进度已保存，下次进入秘境可继续', (140, 210, 200), 3.0)
        else:
            self.game.notify('你收剑归山，此次秘境探索暂告一段落', TEXT_DIM)
        self.game.run = None
        self.game.goto('cultivation')

    def draw_prompt(self, surf):
        """「发现未完成的秘境进度」弹窗。"""
        data = self.prompt or {}
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 14, 190))
        surf.blit(dim, (0, 0))
        panel = pygame.Rect(330, 232, 620, 300)
        draw_panel(surf, panel, alpha=238)
        draw_text(surf, '发现未完成的秘境进度', (WIDTH // 2, 264), 27, GOLD, True, center=True)
        layer = int(data.get('layer', 1))
        nodes = len(data.get('nodes', []) or [])
        talents = len(data.get('talent_names', []) or [])
        hp = float(data.get('hp', 1.0))
        mp = float(data.get('mp', 1.0))
        draw_text(surf, f'第 {layer} 层 / 共 {config.DUNGEON_LAYERS} 层　·　剩余 {nodes} 个节点',
                  (WIDTH // 2, 316), 19, TEXT, center=True)
        draw_text(surf, f'局内增益 {talents} 项　·　气血 {int(hp * 100)}%　·　灵力 {int(mp * 100)}%',
                  (WIDTH // 2, 350), 18, QI_CYAN, center=True)
        draw_text(surf, '继续：接着上次的层数与增益打下去', (WIDTH // 2, 392), 15, TEXT_DIM, center=True)
        draw_text(surf, '重新开始：清掉旧进度，从第 1 层重来', (WIDTH // 2, 414), 15, TEXT_DIM, center=True)
        for b in self.prompt_buttons:
            b.draw(surf)

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        surf.blit(build_map(), (0, 0))
        surf.blit(build_vignette(), (0, 0))
        if self.prompt:
            self.draw_prompt(surf)
            return
        run = self.run
        if run is None:
            draw_text(surf, '当前没有进行中的秘境', (WIDTH // 2, 300), 26, TEXT, center=True)
            return
        p = self.game.player

        # 顶部信息
        draw_text(surf, f'秘境探索 · 第 {run.layer} 层 / 共 {config.DUNGEON_LAYERS} 层',
                  (60, 46), 30, GOLD, True)
        draw_text(surf, f'{p.realm_name()}    灵石 {p.lingshi}    击杀 {p.records["kills"]}',
                  (62, 90), 16, TEXT_DIM)

        # 层数进度点（Boss 层用菱形标出）
        gap = 30
        for i in range(config.DUNGEON_LAYERS):
            lv = i + 1
            cx = 62 + i * gap
            cy = 132
            done = lv < run.layer
            cur = lv == run.layer
            is_boss = lv in config.BOSS_LAYERS
            if cur:
                color = GOLD
            elif is_boss:
                color = (150, 96, 92) if done else (206, 112, 100)
            else:
                color = (120, 140, 150) if done else (62, 68, 82)
            r = 8 if cur else 5
            if is_boss:
                pts = [(cx, cy - r - 1), (cx + r + 1, cy), (cx, cy + r + 1), (cx - r - 1, cy)]
                pygame.draw.polygon(surf, color, pts)
            else:
                pygame.draw.circle(surf, color, (cx, cy), r)
            if i < config.DUNGEON_LAYERS - 1:
                pygame.draw.line(surf, (78, 84, 98), (cx + 9, cy), (cx + gap - 9, cy), 2)

        # 节点卡片
        nodes = run.nodes
        n = len(nodes)
        gap = 268
        start_x = WIDTH // 2 - (n - 1) * gap // 2
        self.sel = max(0, min(self.sel, max(0, n - 1)))
        self.node_rects = []
        mouse = mouse_pos()
        for i, node in enumerate(nodes):
            rect = self.draw_node_card(surf, node, (start_x + i * gap, 330),
                                       active=(i == self.sel),
                                       hover=(i != self.sel), last=(i == n - 1),
                                       mouse=mouse)
            self.node_rects.append((rect, i))

        # 玩家状态
        panel = pygame.Rect(952, 452, 296, 208)
        draw_panel(surf, panel, alpha=200)
        draw_text(surf, '出 战 状 态', (972, 466), 17, GOLD, True)
        draw_text(surf, f'气血 {int(p.hp * 100)}%', (972, 496), 15, TEXT_DIM)
        draw_bar(surf, pygame.Rect(972, 518, 256, 12), p.hp, (200, 80, 80))
        draw_text(surf, f'灵力 {int(p.mp * 100)}%', (972, 540), 15, TEXT_DIM)
        draw_bar(surf, pygame.Rect(972, 562, 256, 12), p.mp, (96, 150, 226))
        draw_text(surf, f'攻击 {p.atk()}   防御 {p.def_()}', (972, 586), 15, TEXT_DIM)
        tokens = buff_tokens(run.talent_names) if run and run.talent_names else ['暂无']
        draw_text(surf, '局内增益：', (972, 602), 14, (120, 160, 168))
        for i, line in enumerate(wrap_buffs(tokens, 176, 14, max_lines=3)):
            draw_text(surf, line, (1046, 602 + i * 18), 14, QI_CYAN)

        # 提示
        if nodes:
            draw_text(surf, '点击卡片选择路线 · ←/→ 或 A/D 切换 · 回车前进',
                      (640, 528), 17, TEXT_DIM, center=True)
        else:
            draw_text(surf, '本层已探完，点「前进」继续深入', (640, 528), 17, TEXT_DIM, center=True)

        for b in self.buttons:
            b.draw(surf)

    def draw_node_card(self, surf, node, center, active, hover=False, last=False, mouse=(0, 0)):
        w, h = 208, 190
        rect = pygame.Rect(center[0] - w // 2, center[1] - h // 2, w, h)
        on_mouse = rect.collidepoint(mouse)
        alpha = 235 if active else (200 if on_mouse else 150)
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (26, 30, 44, alpha), s.get_rect(), border_radius=12)
        border = GOLD if active else ((150, 136, 92) if on_mouse else (74, 80, 96))
        pygame.draw.rect(s, (*border, alpha), s.get_rect(), width=2 if (active or on_mouse) else 1,
                         border_radius=12)
        surf.blit(s, rect.topleft)
        color = NODE_ICON_COLOR.get(node, TEXT)
        draw_node_icon(surf, node, (center[0], center[1] - 34), color, 42)
        name = NODE_NAMES.get(node, '未知节点').split(' · ')
        draw_text(surf, name[0], (center[0], center[1] + 30), 24, TEXT if active else TEXT_DIM,
                  True, center=True)
        sub = name[1] if len(name) > 1 else ''
        draw_text(surf, sub, (center[0], center[1] + 62), 15, TEXT_DIM, center=True)
        if active:
            pulse = 0.5 + 0.5 * math.sin(self.t * 3)
            pygame.draw.circle(surf, (GOLD[0], GOLD[1], GOLD[2]),
                               (center[0], rect.bottom + 16), int(3 + pulse * 4))
            draw_text(surf, '已选', (center[0], rect.top - 14), 14, GOLD, center=True)
        # 连接线
        if not last:
            pygame.draw.line(surf, (90, 96, 112), (rect.right, center[1]),
                             (rect.right + 60, center[1]), 2)
        return rect