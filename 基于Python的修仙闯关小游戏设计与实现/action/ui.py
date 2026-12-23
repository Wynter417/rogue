# -*- coding: utf-8 -*-
"""ui.py —— 按钮、面板、血条等界面组件"""
import pygame

from assets import with_alpha
from settings import (GOLD, GOLD_DIM, PANEL, PANEL_LIGHT, TEXT, TEXT_DIM,
                      draw_text, get_font)


def draw_panel(surf, rect, alpha=210, border=GOLD_DIM, radius=10, fill=PANEL):
    s = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(s, (*fill, alpha), s.get_rect(), border_radius=radius)
    pygame.draw.rect(s, (*border, 220), s.get_rect(), width=2, border_radius=radius)
    surf.blit(s, rect.topleft)


def draw_bar(surf, rect, ratio, color, back=(46, 50, 66), border=(12, 14, 20), radius=6):
    ratio = max(0.0, min(1.0, ratio))
    pygame.draw.rect(surf, back, rect, border_radius=radius)
    if ratio > 0:
        inner = pygame.Rect(rect.x, rect.y, max(2, int(rect.width * ratio)), rect.height)
        pygame.draw.rect(surf, color, inner, border_radius=radius)
        hi = pygame.Rect(inner.x, inner.y, inner.width, max(1, inner.height // 3))
        light = tuple(min(255, c + 40) for c in color)
        pygame.draw.rect(surf, light, hi, border_radius=radius)
    pygame.draw.rect(surf, border, rect, width=2, border_radius=radius)


class Button:
    def __init__(self, rect, text, callback=None, size=20, enabled=True, color=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.callback = callback
        self.size = size
        self.enabled = enabled
        self.hover = False
        self.color = color

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.enabled and self.rect.collidepoint(event.pos):
                if self.callback:
                    self.callback()
                return True
        return False

    def draw(self, surf):
        base = self.color or (PANEL_LIGHT if self.hover else PANEL)
        if not self.enabled:
            base = (34, 36, 44)
        s = pygame.Surface(self.rect.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (*base, 235), s.get_rect(), border_radius=8)
        border = GOLD if (self.hover and self.enabled) else GOLD_DIM
        pygame.draw.rect(s, (*border, 235), s.get_rect(), width=2, border_radius=8)
        surf.blit(s, self.rect.topleft)
        color = TEXT if self.enabled else (110, 112, 122)
        draw_text(surf, self.text, self.rect.center, size=self.size, color=color, center=True)


def buff_tokens(names):
    """局内增益名列表 → 去重合并后的显示片段，如 ['剑意×2', '疾风×3']。"""
    counts = {}
    order = []
    for n in names:
        if n not in counts:
            counts[n] = 0
            order.append(n)
        counts[n] += 1
    return [(f'{n}×{counts[n]}' if counts[n] > 1 else n) for n in order]


def wrap_buffs(tokens, max_width, size=14, max_lines=2, sep=' · '):
    """把增益片段按像素宽度折行；超出行数时末行加省略号。"""
    if not tokens:
        return []
    font = get_font(size)
    lines, cur = [], ''
    for tok in tokens:
        trial = tok if not cur else cur + sep + tok
        if not cur or font.size(trial)[0] <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = tok
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1] + sep + '…'
    return lines


class Toast:
    """右下角提示条"""

    def __init__(self):
        self.items = []

    def push(self, text, color=TEXT, life=2.4):
        self.items.append([text, color, life])

    def update(self, dt):
        for it in self.items:
            it[2] -= dt
        self.items = [it for it in self.items if it[2] > 0]

    def draw(self, surf):
        y = 690
        for text, color, life in reversed(self.items[-5:]):
            alpha = int(255 * min(1.0, life / 0.6))
            font = get_font(17)
            img = with_alpha(font.render(text, True, color), alpha)
            rect = img.get_rect(bottomright=(1258, y))
            bg = pygame.Surface((rect.width + 22, rect.height + 10), pygame.SRCALPHA)
            pygame.draw.rect(bg, (18, 20, 28, min(200, alpha)), bg.get_rect(), border_radius=6)
            pygame.draw.rect(bg, (*GOLD_DIM, min(160, alpha)), bg.get_rect(), width=1, border_radius=6)
            surf.blit(bg, (rect.x - 11, rect.y - 5))
            surf.blit(img, rect)
            y -= rect.height + 14