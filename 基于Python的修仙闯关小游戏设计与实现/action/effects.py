# -*- coding: utf-8 -*-
"""effects.py —— 打击特效：飘字、粒子、剑气弧光、屏幕震动"""
import math
import random

import pygame

from assets import with_alpha
from settings import GOLD, QI_CYAN, WHITE, get_font


class FloatingText:
    """伤害数字飘字"""

    def __init__(self, x, y, text, color=(255, 240, 200), size=26, vy=-70, life=0.75):
        self.x, self.y = x, y
        self.text = text
        self.color = color
        self.size = size
        self.vy = vy
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.y += self.vy * dt
        self.vy += 110 * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        alpha = max(0, min(255, int(255 * (self.life / self.max_life) * 1.4)))
        font = get_font(self.size, True)
        img = with_alpha(font.render(self.text, True, self.color), alpha)
        shadow = with_alpha(font.render(self.text, True, (0, 0, 0)), alpha // 2)
        rect = img.get_rect(center=(self.x, self.y))
        surf.blit(shadow, (rect.x + 2, rect.y + 2))
        surf.blit(img, rect)


class Particle:
    def __init__(self, x, y, color, vx=None, vy=None, size=None, life=0.6, gravity=380):
        self.x, self.y = x, y
        self.vx = random.uniform(-160, 160) if vx is None else vx
        self.vy = random.uniform(-260, -60) if vy is None else vy
        self.size = random.randint(2, 4) if size is None else size
        self.life = life
        self.max_life = life
        self.color = color
        self.gravity = gravity

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        a = max(0, int(255 * self.life / self.max_life))
        s = pygame.Surface((self.size * 2, self.size * 2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, a), (self.size, self.size), self.size)
        surf.blit(s, (self.x - self.size, self.y - self.size))


class SlashArc:
    """挥剑弧光：draw 一道扇形拖影"""

    def __init__(self, x, y, facing, radius=78, color=(255, 245, 200), life=0.22, reverse=False):
        self.x, self.y = x, y
        self.facing = facing
        self.radius = radius
        self.color = color
        self.life = life
        self.max_life = life
        self.reverse = reverse

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        p = 1.0 - self.life / self.max_life
        alpha = int(175 * (1 - p) ** 1.3)
        if alpha <= 0:
            return
        arc = pygame.Surface((self.radius * 2 + 20, self.radius * 2 + 20), pygame.SRCALPHA)
        cx = cy = self.radius + 10
        start = (-75 if not self.reverse else 105) * math.pi / 180
        end = (75 if not self.reverse else -105) * math.pi / 180
        a0 = start + (end - start) * min(0.8, p * 1.1)
        a1 = a0 + (end - start) * 0.52
        if self.facing < 0:
            a0, a1 = math.pi - a0, math.pi - a1
        lo, hi = min(a0, a1), max(a0, a1)
        # 月牙形拖影：外弧与内弧围成的多边形
        for layer, (r_out, r_in, a_mul, w_mul) in enumerate((
                (1.0, 0.42, 0.55, 1.0),
                (0.94, 0.60, 0.85, 1.0),
                (0.90, 0.76, 1.0, 1.0))):
            pts_out, pts_in = [], []
            steps = 14
            for i in range(steps + 1):
                t = i / steps
                ang = lo + (hi - lo) * t
                rr = self.radius * (r_out - 0.06 * math.sin(math.pi * t))
                pts_out.append((cx + math.cos(ang) * rr, cy - math.sin(ang) * rr))
                pts_in.append((cx + math.cos(ang) * rr * r_in, cy - math.sin(ang) * rr * r_in))
            poly = pts_out + pts_in[::-1]
            a = max(0, min(255, int(alpha * (0.35 + 0.25 * layer))))
            pygame.draw.polygon(arc, (*self.color, a), poly)
        # 外缘亮线
        pygame.draw.arc(arc, (*self.color, min(255, alpha + 20)),
                        (cx - self.radius, cy - self.radius, self.radius * 2, self.radius * 2),
                        lo, hi, max(2, int(4 * (1 - p))))
        surf.blit(arc, (self.x - cx, self.y - cy))


class Shockwave:
    """重砸冲击波：贴地扩散的椭圆环"""

    def __init__(self, x, y, radius=150, color=(255, 170, 120), life=0.45):
        self.x, self.y = x, y
        self.radius = radius
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        p = 1 - self.life / self.max_life
        r = int(self.radius * (0.35 + p * 0.95))
        a = int(200 * (1 - p))
        if r <= 2 or a <= 0:
            return
        s = pygame.Surface((r * 2 + 8, int(r * 0.8) + 8), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (*self.color, a), (4, 4, r * 2, int(r * 0.8)),
                            max(2, int(9 * (1 - p))))
        surf.blit(s, (self.x - r - 4, self.y - int(r * 0.4) - 4))


class HitSpark:
    def __init__(self, x, y, color=(255, 235, 180), life=0.2, radius=26):
        self.x, self.y = x, y
        self.color = color
        self.life = life
        self.max_life = life
        self.radius = radius

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        p = 1 - self.life / self.max_life
        a = int(230 * (1 - p))
        r = int(self.radius * (0.4 + p))
        s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, a), (r + 2, r + 2), r, max(1, int(6 * (1 - p))))
        for i in range(4):
            ang = i * math.pi / 2 + p
            x2 = r + 2 + math.cos(ang) * r
            y2 = r + 2 + math.sin(ang) * r
            pygame.draw.line(s, (*self.color, a), (r + 2, r + 2), (x2, y2), max(1, int(3 * (1 - p))))
        surf.blit(s, (self.x - r - 2, self.y - r - 2))


class QiOrb:
    """灵气光点（修炼场景环境特效）"""

    def __init__(self, w, h, color=QI_CYAN):
        self.x = random.uniform(0, w)
        self.y = random.uniform(0, h)
        self.r = random.uniform(1.5, 3.5)
        self.speed = random.uniform(10, 40)
        self.phase = random.uniform(0, math.tau)
        self.color = color

    def update(self, dt):
        self.y -= self.speed * dt
        self.phase += dt * 2
        if self.y < -10:
            self.y = random.uniform(700, 780)
            self.x = random.uniform(0, 1280)

    def draw(self, surf):
        a = int(90 + 80 * (0.5 + 0.5 * math.sin(self.phase)))
        s = pygame.Surface((int(self.r * 4), int(self.r * 4)), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, a), (int(self.r * 2), int(self.r * 2)), int(self.r))
        surf.blit(s, (self.x - self.r * 2, self.y - self.r * 2))


class ScreenShake:
    def __init__(self):
        self.time = 0.0
        self.mag = 0.0

    def shake(self, mag=8, time=0.18):
        self.mag = max(self.mag, mag)
        self.time = max(self.time, time)

    def update(self, dt):
        if self.time > 0:
            self.time -= dt
            if self.time <= 0:
                self.mag = 0

    def offset(self):
        if self.time <= 0:
            return 0, 0
        k = self.time / 0.18
        return (random.uniform(-self.mag, self.mag) * k,
                random.uniform(-self.mag, self.mag) * k)