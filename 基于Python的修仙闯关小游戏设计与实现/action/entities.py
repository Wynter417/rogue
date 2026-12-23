# -*- coding: utf-8 -*-
"""entities.py —— 动作战斗实体：玩家剑客与怪物"""
import math
import random

import pygame

from settings import GROUND_Y, HP_RED, draw_text
from assets import Animation, with_alpha

GRAVITY = 2200
MAX_FALL = 1300

P_BODY_W, P_BODY_H = 46, 104

# 每种怪一套专属招式：三连斩 / 投石 / 冲撞 / 瞬移突袭 / 重砸 / 蓄力激光
SPRITE_STYLE = {
    'skeleton': 'triple',
    'goblin': 'throw',
    'boar': 'charge',
    'ghost': 'blink',
    'orc': 'smash',
    'eyeball': 'laser',
}
# 远程怪的理想站位：太近后撤，太远逼近
RANGED_STYLE = {'throw': 300, 'laser': 330}
# 招式结束后的大致冷却
STYLE_CD = {'triple': 1.5, 'throw': 1.6, 'charge': 2.0,
            'blink': 2.2, 'smash': 1.85, 'laser': 2.4, 'melee': 1.15}


class PlayerFighter:
    def __init__(self, images, x=300):
        self.images = images
        self.x = float(x)
        self.y = float(GROUND_Y)
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.on_ground = True
        self.state = 'idle'
        self.anim_t = 0.0
        self.run_flip = 0.0

        self.max_hp = 100
        self.hp = 100
        self.max_mp = 30
        self.mp = 30
        self.atk = 12
        self.dfn = 6
        self.spd = 10
        self.crit = 0.05

        self.attack_t = -1.0
        self.attack_cd = 0.0
        self.combo = 0
        self.combo_reset_t = 0.0
        self.hit_done = False
        self.dash_t = -1.0
        self.dash_cd = 0.0
        self.hurt_t = 0.0
        self.invincible_t = 0.0
        self.skill_cd = 0.0
        self.dead = False

        # ---------- 新招式：跳斩 / 冲刺斩 / 蓄力重击 ----------
        self.atk_kind = 'normal'      # normal / air / dash / heavy
        self.air_cd = 0.0
        self.dash_atk_cd = 0.0
        self.heavy_cd = 0.0
        self.charge_t = 0.0
        self.charging = False
        self.dash_atk_t = -1.0
        self.attack_len = 0.34
        self.heavy_power = 1.0
        self.slam_pending = False     # 跳斩落地待结算冲击波
        self.was_air = False

        self.on_skill = None

    @property
    def rect(self):
        return pygame.Rect(int(self.x - P_BODY_W / 2), int(self.y - P_BODY_H),
                           P_BODY_W, P_BODY_H)

    def attack_hitbox(self):
        w, h = 74, 86
        x = self.x + (14 if self.facing > 0 else -14 - w)
        return pygame.Rect(int(x), int(self.y - P_BODY_H - 6), w, h)

    def is_invincible(self):
        return self.invincible_t > 0 or self.dash_t >= 0

    def jump(self):
        if self.on_ground and not self.dead:
            self.vy = -840
            self.on_ground = False
            self.state = 'jump'
            return True
        return False

    def attack(self):
        if self.dead or self.attack_cd > 0 or self.dash_t >= 0:
            return False
        self.combo = (self.combo + 1) % 3 if self.combo_reset_t > 0 else 1
        if self.combo == 0:
            self.combo = 3
        self.combo_reset_t = 0.8
        self.attack_t = 0.0
        self.attack_cd = 0.30
        self.attack_len = 0.34
        self.atk_kind = 'normal'
        self.hit_done = False
        self.state = 'attack'
        return True

    # ---------- 新招式 ----------
    def begin_charge(self):
        """按住 J 起手蓄力；冷却中或空中、冲刺中不可用。"""
        if self.dead or self.heavy_cd > 0 or not self.on_ground:
            return False
        if self.attack_cd > 0 or self.dash_t >= 0 or self.hurt_t > 0:
            return False
        self.charging = True
        self.charge_t = 0.0
        self.attack_t = -1.0
        self.state = 'charge'
        return True

    def release_charge(self):
        """松手释放：蓄力越长伤害越高（1.0~2.2 倍 + 击退）。"""
        if not self.charging:
            return None
        t = self.charge_t
        self.charging = False
        self.charge_t = 0.0
        self.heavy_cd = 2.4
        self.atk_kind = 'heavy'
        self.heavy_power = 1.0 + min(1.2, t * 1.5)
        self.attack_t = 0.0
        self.attack_len = 0.44
        self.attack_cd = 0.44
        self.hit_done = False
        self.state = 'attack'
        return self.heavy_power

    def air_attack(self):
        """空中下劈：滞空时可用，落地触发冲击波。"""
        if self.dead or self.air_cd > 0 or self.on_ground:
            return False
        self.air_cd = 1.2
        self.atk_kind = 'air'
        self.attack_t = 0.0
        self.attack_len = 0.5
        self.attack_cd = 0.34
        self.hit_done = False
        self.vy = max(self.vy, 760)
        self.state = 'attack'
        return True

    def dash_atk(self):
        """冲刺斩：贴地快速突进并斩击，突进期间不无敌。"""
        if self.dead or self.dash_atk_cd > 0 or not self.on_ground:
            return False
        if self.dash_t >= 0 or self.attack_cd > 0:
            return False
        self.dash_atk_cd = 1.8
        self.atk_kind = 'dash'
        self.attack_t = 0.0
        self.attack_len = 0.40
        self.attack_cd = 0.40
        self.hit_done = False
        self.dash_atk_t = 0.0
        self.state = 'attack'
        return True

    def cast_skill(self, mp_cost=12):
        if self.dead or self.skill_cd > 0 or self.mp < mp_cost:
            return False
        self.mp -= mp_cost
        self.skill_cd = 0.55
        self.state = 'attack'
        self.attack_t = 0.0
        self.attack_cd = 0.42
        self.hit_done = True
        if self.on_skill:
            self.on_skill(self)
        return True

    def dash(self):
        if self.dead or self.dash_cd > 0 or self.dash_t >= 0:
            return False
        self.dash_t = 0.0
        self.dash_cd = 0.85
        self.invincible_t = max(self.invincible_t, 0.26)
        return True

    def take_damage(self, dmg):
        if self.dead or self.is_invincible():
            return 0
        dmg = max(1, int(dmg))
        self.hp = max(0, self.hp - dmg)
        self.hurt_t = 0.24
        self.invincible_t = 0.55
        if self.hp <= 0:
            self.dead = True
        return dmg

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + int(amount))

    def update(self, dt, move_axis=0):
        if self.dead:
            self.vy = min(MAX_FALL, self.vy + GRAVITY * dt)
            self.y += self.vy * dt
            if self.y > GROUND_Y:
                self.y = GROUND_Y
                self.vy = 0
            return
        self.attack_cd = max(0.0, self.attack_cd - dt)
        self.dash_cd = max(0.0, self.dash_cd - dt)
        self.skill_cd = max(0.0, self.skill_cd - dt)
        self.air_cd = max(0.0, self.air_cd - dt)
        self.dash_atk_cd = max(0.0, self.dash_atk_cd - dt)
        self.heavy_cd = max(0.0, self.heavy_cd - dt)
        self.combo_reset_t = max(0.0, self.combo_reset_t - dt)
        self.hurt_t = max(0.0, self.hurt_t - dt)
        self.invincible_t = max(0.0, self.invincible_t - dt)
        if self.charging:
            self.charge_t = min(1.6, self.charge_t + dt)
            if self.hurt_t > 0:
                self.charging = False
                self.charge_t = 0.0
        if self.attack_t >= 0:
            self.attack_t += dt
            if self.attack_t > self.attack_len:
                self.attack_t = -1.0

        if self.dash_t >= 0:
            self.dash_t += dt
            self.vx = self.facing * 780
            if self.dash_t > 0.16:
                self.dash_t = -1.0
                self.vx = 0
        elif self.dash_atk_t >= 0:
            self.dash_atk_t += dt
            self.vx = self.facing * 900
            if self.dash_atk_t > 0.17:
                self.dash_atk_t = -1.0
                self.vx = 0
        elif self.charging:
            self.vx = 0
        else:
            target = move_axis * 330
            accel = 2600 if move_axis else 3000
            if self.vx < target:
                self.vx = min(target, self.vx + accel * dt)
            elif self.vx > target:
                self.vx = max(target, self.vx - accel * dt)
            if move_axis != 0 and self.attack_t < 0:
                self.facing = 1 if move_axis > 0 else -1

        self.x += self.vx * dt
        self.x = max(40, min(1240, self.x))
        self.vy = min(MAX_FALL, self.vy + GRAVITY * dt)
        self.y += self.vy * dt
        if self.y >= GROUND_Y:
            self.y = GROUND_Y
            self.vy = 0
            if not self.on_ground:
                self.on_ground = True
                if self.was_air and self.atk_kind == 'air' and self.attack_t >= 0:
                    self.slam_pending = True
        else:
            self.on_ground = False
        self.was_air = not self.on_ground

        if self.hurt_t > 0:
            self.state = 'hurt'
        elif self.charging:
            self.state = 'charge'
        elif self.attack_t >= 0:
            self.state = 'attack'
        elif not self.on_ground:
            self.state = 'jump'
        elif abs(self.vx) > 30:
            self.state = 'run'
        else:
            self.state = 'idle'
        self.anim_t += dt
        self.run_flip += dt * (abs(self.vx) / 330.0)

    def draw(self, surf):
        shake_x = 0
        if self.state == 'charge':
            img = self.images['charge']
            k = min(1.0, self.charge_t / 1.0)
            shake_x = int(math.sin(self.anim_t * 46) * 2.2 * k)
        elif self.state == 'attack':
            if self.atk_kind == 'air':
                img = self.images.get('airslash', self.images['attack'])
            elif self.atk_kind == 'dash':
                img = self.images['attack']
            elif self.combo == 2 and self.atk_kind == 'normal':
                img = self.images.get('attack2', self.images['attack'])
            else:
                img = self.images['attack']
        elif self.state == 'hurt':
            img = self.images['hurt']
        elif self.state == 'jump':
            img = self.images['jump']
        elif self.state == 'run':
            img = self.images['run1'] if int(self.run_flip * 8) % 2 == 0 else self.images['run2']
        else:
            img = self.images['idle']

        # 程序化形变：起手压扁、发力拉长，配合新立绘放大打击感
        sq_x, sq_y, rot = 1.0, 1.0, 0.0
        if self.state == 'attack':
            t = max(0.0, self.attack_t)
            if self.atk_kind == 'heavy':
                if t < 0.08:
                    sq_x, sq_y = 0.90, 1.10
                elif t < 0.24:
                    sq_x = 1.10 + 0.10 * min(1.0, self.heavy_power / 2.2)
                    sq_y = 0.92
                else:
                    sq_x, sq_y = 1.02, 1.0
            elif self.atk_kind == 'air':
                if t < 0.26:
                    sq_x, sq_y, rot = 0.94, 1.12, 12 * self.facing
            elif self.atk_kind == 'dash':
                if t < 0.18:
                    sq_x, sq_y, rot = 1.10, 0.95, -4 * self.facing
            else:
                if t < 0.05:
                    sq_x, sq_y = 0.94, 1.06
                elif t < 0.18:
                    if self.combo == 3:
                        sq_x, sq_y, rot = 1.13, 0.94, -7 * self.facing
                    else:
                        sq_x, sq_y = 1.09, 0.95
        elif self.state == 'charge':
            k = min(1.0, self.charge_t / 1.0)
            sq_x, sq_y = 1.0 - 0.05 * k, 1.0 + 0.05 * k

        if abs(rot) > 0.1:
            img = pygame.transform.rotozoom(img, -rot, 1.0)
        if abs(sq_x - 1.0) > 0.01 or abs(sq_y - 1.0) > 0.01:
            img = pygame.transform.smoothscale(
                img, (max(1, int(img.get_width() * sq_x)), max(1, int(img.get_height() * sq_y))))

        bob = 0
        if self.state == 'idle':
            bob = math.sin(self.anim_t * 3.2) * 2
        if self.facing < 0:
            img = pygame.transform.flip(img, True, False)
        if self.invincible_t > 0 and self.state not in ('attack', 'charge'):
            img = with_alpha(img, 150 if int(self.anim_t * 20) % 2 else 255)
        rect = img.get_rect(midbottom=(int(self.x) + shake_x, int(self.y) + 4 + bob))
        surf.blit(img, rect)

        if self.charging:
            k = min(1.0, self.charge_t / 1.6)
            bw = 58
            br = pygame.Rect(int(self.x - bw / 2), int(self.y) - 108, bw, 6)
            pygame.draw.rect(surf, (22, 24, 32), br, border_radius=3)
            pygame.draw.rect(surf, (255, 214, 120) if k >= 1.0 else (132, 212, 224),
                             (br.x, br.y, max(1, int(bw * k)), 6), border_radius=3)

        if self.dash_t >= 0 or self.dash_atk_t >= 0:
            for i in range(3):
                ghost = with_alpha(img, 58 - i * 16)
                gr = ghost.get_rect(midbottom=(int(self.x - self.facing * (14 + i * 16)),
                                              int(self.y) + 4))
                surf.blit(ghost, gr)


