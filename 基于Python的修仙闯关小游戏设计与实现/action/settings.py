# -*- coding: utf-8 -*-
"""settings.py —— 全局常量、配色与字体"""
import os

import pygame

WIDTH, HEIGHT = 1280, 720
FPS = 60
GROUND_Y = 566                  # 地面线（角色脚底）
TITLE = '基于 Python 的修仙闯关小游戏设计与实现'

# ---------------- 显示适配 ----------------
# 内部逻辑画布固定 1280x720；窗口可缩放，按比例拉伸铺满窗口/全屏。
DEFAULT_WIN_W, DEFAULT_WIN_H = 1600, 900
_window_size = [DEFAULT_WIN_W, DEFAULT_WIN_H]


def set_window_size(w, h):
    """记录当前实际窗口尺寸，供坐标换算使用。"""
    _window_size[0] = max(320, int(w))
    _window_size[1] = max(180, int(h))


def window_size():
    return _window_size[0], _window_size[1]


def to_logic(pos):
    """窗口坐标 -> 1280x720 逻辑坐标（拉伸铺满，纯比例换算）。"""
    w, h = _window_size
    return (int(pos[0] * WIDTH / float(w)), int(pos[1] * HEIGHT / float(h)))


def mouse_pos():
    """鼠标位置（逻辑坐标），用于按钮悬停判定。"""
    return to_logic(pygame.mouse.get_pos())

# 配色
INK = (14, 16, 24)
DEEP = (22, 26, 38)
PANEL = (30, 35, 50)
PANEL_LIGHT = (42, 49, 68)
GOLD = (226, 197, 122)
GOLD_DIM = (150, 128, 80)
TEXT = (226, 226, 232)
TEXT_DIM = (150, 158, 176)
HP_RED = (208, 86, 86)
MP_BLUE = (96, 150, 226)
QI_CYAN = (120, 220, 220)
WHITE = (245, 245, 250)
BLACK = (0, 0, 0)

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets')

_font_cache = {}
_CJK_CANDIDATES = [
    r'C:\Windows\Fonts\msyh.ttc',
    r'C:\Windows\Fonts\msyhbd.ttc',
    r'C:\Windows\Fonts\simhei.ttf',
    r'C:\Windows\Fonts\simsun.ttc',
]


def get_font(size, bold=False):
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    font = None
    for path in _CJK_CANDIDATES:
        if os.path.exists(path):
            try:
                font = pygame.font.Font(path, size)
                if bold:
                    font.set_bold(True)
                break
            except Exception:
                continue
    if font is None:
        font = pygame.font.SysFont('microsoftyaheui,simhei,arial', size, bold=bold)
    _font_cache[key] = font
    return font


def draw_text_right(surf, text, pos, size=20, color=TEXT, bold=False, shadow=True):
    font = get_font(size, bold)
    w = font.size(text)[0]
    return draw_text(surf, text, (pos[0] - w, pos[1]), size, color, bold, False, shadow)


def draw_text(surf, text, pos, size=20, color=TEXT, bold=False, center=False, shadow=True):
    font = get_font(size, bold)
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center:
        rect.center = pos
    else:
        rect.topleft = pos
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        sh.set_alpha(120)
        surf.blit(sh, (rect.x + 1, rect.y + 2))
    surf.blit(img, rect)
    return rect