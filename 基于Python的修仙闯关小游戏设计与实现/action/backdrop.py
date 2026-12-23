# -*- coding: utf-8 -*-
"""backdrop.py —— 程序化生成的场景背景（仙山、秘境竞技场、秘境地图）"""
import math
import random

import pygame

from settings import DEEP, HEIGHT, INK, PANEL, WIDTH

_BG_CACHE = {}


def _vertical_gradient(surf, top_color, bottom_color, rect=None):
    rect = rect or surf.get_rect()
    for y in range(rect.height):
        k = y / max(1, rect.height - 1)
        color = tuple(int(top_color[i] + (bottom_color[i] - top_color[i]) * k) for i in range(3))
        pygame.draw.line(surf, color, (rect.x, rect.y + y), (rect.x + rect.width, rect.y + y))


def _mountain_layer(surf, base_y, height, color, seed, roughness=0.55):
    rng = random.Random(seed)
    pts = [(0, HEIGHT)]
    x = -40
    y = base_y
    while x < WIDTH + 80:
        pts.append((x, y))
        x += rng.randint(70, 150)
        y = base_y - rng.uniform(0.35, 1.0) * height
    pts.append((WIDTH + 80, base_y))
    pts.append((WIDTH + 80, HEIGHT))
    pygame.draw.polygon(surf, color, pts)
    # 加一点雾气
    haze = pygame.Surface((WIDTH, 120), pygame.SRCALPHA)
    for i in range(120):
        pygame.draw.line(haze, (*color, int(30 * (1 - i / 120))), (0, i), (WIDTH, i))
    surf.blit(haze, (0, int(base_y) - 120))


def _mountains(surf, seed=7):
    _mountain_layer(surf, 470, 210, (34, 44, 66), seed)
    _mountain_layer(surf, 520, 160, (26, 34, 52), seed + 1)
    _mountain_layer(surf, 566, 100, (20, 26, 40), seed + 2)


def _stars(surf):
    rng = random.Random(2024)
    for _ in range(150):
        x = rng.randint(0, WIDTH)
        y = rng.randint(0, 430)
        r = rng.choice([1, 1, 1, 2])
        a = rng.randint(60, 170)
        s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 255, 240, a), (r, r), r)
        surf.blit(s, (x, y))
    # 月亮
    moon = pygame.Surface((260, 260), pygame.SRCALPHA)
    for i in range(30):
        pygame.draw.circle(moon, (240, 236, 210, 6), (130, 130), 60 + i * 3)
    pygame.draw.circle(moon, (242, 238, 214), (130, 130), 56)
    pygame.draw.circle(moon, (226, 220, 196), (112, 118), 14)
    pygame.draw.circle(moon, (226, 220, 196), (146, 146), 9)
    pygame.draw.circle(moon, (226, 220, 196), (140, 96), 6)
    surf.blit(moon, (520, -6))


def _clouds(surf):
    rng = random.Random(88)
    cloud = pygame.Surface((WIDTH, 260), pygame.SRCALPHA)
    for _ in range(16):
        cx = rng.randint(-100, WIDTH + 100)
        cy = rng.randint(60, 240)
        w = rng.randint(140, 320)
        h = rng.randint(24, 54)
        pygame.draw.ellipse(cloud, (150, 170, 200, rng.randint(10, 22)),
                            (cx, cy, w, h))
    surf.blit(cloud, (0, 0))


def build_sky():
    """修炼主场景背景"""
    if 'sky' in _BG_CACHE:
        return _BG_CACHE['sky']
    surf = pygame.Surface((WIDTH, HEIGHT)).convert()
    _vertical_gradient(surf, (12, 16, 34), (44, 52, 84))
    _stars(surf)
    _clouds(surf)
    _mountains(surf)
    # 地面
    pygame.draw.rect(surf, (26, 30, 44), (0, 566, WIDTH, HEIGHT - 566))
    pygame.draw.line(surf, (56, 66, 88), (0, 566), (WIDTH, 566), 2)
    rng = random.Random(5)
    for _ in range(220):
        x = rng.randint(0, WIDTH)
        y = rng.randint(570, HEIGHT)
        pygame.draw.line(surf, (34, 40, 56), (x, y), (x + rng.randint(4, 22), y))
    # 主角打坐石台
    pygame.draw.ellipse(surf, (18, 22, 32), (250, 528, 300, 60))
    pygame.draw.ellipse(surf, (44, 50, 68), (266, 522, 268, 44))
    # 松树剪影
    def pine(x, y, h, color):
        for i in range(4):
            w = 46 - i * 9
            top = y - h * (i + 1) / 4
            pygame.draw.polygon(surf, color, [(x, top), (x - w, top + h / 3.2),
                                              (x + w, top + h / 3.2)])
        pygame.draw.rect(surf, color, (x - 5, y - 6, 10, 26))
    pine(120, 552, 160, (16, 20, 30))
    pine(1090, 566, 200, (16, 20, 30))
    pine(1180, 566, 150, (14, 18, 28))
    _BG_CACHE['sky'] = surf
    return surf