class Monster:
    def __init__(self, spec, anims, x, flying=False, scale=1.0):
        self.spec = spec
        self.name = spec['name']
        self.kind = spec.get('kind', 'battle')
        self.max_hp = spec['hp']
        self.hp = spec['hp']
        self.atk = spec['atk']
        self.dfn = spec['def']
        self.spd = spec['spd']
        self.flying = flying
        self.scale = scale
        self.x = float(x)
        self.base_y = GROUND_Y - (52 if flying else 0)
        self.y = float(self.base_y)
        self.vx = 0.0
        self.facing = -1
        # 精英/Boss 按 scale 放大帧，tint 用于给 Boss 染色
        tint = spec.get('tint')
        self.anims = {}
        for key, anim in anims.items():
            if anim is None:
                self.anims[key] = None
                continue
            frames = anim.frames
            if abs(scale - 1.0) > 0.01:
                frames = [pygame.transform.scale(
                    fr, (int(fr.get_width() * scale), int(fr.get_height() * scale)))
                    for fr in frames]
            if tint:
                tinted = []
                for fr in frames:
                    s = fr.copy()
                    s.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
                    tinted.append(s)
                frames = tinted
            self.anims[key] = Animation(list(frames), fps=anim.fps)
        self.anim = self.anims['base']
        self.state = 'idle'
        self.t = 0.0
        self.windup = 0.0
        self.attack_cd = random.uniform(0.6, 1.4)
        self.hurt_t = 0.0
        self.dead = False
        self.death_t = 0.0
        self.hit_flash = 0.0
        self.bob_phase = random.uniform(0, math.tau)
        self.body_w = int(52 * scale)
        self.body_h = int(94 * scale)
        # 停止距离按精灵实际宽度取，避免大体型怪物和玩家叠在一起
        self.stop_dist = max(76.0, min(150.0, self.anim.current().get_width() * 0.62))
        # 素材原画朝向：默认朝右；幽魂立绘本身就是朝左的，翻转逻辑要反过来判
        self.art_faces_left = spec.get('sprite') in ('ghost',)
        if self.kind == 'boss':
            self.stop_dist = max(self.stop_dist, 120.0)  # 浮空 Boss 别压到玩家头上
        if self.kind == 'boss' and spec.get('sprite') == 'eyeball':
            self.stop_dist = 330.0  # 魔眼 Boss 站在远处放激光

        # ---------- 招式系统 ----------
        self.style = SPRITE_STYLE.get(spec.get('sprite', ''), 'melee')
        if self.kind == 'boss':
            self.style = 'laser' if spec.get('sprite') == 'eyeball' else 'smash'
        self.plan = []            # 当前招式的时间轴
        self.act_step = 0
        self.act_t = 0.0
        self.action_active = False
        self.act_style = self.style
        self.events = []          # 交给战斗场景处理的事件（近战判定/投石/激光/冲击波）
        self.alpha = 1.0
        self.charging = False     # 野猪冲撞中
        self.charge_hit = False
        self._beam = None

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.body_w / 2), int(self.y - self.body_h),
                           self.body_w, self.body_h)

    def attack_hitbox(self):
        w, h = int(70 * self.scale), int(70 * self.scale)
        x = self.x + (6 if self.facing > 0 else -6 - w)
        return pygame.Rect(int(x), int(self.y - self.body_h), w, h)

    def take_damage(self, dmg, knock=0.0, direction=1):
        self.hp -= dmg
        self.hurt_t = 0.16
        self.hit_flash = 0.12
        if knock:
            self.x += direction * knock
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            self.death_t = 0.0
        return dmg

    def update(self, dt, player):
        self.t += dt
        self.attack_cd = max(0.0, self.attack_cd - dt)
        self.hurt_t = max(0.0, self.hurt_t - dt)
        self.hit_flash = max(0.0, self.hit_flash - dt)
        if self.dead:
            self.death_t += dt
            self.anim.update(dt)
            return

        if self.action_active:
            self._update_action(dt, player)
        else:
            self._decide(dt, player)

        self.x = max(40, min(1240, self.x))

        anim = self.anims.get('alt') or self.anims['base']
        anim.fps = 5 if self.state in ('idle', 'windup') else 9
        if anim is not self.anim:
            self.anim = anim
            self.anim.reset()
        self.anim.update(dt)

        if self.flying:
            self.y = self.base_y + math.sin(self.t * 2.2 + self.bob_phase) * 14

    # ---------------- 走位 / 起手 ----------------
    def _walk(self, direction, speed):
        self.state = 'chase'
        self.vx = direction * speed

    def _decide(self, dt, player):
        dx = player.x - self.x
        dist = abs(dx)
        if self.hurt_t > 0:
            self.state = 'idle'
            self.vx = -self.facing * 90
            self.x += self.vx * dt
            return
        self.facing = 1 if dx > 0 else -1

        # 投石 / 激光这类远程怪：拉开距离放风筝
        if self.style in RANGED_STYLE and self.kind != 'boss':
            ideal = RANGED_STYLE[self.style]
            if dist > ideal + 70:
                self._walk(self.facing, 95 + self.spd * 7)
            elif dist < ideal - 110:
                self._walk(-self.facing, 75 + self.spd * 5)
            else:
                self.state = 'idle'
                self.vx = 0
                if self.attack_cd <= 0:
                    self.start_action(player)
                    return
            self.x += self.vx * dt
            return

        # 野猪：远距离追近，进入冲锋距离就撞，不贴着人啃
        if self.style == 'charge':
            if dist > 320:
                self._walk(self.facing, 95 + self.spd * 7)
                self.x += self.vx * dt
            else:
                self.vx = 0
                self.state = 'idle'
                if self.attack_cd <= 0:
                    self.start_action(player)
            return

        if dist > self.stop_dist:
            self._walk(self.facing, 95 + self.spd * 7)
            self.x += self.vx * dt
        else:
            self.vx = 0
            self.state = 'idle'
            if self.attack_cd <= 0:
                self.start_action(player)

    def start_action(self, player):
        style = self.style
        dist = abs(player.x - self.x)
        # 距离不合适时退化成普通挥击，避免空挥
        if style in ('throw', 'laser') and dist < 120:
            style = 'melee'
        if style == 'charge' and dist < 130:
            style = 'melee'
        if style == 'smash' and dist > 215:
            return
        self.act_style = style
        self.plan = self._build_plan(style)
        self.act_step = 0
        self.act_t = 0.0
        self.action_active = True
        self.charging = False
        self.charge_hit = False
        self._enter_step(player)

    def _build_plan(self, style):
        if style == 'triple':
            return [('windup', 0.30, {}),
                    ('swing', 0.10, {'mult': 0.50, 'knock': 6}),
                    ('gap', 0.12, {}),
                    ('swing', 0.10, {'mult': 0.50, 'knock': 6}),
                    ('gap', 0.12, {}),
                    ('swing', 0.13, {'mult': 0.80, 'knock': 18}),
                    ('recover', 0.42, {})]
        if style == 'throw':
            return [('windup', 0.42, {}),
                    ('throw', 0.10, {'mult': 0.80}),
                    ('recover', 0.42, {})]
        if style == 'charge':
            return [('crouch', 0.52, {}),
                    ('charge', 0.50, {'speed': 700}),
                    ('skid', 0.34, {})]
        if style == 'blink':
            return [('vanish', 0.30, {}),
                    ('appear', 0.03, {}),
                    ('swing', 0.14, {'mult': 0.85, 'knock': 12}),
                    ('recover', 0.40, {})]
        if style == 'smash':
            radius = 150 if self.kind != 'boss' else 200
            return [('raise', 0.74, {}),
                    ('smash', 0.15, {'mult': 1.25, 'radius': radius}),
                    ('recover', 0.50, {})]
        if style == 'laser':
            boss = self.kind == 'boss'
            return [('aim', 0.70 if boss else 0.85, {}),
                    ('fire', 0.90 if boss else 0.60, {}),
                    ('recover', 0.50, {})]
        return [('windup', 0.40, {}),
                ('swing', 0.12, {'mult': 1.0, 'knock': 10}),
                ('recover', 0.35, {})]

    def _enter_step(self, player):
        name, dur, data = self.plan[self.act_step]
        self.state = 'windup' if name in ('windup', 'raise', 'crouch', 'aim', 'vanish',
                                          'charge') else 'attack'
        if name == 'charge':
            self.charging = True
            self.charge_hit = False
        elif name == 'vanish':
            self.events.append(('vanish', self.x, self.y))
        elif name == 'appear':
            side = -1 if self.x < player.x else 1
            self.x = max(70, min(1210, player.x + side * 80))
            self.facing = 1 if player.x > self.x else -1
            self.alpha = 1.0
            self.events.append(('blink', self.x, self.y))
        elif name == 'swing':
            self.events.append(('melee', data['mult'], data['knock'],
                                self.attack_hitbox(), self.kind))
        elif name == 'throw':
            self.events.append(('stone', self.x + self.facing * 44,
                                self.y - self.body_h * 0.8, self.facing,
                                data['mult'], self.atk,
                                player.x, player.y - 62))
        elif name == 'smash':
            self.events.append(('smash', data['mult'], data['radius'],
                                self.attack_hitbox(), self.kind))
        elif name == 'aim':
            aim_y = max(360.0, min(GROUND_Y - 24, player.y - 68))
            boss = self.kind == 'boss'
            self.events.append(('aim', self.x, self.y - self.body_h * 0.55,
                                self.facing, aim_y, self.kind))
            self._aim_y = aim_y
        elif name == 'fire':
            self.events.append(('fire',))

    def _update_action(self, dt, player):
        name, dur, data = self.plan[self.act_step]
        if name == 'charge':
            self.x += self.facing * data['speed'] * dt
            if random.random() < 0.7:
                self.events.append(('dust', self.x - self.facing * 22, self.y - 8))
        elif name == 'vanish':
            self.alpha = max(0.10, self.alpha - dt * 3.4)
        elif name == 'gap' or name == 'recover' or name == 'skid':
            self.vx = 0

        self.act_t += dt
        if self.act_t >= dur:
            self.act_step += 1
            self.act_t = 0.0
            if self.act_step >= len(self.plan):
                self._end_action()
            else:
                self._enter_step(player)

    def _end_action(self):
        self.action_active = False
        self.plan = []
        self.charging = False
        self.alpha = 1.0
        self.state = 'idle'
        self.attack_cd = STYLE_CD.get(self.act_style, 1.2) * random.uniform(0.85, 1.2)
        if self.kind == 'boss':
            self.attack_cd *= 0.78

    def smash_hitbox(self):
        w = int(190 * self.scale)
        h = int(120 * self.scale)
        return pygame.Rect(int(self.x - w / 2), int(self.y - h), w, h)

    def _attack_pose(self):
        """按招式时间轴算程序化攻击姿态。

        返回 (sx, sy, angle, dx, dy, smear)：
        sx/sy 横向纵向缩放，angle 旋转角度，dx/dy 相对站位偏移，smear 是否画拖影。
        """
        if not self.action_active or not self.plan:
            return 1.0, 1.0, 0.0, 0.0, 0.0, 0
        i = min(self.act_step, len(self.plan) - 1)
        name, dur, _data = self.plan[i]
        p = max(0.0, min(1.0, self.act_t / max(0.01, dur)))
        f = float(self.facing) if self.facing else 1.0
        sx = sy = 1.0
        ang = dx = dy = 0.0
        smear = 0
        st = self.act_style

        if st == 'triple':
            if name == 'windup':
                ang = 8.0 * p * f          # 后仰抬刀
                dx = -6.0 * p * f
                sy = 1.0 + 0.03 * p
            elif name == 'swing':
                k = 1.0 - p
                ang = -14.0 * k * f        # 前压劈砍
                dx = 22.0 * k * f
                sy = 0.94 + 0.06 * p
                smear = 1 if p < 0.8 else 0
        elif st == 'throw':
            if name == 'windup':
                ang = 7.0 * p * f
                dx = -11.0 * p * f
                sy = 1.0 + 0.04 * p
            elif name == 'throw':
                k = 1.0 - p
                ang = -12.0 * k * f
                dx = 20.0 * k * f
                smear = 1 if p < 0.65 else 0
        elif st == 'charge':
            if name == 'crouch':
                sy = 1.0 - 0.19 * p         # 蹲身蓄力
                sx = 1.0 + 0.14 * p
                dx = -7.0 * p * f
            elif name == 'charge':
                sx, sy = 1.20, 0.90          # 拉长前冲
                dx = 12.0 * f
                ang = -4.0 * f
                smear = 1
            elif name == 'skid':
                k = 1.0 - p
                sx = 1.0 + 0.12 * k
                sy = 1.0 - 0.09 * k
                dx = 6.0 * k * f
        elif st == 'blink':
            if name == 'vanish':
                sy = 1.0 - 0.07 * p
            elif name == 'appear':
                sx = sy = 1.18               # 现身瞬间放大
            elif name == 'swing':
                k = 1.0 - p
                dx = 18.0 * k * f
                ang = -12.0 * k * f
                smear = 1 if p < 0.8 else 0
        elif st == 'smash':
            if name == 'raise':
                dy = -13.0 * p               # 举械起身
                sy = 1.0 + 0.07 * p
                ang = 9.0 * p * f
                dx = -6.0 * p * f
            elif name == 'smash':
                k = 1.0 - p
                dy = 8.0 * k                 # 砸地压扁
                sy = 1.0 - 0.14 * k
                sx = 1.0 + 0.16 * k
                ang = -10.0 * k * f
                smear = 1 if p < 0.85 else 0
        elif st == 'laser':
            if name == 'aim':
                dx = -8.0 * p * f            # 蓄力后撤
                sy = 1.0 + 0.04 * p
            elif name == 'fire':
                k = 1.0 - p
                dx = 8.0 * k * f             # 开火前顶
                sx = 1.0 + 0.07 * k
                dy = -3.0 * k
        else:                                # melee 兜底
            if name == 'windup':
                ang = 5.0 * p * f
                dx = -3.0 * p * f
            elif name == 'swing':
                k = 1.0 - p
                dx = 12.0 * k * f
                ang = -9.0 * k * f
                smear = 1 if p < 0.75 else 0

        sx = max(0.6, min(1.5, sx))
        sy = max(0.6, min(1.5, sy))
        return sx, sy, ang, dx * self.scale, dy * self.scale, smear

    def draw(self, surf):
        img = self.anim.current()
        # 单帧立绘：用竖向呼吸/踏步起伏补一点动感
        if len(self.anim.frames) == 1:
            acting = self.action_active or self.state not in ('idle',)
            speed = 7.5 if acting else 2.8
            amp = 0.014 if acting else 0.017
            ph = math.sin(self.t * speed + self.bob_phase)
            h = max(1, int(img.get_height() * (1 + amp * ph)))
            img = pygame.transform.scale(img, (img.get_width(), h))

        # 攻击姿态：挤压拉伸 + 前后倾斜 + 前冲位移
        sx, sy, ang, dx, dy, smear = self._attack_pose()
        if abs(sx - 1.0) > 0.004 or abs(sy - 1.0) > 0.004:
            img = pygame.transform.smoothscale(
                img, (max(1, int(img.get_width() * sx)),
                      max(1, int(img.get_height() * sy))))
        if abs(ang) > 0.4:
            img = pygame.transform.rotozoom(img, ang, 1.0)

        # 素材原画默认朝右：朝左时才水平翻转（幽魂原画朝左，判断取反）
        flip = self.facing < 0
        if self.art_faces_left:
            flip = not flip
        if flip:
            img = pygame.transform.flip(img, True, False)
        if self.dead:
            alpha = max(0, int(255 * (1 - self.death_t / 0.55)))
            img = with_alpha(img, alpha)
        elif self.alpha < 1.0:
            img = with_alpha(img, max(0, int(255 * self.alpha)))
        elif self.hit_flash > 0:
            img = img.copy()
            img.fill((55, 16, 16, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if self.state == 'windup':
            img = img.copy()
            img.fill((70, 0, 0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        rect = img.get_rect(midbottom=(int(self.x + dx), int(self.y) + 6 + int(dy)))
        # 起手提示：脚下脉动的预兆圈，让玩家看清什么时候该躲
        if self.action_active and not self.dead and self.state == 'windup':
            k = 0.5 + 0.5 * math.sin(self.t * 15.0)
            rw = int((74 + 24 * k) * self.scale)
            rh = max(8, int(rw * 0.26))
            ring = pygame.Surface((rw, rh), pygame.SRCALPHA)
            pygame.draw.ellipse(ring, (255, 120, 90, int(60 + 70 * k)), ring.get_rect(), 2)
            surf.blit(ring, (int(self.x - rw / 2), int(self.y - rh / 2 + 6)))
        # 出手瞬间留一道拖影，强化挥击/冲撞的速度感
        if smear and not self.dead:
            trail = with_alpha(img, 95)
            surf.blit(trail, rect.move(-int(self.facing * 14 * self.scale), 0))
        surf.blit(img, rect)
        if self.dead:
            return

        bar_w = max(52, min(220, rect.width - 20))
        bx = int(self.x - bar_w / 2)
        by = rect.top - 14
        pygame.draw.rect(surf, (26, 26, 34), (bx - 2, by - 2, bar_w + 4, 10), border_radius=4)
        ratio = self.hp / max(1, self.max_hp)
        color = HP_RED if self.kind != 'boss' else (226, 120, 90)
        pygame.draw.rect(surf, color, (bx, by, max(1, int(bar_w * ratio)), 6), border_radius=3)
        pygame.draw.rect(surf, (12, 12, 16), (bx - 2, by - 2, bar_w + 4, 10), width=1,
                         border_radius=4)
        if self.kind in ('elite', 'boss'):
            from settings import draw_text
            draw_text(surf, self.name, (int(self.x), by - 20), 14,
                      (230, 160, 150) if self.kind == 'elite' else (240, 130, 110),
                      True, center=True)


class Projectile:
    def __init__(self, x, y, direction, damage, speed=760, color=(170, 230, 255)):
        self.x, self.y = x, y
        self.direction = direction
        self.damage = damage
        self.speed = speed
        self.color = color
        self.alive = True
        self.t = 0.0
        self.radius = 26

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.radius), int(self.y - self.radius / 2),
                           self.radius * 2, self.radius)

    def update(self, dt):
        self.x += self.direction * self.speed * dt
        self.t += dt
        if self.x < -80 or self.x > 1360:
            self.alive = False

    def draw(self, surf):
        s = pygame.Surface((self.radius * 4, self.radius * 2), pygame.SRCALPHA)
        for i, a in ((3, 40), (2, 80), (1, 150)):
            pygame.draw.ellipse(s, (*self.color, a),
                                (self.radius * 2 - self.radius * i,
                                 self.radius - self.radius * i / 2,
                                 self.radius * i * 1.6, self.radius * i))
        surf.blit(s, (self.x - self.radius * 2, self.y - self.radius))


class StoneShot:
    """绿皮妖的投石：抛物线飞向玩家所在位置，可走位/跳过"""

    def __init__(self, x, y, vx, vy, damage, gravity=1400.0):
        self.x, self.y = float(x), float(y)
        self.vx = float(vx)
        self.vy = float(vy)
        self.damage = damage
        self.gravity = gravity
        self.alive = True
        self.r = 13
        self.t = 0.0

    @property
    def rect(self):
        return pygame.Rect(int(self.x - self.r), int(self.y - self.r), self.r * 2, self.r * 2)

    def update(self, dt):
        self.t += dt
        self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.y > GROUND_Y - 6:
            self.y = GROUND_Y - 6
            self.alive = False
        if self.x < -60 or self.x > 1340:
            self.alive = False

    def draw(self, surf):
        r = self.r
        # 拖尾
        for i in range(1, 4):
            a = max(0, 80 - i * 22)
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (180, 170, 160, a), (r, r), max(2, r - i * 3))
            surf.blit(s, (self.x - r - self.vx * 0.012 * i, self.y - r - self.vy * 0.012 * i))
        pygame.draw.circle(surf, (86, 78, 72), (int(self.x), int(self.y)), r)
        pygame.draw.circle(surf, (146, 134, 118), (int(self.x - r * 0.3), int(self.y - r * 0.35)),
                           max(2, r // 2))


class LaserBeam:
    """浮游魔眼的蓄力激光：先画瞄准虚线，再喷出光柱"""

    def __init__(self, x, y, direction, aim_y, damage, charge=0.85, fire=0.6,
                 height=26, boss=False):
        self.x = float(x)
        self.y = float(y)
        self.dir = direction
        self.aim_y = float(aim_y)
        self.damage = damage
        self.charge = charge
        self.fire_time = fire
        self.height = height
        self.boss = boss
        self.phase = 'charge'
        self.t = 0.0
        self.alive = True
        self.tick = 0.0

    def start_fire(self):
        if self.phase != 'fire':
            self.phase = 'fire'
            self.t = 0.0
            self.tick = 0.0

    def update(self, dt):
        self.t += dt
        if self.phase == 'charge' and self.t >= self.charge:
            self.start_fire()
        elif self.phase == 'fire' and self.t >= self.fire_time:
            self.alive = False

    @property
    def rect(self):
        w = 1200
        x = self.x if self.dir > 0 else self.x - w
        return pygame.Rect(int(x), int(self.aim_y - self.height / 2), w, self.height)

    def draw(self, surf):
        if self.phase == 'charge':
            k = min(1.0, self.t / max(0.01, self.charge))
            a = int(70 + 130 * k)
            line = pygame.Surface((1200, 3), pygame.SRCALPHA)
            for i in range(0, 1200, 42):
                pygame.draw.rect(line, (255, 120, 190, a), (i, 0, 20, 3))
            if self.dir < 0:
                line = pygame.transform.flip(line, True, False)
                surf.blit(line, (int(self.x) - 1200, int(self.aim_y)))
            else:
                surf.blit(line, (int(self.x), int(self.aim_y)))
            # 眼睛充能
            r = int(10 + 26 * k)
            glow = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
            for i, ga in ((3, 40), (2, 90), (1, 160)):
                pygame.draw.circle(glow, (255, 150, 220, ga), (r * 2, r * 2), r + i * 4)
            surf.blit(glow, (int(self.x) - r * 2, int(self.y) - r * 2))
            return

        k = min(1.0, self.t / max(0.01, self.fire_time))
        h = max(6, int(self.height * (1.0 - 0.3 * k)))
        w = 1200
        x = int(self.x) if self.dir > 0 else int(self.x) - w
        y = int(self.aim_y - h / 2)
        for pad, alpha, color in ((10, 50, (255, 90, 180)),
                                  (4, 110, (255, 150, 220)),
                                  (0, 210, (255, 245, 252))):
            s = pygame.Surface((w, h + pad * 2), pygame.SRCALPHA)
            pygame.draw.rect(s, (*color, alpha), s.get_rect(),
                             border_radius=(h + pad * 2) // 2)
            surf.blit(s, (x, y - pad))


class GroundDrop:
    """地上的装备掉落物：落地后浮动，玩家靠近自动拾取"""

    SLOT_COLOR = {'weapon': (255, 214, 140), 'armor': (150, 210, 255),
                  'accessory': (190, 235, 170), 'boots': (220, 210, 150),
                  'lingshi': (240, 220, 150)}

    def __init__(self, x, y, iid, slot, name):
        self.x = float(x)
        self.y = float(y)
        self.iid = iid
        self.slot = slot
        self.name = name
        self.vx = random.uniform(-50, 50)
        self.vy = -280.0
        self.landed = False
        self.t = 0.0
        self.alive = True

    @property
    def rect(self):
        return pygame.Rect(int(self.x - 30), int(self.y - 56), 60, 60)

    def update(self, dt):
        self.t += dt
        if not self.landed:
            self.vy += 1500 * dt
            self.x += self.vx * dt
            self.y += self.vy * dt
            if self.y >= GROUND_Y - 4:
                self.y = GROUND_Y - 4
                self.landed = True
        self.x = max(50, min(1230, self.x))

    def draw(self, surf):
        bob = math.sin(self.t * 3) * 3 if self.landed else 0
        x, y = int(self.x), int(self.y + bob)
        color = self.SLOT_COLOR.get(self.slot, (240, 230, 200))
        glow = pygame.Surface((80, 80), pygame.SRCALPHA)
        for i, a in ((3, 45), (2, 85), (1, 130)):
            pygame.draw.circle(glow, (*color, a), (40, 40), 13 + i * 8)
        surf.blit(glow, (x - 40, y - 52))
        if self.slot == 'weapon':
            pygame.draw.line(surf, color, (x - 9, y + 8), (x + 9, y - 16), 4)
            pygame.draw.line(surf, (250, 250, 250), (x - 12, y + 6), (x - 2, y + 12), 3)
        elif self.slot == 'armor':
            pts = [(x, y - 18), (x + 12, y - 11), (x + 12, y + 5), (x, y + 13),
                   (x - 12, y + 5), (x - 12, y - 11)]
            pygame.draw.polygon(surf, color, pts, 3)
        elif self.slot == 'lingshi':
            pygame.draw.circle(surf, color, (x, y - 2), 9)
            pygame.draw.circle(surf, (255, 250, 210), (x - 3, y - 5), 3)
        else:
            pygame.draw.circle(surf, color, (x, y - 2), 10, 3)
        draw_text(surf, self.name, (x, y - 62), 14, color, True, center=True)


class ShadowBoss:
    """最终 Boss「镜中之我·玄影」。

    与主角共用同一套 PlayerFighter 动作状态机和姿势帧：三段斩、蓄力重击、
    空中跳斩、冲刺斩都由内部 AI 触发；伤害/血量/防御仍用 Boss 模板数值。
    对外提供与 Monster 一致的字段，方便战斗场景统一更新、绘制与结算。
    """

    def __init__(self, spec, images, x=980):
        self.spec = spec
        self.kind = 'boss'
        self.name = spec['name']
        self.layer = spec.get('layer', 15)
        self.max_hp = int(spec['hp'])
        self.hp = self.max_hp
        self.atk = int(spec['atk'])
        self.dfn = int(spec['def'])
        self.spd = spec.get('spd', 11)
        self.scale = spec.get('scale', 1.0)
        self.flying = False
        self.events = []
        self.dead = False
        self.death_t = 0.0
        self.hit_flash = 0.0
        # 场景里野猪冲撞判定会读 charging/charge_hit，这里显式跳过那套逻辑
        self.charging = False
        self.charge_hit = True
        self.stop_dist = 112
        self.body_w = P_BODY_W
        self.body_h = P_BODY_H

        self.f = PlayerFighter(images, x=x)
        # 战斗结算/死亡动画分支会统一访问 m.anim，给一个单帧占位动画
        self.anim = Animation([images['idle']], fps=1, loop=False)
        f = self.f
        f.max_hp = self.max_hp
        f.hp = self.max_hp
        f.atk = self.atk
        f.dfn = self.dfn
        f.crit = 0.05
        f.facing = -1

        self.ai_pause = 1.1          # 对白刚结束，先停一拍
        self.charge_release_in = -1.0
        self.air_done = False
        self.slam_pending = False

    # ---- 位置/碰撞全部代理给内部 Fighter，避免两份坐标 ----
    @property
    def x(self):
        return self.f.x

    @x.setter
    def x(self, v):
        self.f.x = float(v)

    @property
    def y(self):
        return self.f.y

    @y.setter
    def y(self, v):
        self.f.y = float(v)

    @property
    def facing(self):
        return self.f.facing

    @facing.setter
    def facing(self, v):
        self.f.facing = v

    @property
    def rect(self):
        return self.f.rect

    def attack_hitbox(self):
        """判定范围比主角本体宽 35%：镜像的剑势更霸道，压得玩家不敢贴脸。"""
        box = self.f.attack_hitbox()
        w = int(box.width * 1.35)
        h = int(box.height * 1.06)
        x = box.x if self.f.facing > 0 else box.right - w
        return pygame.Rect(int(x), int(box.centery - h / 2), w, h)

    def take_damage(self, dmg, knock=0.0, direction=1):
        """Boss 不吃玩家 Fighter 的受击无敌帧，只做小幅击退与死亡处理。"""
        if self.dead:
            return dmg
        self.hp -= int(dmg)
        self.hit_flash = 0.1
        if knock:
            self.f.x = max(40, min(1240, self.f.x + direction * knock * 0.22))
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            self.death_t = 0.0
            self.f.dead = True
            self.f.state = 'hurt'
        return dmg

    def update(self, dt, player):
        f = self.f
        if self.dead:
            self.death_t += dt
            f.update(dt, 0)
            return

        self.hit_flash = max(0.0, self.hit_flash - dt)
        self.ai_pause = max(0.0, self.ai_pause - dt)
        dx = player.x - f.x
        dist = abs(dx)
        toward = 1 if dx > 0 else -1
        # 索敌：按玩家当前速度做一点提前量，追人不再慢半拍
        pvx = getattr(player, 'vx', 0.0) or 0.0
        lead = 0.16 if abs(pvx) > 60 else 0.0
        aim_x = max(40.0, min(1240.0, player.x + pvx * lead))
        aim_dx = aim_x - f.x
        aim_dist = abs(aim_dx)
        aim_toward = 1 if aim_dx > 0 else -1
        axis = 0
        # 不管是出招、起跳还是冲刺，始终面向玩家，绕背偷刀不再生效
        f.facing = toward

        if f.charging:
            # 蓄力到点释放；够不到玩家就先不收招，等贴上再砍，避免空劈
            if self.charge_release_in > 0:
                self.charge_release_in -= dt
                if self.charge_release_in <= 0:
                    if self.can_reach(player):
                        f.release_charge()
                    else:
                        # 玩家跑开了：收功继续追，不在原地空砍
                        f.charging = False
                        f.charge_t = 0.0
                        f.heavy_cd = 0.5
                        f.state = 'idle'
                        self.charge_release_in = -1.0
        elif f.attack_t < 0 and f.dash_atk_t < 0 and f.on_ground:
            acted = False
            if self.ai_pause <= 0:
                reachable = self.can_reach(player)
                if aim_dist > 280 and f.dash_atk_cd <= 0:
                    # 远距离冲刺斩，朝预判点突进
                    if abs(aim_dx) > 6:
                        f.facing = aim_toward
                    if f.dash_atk():
                        acted = True
                        self.ai_pause = 0.5
                elif dist < 158 and reachable:
                    # 判定框能盖住玩家才挥剑；够不到就先走过去
                    if f.attack():
                        acted = True
                        if f.combo >= 3:
                            self.ai_pause = random.uniform(0.85, 1.35)
                elif dist < 210 and reachable and f.heavy_cd <= 0 and random.random() < 0.6:
                    if f.begin_charge():
                        self.charge_release_in = random.uniform(0.7, 1.0)
                        acted = True
                elif dist < 260 and f.air_cd <= 0 and random.random() < 0.5:
                    if f.jump():
                        self.air_done = False
                        self.ai_pause = 0.3
                        acted = True
            if not acted and f.attack_t < 0 and f.dash_atk_t < 0 and not f.charging:
                # 走位：朝预判点逼近，贴太近略微拉开
                if aim_dist > 118:
                    axis = aim_toward
                elif dist < 76:
                    axis = -toward

        # 空中过顶点后下劈
        if not f.on_ground and not self.air_done and f.vy > 140:
            if f.air_attack():
                self.air_done = True

        f.update(dt, axis)
        # 冲刺/位移后可能越过玩家，收尾再校一次朝向，保证判定始终朝着玩家
        if abs(player.x - f.x) > 4:
            f.facing = 1 if player.x > f.x else -1
        if f.slam_pending:
            f.slam_pending = False
            self.slam_pending = True

    def can_reach(self, player):
        """判断当前朝向的剑势能不能真的覆盖到玩家身体（严格命中）。"""
        f = self.f
        if abs(player.x - f.x) > 4:
            f.facing = 1 if player.x > f.x else -1
        return self.attack_hitbox().colliderect(player.rect)

    def draw(self, surf):
        self.f.draw(surf)
