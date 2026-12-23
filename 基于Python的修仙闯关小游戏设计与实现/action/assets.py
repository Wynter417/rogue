# -*- coding: utf-8 -*-
"""assets.py —— 图片与动画加载"""
import os

import pygame

from settings import ASSETS_DIR

_IMG_CACHE = {}
SCALE = 2.2              # 主角素材统一放大倍数
MONSTER_SCALE = 2.1      # 怪物素材放大倍数


def load_image(rel_path, scale=SCALE, alpha=True):
    key = (rel_path, scale, alpha)
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    path = os.path.join(ASSETS_DIR, rel_path)
    if not os.path.exists(path):
        surf = pygame.Surface((16, 16), pygame.SRCALPHA)
        surf.fill((255, 0, 255, 180))
        _IMG_CACHE[key] = surf
        return surf
    img = pygame.image.load(path).convert_alpha() if alpha else pygame.image.load(path).convert()
    if scale != 1.0:
        img = pygame.transform.scale(
            img, (int(img.get_width() * scale), int(img.get_height() * scale)))
    _IMG_CACHE[key] = img
    return img


class Animation:
    """序列帧动画：frames 为 Surface 列表，fps 控制播放速度。"""

    def __init__(self, frames, fps=10, loop=True):
        self.frames = frames or [pygame.Surface((1, 1), pygame.SRCALPHA)]
        self.fps = fps
        self.loop = loop
        self.t = 0.0
        self.index = 0

    def update(self, dt):
        self.t += dt
        step = 1.0 / max(1e-3, self.fps)
        while self.t >= step:
            self.t -= step
            if self.index + 1 < len(self.frames):
                self.index += 1
            elif self.loop:
                self.index = 0

    def reset(self):
        self.t = 0.0
        self.index = 0

    def current(self):
        return self.frames[min(self.index, len(self.frames) - 1)]


PLAYER_POSES = ['idle', 'run1', 'run2', 'attack', 'attack2', 'airslash',
                'charge', 'jump', 'hurt', 'meditate']


def load_player_images():
    return {p: load_image(os.path.join('player', f'{p}.png')) for p in PLAYER_POSES}


MONSTER_KEYS = ['skeleton', 'ghost', 'goblin', 'boar', 'orc', 'eyeball']


def load_shadow_images():
    """最终 Boss 玄影：与主角同尺寸的黑化姿势帧（monsters/shadow/*.png）。
    缺帧时回退到主角对应立绘，保证 PlayerFighter 取帧不 KeyError。"""
    base = load_player_images()
    result = {}
    for key, surf in base.items():
        rel = os.path.join('monsters', 'shadow', f'{key}.png')
        if os.path.exists(os.path.join(ASSETS_DIR, rel)):
            result[key] = load_image(rel)
        else:
            result[key] = surf
    return result


def load_monster_anims():
    """返回 {key: {'base': Animation, 'alt': Animation or None}}

    怪物统一使用侧视直立立绘 *_side.png（已按游戏尺寸制作好）。
    攻击、起手、受击的姿态由 entities.Monster 里的程序化形变实时生成，
    因此每只怪只需要一张原图。
    """
    result = {}
    for key in MONSTER_KEYS:
        path = os.path.join(ASSETS_DIR, 'monsters', f'{key}_side.png')
        if not os.path.exists(path):
            continue
        img = pygame.image.load(path).convert_alpha()
        result[key] = {'base': Animation([img], fps=1, loop=False), 'alt': None}
    return result


def flip(surf):
    return pygame.transform.flip(surf, True, False)


def with_alpha(surf, alpha):
    """给带逐像素透明通道的图整体叠加透明度（set_alpha 对这种图无效）。"""
    alpha = max(0, min(255, int(alpha)))
    s = surf.copy()
    s.fill((255, 255, 255, alpha), special_flags=pygame.BLEND_RGBA_MULT)
    return s