def build_arena():
    """战斗竞技场背景"""
    if 'arena' in _BG_CACHE:
        return _BG_CACHE['arena']
    surf = pygame.Surface((WIDTH, HEIGHT)).convert()
    _vertical_gradient(surf, (18, 10, 18), (52, 24, 34))
    # 血月
    pygame.draw.circle(surf, (150, 60, 60), (1000, 120), 78)
    pygame.draw.circle(surf, (110, 40, 46), (980, 110), 16)
    pygame.draw.circle(surf, (110, 40, 46), (1020, 150), 11)
    for i in range(24):
        s = pygame.Surface((160, 160), pygame.SRCALPHA)
        pygame.draw.circle(s, (180, 70, 70, 6), (80, 80), 70 + i)
        surf.blit(s, (920, 40))
    # 远山
    _mountain_layer(surf, 420, 240, (36, 22, 32), 21)
    _mountain_layer(surf, 500, 180, (28, 18, 26), 22)
    # 石台
    pygame.draw.rect(surf, (30, 24, 30), (0, 500, WIDTH, 80))
    for i in range(0, WIDTH, 96):
        pygame.draw.line(surf, (22, 18, 24), (i, 500), (i, 580), 2)
    # 地面
    pygame.draw.rect(surf, (24, 18, 24), (0, 560, WIDTH, HEIGHT - 560))
    pygame.draw.line(surf, (70, 44, 52), (0, 560), (WIDTH, 560), 3)
    rng = random.Random(31)
    for _ in range(260):
        x = rng.randint(0, WIDTH)
        y = rng.randint(566, HEIGHT)
        c = rng.choice([(32, 24, 30), (38, 28, 34), (28, 22, 28)])
        pygame.draw.line(surf, c, (x, y), (x + rng.randint(6, 30), y))
    # 两侧火盆
    for x in (70, 1210):
        pygame.draw.rect(surf, (40, 32, 40), (x - 14, 470, 28, 96))
        pygame.draw.rect(surf, (56, 44, 52), (x - 20, 462, 40, 14))
        glow = pygame.Surface((180, 180), pygame.SRCALPHA)
        for i in range(20):
            pygame.draw.circle(glow, (255, 150, 60, 8), (90, 90), 24 + i * 4)
        surf.blit(glow, (x - 90, 380))
        pygame.draw.circle(surf, (255, 190, 90), (x, 452), 12)
        pygame.draw.circle(surf, (255, 240, 180), (x, 450), 6)
    _BG_CACHE['arena'] = surf
    return surf


def build_map():
    """秘境地图背景"""
    if 'map' in _BG_CACHE:
        return _BG_CACHE['map']
    surf = pygame.Surface((WIDTH, HEIGHT)).convert()
    _vertical_gradient(surf, (14, 18, 26), (30, 36, 50))
    _stars(surf)
    _clouds(surf)
    _mountain_layer(surf, 520, 260, (24, 30, 44), 51)
    _mountain_layer(surf, 590, 180, (18, 22, 34), 52)
    # 云雾
    fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    for i in range(8):
        pygame.draw.ellipse(fog, (200, 210, 230, 10),
                            (-100 + i * 180, 430 + (i % 3) * 40, 420, 90))
    surf.blit(fog, (0, 0))
    _BG_CACHE['map'] = surf
    return surf


def build_vignette():
    """四周压暗，让画面更有氛围"""
    if 'vig' in _BG_CACHE:
        return _BG_CACHE['vig']
    surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    steps = 110
    for i in range(steps):
        k = 1 - i / steps
        alpha = int(96 * k ** 2.2)
        pygame.draw.rect(surf, (0, 0, 0, alpha),
                         (i, i, WIDTH - i * 2, HEIGHT - i * 2), 1)
    _BG_CACHE['vig'] = surf
    return surf


def build_dark_panel_bg():
    if 'dark' in _BG_CACHE:
        return _BG_CACHE['dark']
    surf = pygame.Surface((WIDTH, HEIGHT)).convert()
    _vertical_gradient(surf, (16, 18, 28), (26, 30, 44))
    _BG_CACHE['dark'] = surf
    return surf