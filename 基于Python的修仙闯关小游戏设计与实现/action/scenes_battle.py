# -*- coding: utf-8 -*-
"""scenes_battle.py —— 横版动作战斗：移动、跳跃、挥剑、剑气、闪避"""
import math
import random

import pygame

import config
from audio import get_audio
from backdrop import build_arena, build_vignette
from effects import (FloatingText, HitSpark, Particle, ScreenShake, Shockwave,
                     SlashArc)
from entities import (GroundDrop, LaserBeam, Monster, PlayerFighter, Projectile,
                      ShadowBoss, StoneShot)
from monsters import make_monster
from assets import load_shadow_images
from scene_base import Scene
from settings import (GOLD, GOLD_DIM, GROUND_Y, HEIGHT, HP_RED, MP_BLUE, QI_CYAN,
                      TEXT, TEXT_DIM, WHITE, WIDTH, draw_text, get_font)
from ui import Button, buff_tokens, draw_bar, draw_panel, wrap_buffs

COMBO_MULT = (1.0, 1.05, 1.42)
NODE_TITLE = {'battle': '小怪拦路', 'elite': '精英强敌', 'boss': '守关之魔'}


class BattleScene(Scene):
    def __init__(self, game):
        super().__init__(game)
        self.bg = build_arena()
        self.fighter = None
        self.monsters = []
        self.projectiles = []
        self.floats = []
        self.particles = []
        self.slashes = []
        self.sparks = []
        self.shake = ScreenShake()
        self.hitstop = 0.0
        self.t = 0.0
        self.node_kind = 'battle'
        self.result = None
        self.end_timer = 0.0
        self.paused = False
        self.kills = 0
        self.hit_combo = 0
        self.combo_timer = 0.0
        self.banner = ''
        self.stage_title = ''
        self.banner_t = 0.0
        self.spawned = []
        self.ember_t = 0.0
        self.charge_fx_t = 0.0
        self.keys = set()
        # 怪物招式产物
        self.enemy_shots = []
        self.beams = []
        self.waves = []
        self.drops = []
        self.drop_hint_shown = False
        self.intro_lines = []
        self.intro_i = 0
        self.intro_active = False
        self.intro_t = 0.0

        self.pause_buttons = [
            Button((520, 372, 240, 52), '继续战斗', self.resume, 20),
            Button((520, 434, 240, 52), '退出关卡（存进度）', self.exit_level_save, 18),
            Button((520, 496, 240, 52), '放弃秘境', self.give_up, 20),
        ]
        # 战败时的复活丹询问（手动确认，不再自动嗑药）
        self.revive_prompt = False
        self.revive_buttons = [
            Button((460, 412, 170, 54), '使用复活丹', self.confirm_revive, 19),
            Button((650, 412, 170, 54), '放弃', self.decline_revive, 19),
        ]

    # ---------------- 初始化 ----------------
    def on_enter(self, node_kind='battle', **kwargs):
        self.node_kind = node_kind
        self.finish_guard = False
        self.demo_t = 0.0
        game = self.game
        p = game.player
        run = game.run
        mods = run.mods if run else {}

        self.fighter = PlayerFighter(game.player_images, x=300)
        f = self.fighter
        f.max_hp = int(p.max_hp() * mods.get('hp_mult', 1.0))
        f.hp = max(1, int(f.max_hp * (p.hp if p.hp > 0 else 1.0)))
        f.max_mp = p.max_mp()
        f.mp = max(0, int(f.max_mp * p.mp))
        f.atk = p.atk() * mods.get('atk_mult', 1.0)
        f.dfn = p.def_() * mods.get('def_mult', 1.0)
        f.crit = min(0.75, p.crit() + mods.get('crit_add', 0.0))
        f.spd = p.spd() + mods.get('spd_add', 0)
        f.on_skill = self.spawn_projectile

        self.atk_mult = mods.get('atk_mult', 1.0)
        self.lifesteal = mods.get('lifesteal', 0.0)
        self.thorns = mods.get('thorns', 0.0)
        self.crit_add = mods.get('crit_add', 0.0)
        self.cast_cost = int(12 * mods.get('cast_cost_mult', 1.0))

        # 生成怪物
        self.monsters = []
        layer = run.layer if run else 1
        rng = run.rng if run else random.Random()
        if node_kind == 'boss':
            boss_spec = make_monster('boss', layer, rng)
            if boss_spec.get('solo'):
                # 最终 Boss 是主角的黑化镜像，一对一决斗
                specs = [boss_spec]
                xs = [980]
            else:
                specs = [boss_spec]
                specs += [make_monster('battle', layer, rng) for _ in range(2)]
                xs = [980, 800, 1160]
        elif node_kind == 'elite':
            spec = make_monster('elite', layer, rng)
            # 精英固定用体格魁梧的怪，避免飘浮系当精英缺少压迫感
            if spec['sprite'] in ('ghost', 'eyeball', 'skeleton'):
                spec['sprite'] = 'orc'
                spec['flying'] = False
                spec['name'] = '精英·山魈'
            spec['scale'] = spec.get('scale', 1.0) * 1.2
            specs = [spec] + [make_monster('battle', layer, rng) for _ in range(2)]
            xs = [930, 780, 1100]
        else:
            count = rng.randint(4, 5)
            specs = [make_monster('battle', layer, rng) for _ in range(count)]
            xs = [750, 860, 970, 1080, 1190][:count]
        for spec, x in zip(specs, xs):
            if spec.get('sprite') == 'shadow':
                # 最终 Boss：复用主角动作状态机的黑化剑客
                m = ShadowBoss(spec, load_shadow_images(), x)
            else:
                anims = game.monster_anims.get(spec['sprite']) or next(iter(game.monster_anims.values()))
                m = Monster(spec, anims, x, flying=spec['flying'], scale=spec['scale'])
                m._applied = False
            self.monsters.append(m)
            self.spawned.append([x, 0.0])

        self.projectiles = []
        self.floats = []
        self.particles = []
        self.slashes = []
        self.sparks = []
        self.result = None
        self.paused = False
        self.revive_prompt = False
        self.kills = 0
        self.hit_combo = 0
        self.combo_timer = 0.0
        self.kills_this_fight = 0
        self.t = 0.0
        self.end_timer = 0.0
        self.stage_title = f'第 {layer} 层 · {NODE_TITLE.get(node_kind, "战斗")}'
        if node_kind == 'boss' and layer == config.DUNGEON_LAYERS:
            self.stage_title = f'第 {layer} 层 · 最终之敌'
        self.banner = self.stage_title
        self.banner_t = 2.0

        # 最终 Boss 的三句开场对白（按键推进，说完才开打）
        self.intro_lines = []
        self.intro_i = 0
        self.intro_active = False
        self.intro_t = 0.0
        if node_kind == 'boss' and layer == config.DUNGEON_LAYERS:
            boss_name = next((m.name for m in self.monsters if m.kind == 'boss'),
                             '镜中之我·玄影')
            self.intro_lines = [
                (boss_name, '你终于走到这了'),
                ('主角', '你是谁'),
                (boss_name, '我就是你，来和我打吧，让我称量称量你'),
            ]
            self.intro_active = True
            self.banner_t = 0.0
        self.keys = set()
        self.enemy_shots = []
        self.beams = []
        self.waves = []
        self.drops = []
        self.drop_hint_shown = False

    # ---------------- 输入 ----------------
    def handle_event(self, event):
        # 复活丹询问：只响应“使用/放弃”，战斗输入全部拦下
        if self.revive_prompt:
            for b in self.revive_buttons:
                if b.handle_event(event):
                    break
            return
        # 最终 Boss 开场对白：只响应推进/跳过，战斗输入全部拦下
        if self.intro_active:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.next_intro()
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER,
                                 pygame.K_j):
                    self.next_intro()
                elif event.key == pygame.K_ESCAPE:
                    self.close_intro()
            return
        # 自己维护按键状态：输入法/焦点丢失时 get_pressed 可能拿不到按键
        if event.type == pygame.KEYUP:
            self.keys.discard(event.key)
            if event.key == pygame.K_j and not self.result and not self.paused:
                self.release_charge()
            return
        if event.type == pygame.WINDOWFOCUSLOST:
            self.keys.clear()
            self.cancel_charge()
            return
        if self.result:
            return
        if event.type == pygame.KEYDOWN:
            self.keys.add(event.key)
            if event.key == pygame.K_ESCAPE:
                self.paused = not self.paused
                self.keys.clear()
                self.cancel_charge()
                return
            if self.paused:
                return
            if event.key in (pygame.K_1, pygame.K_KP1):
                self.use_potion('huiqi')
            elif event.key in (pygame.K_2, pygame.K_KP2):
                self.use_potion('ningshen')
            elif event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                if self.fighter.jump():
                    self.spawn_dust(self.fighter.x, GROUND_Y, 6, (150, 160, 180))
            elif event.key == pygame.K_j:
                self.press_attack()
            elif event.key == pygame.K_k:
                if self.fighter.cast_skill(self.cast_cost):
                    self.shake.shake(4, 0.12)
                elif self.fighter.mp < self.cast_cost:
                    self.push_text(self.fighter.x, self.fighter.y - 140, '灵力不足', MP_BLUE, 18)
            elif event.key in (pygame.K_l, pygame.K_LSHIFT, pygame.K_RSHIFT):
                if self.fighter.dash():
                    self.spawn_dust(self.fighter.x, GROUND_Y, 8, (120, 200, 220))
        if self.paused:
            for b in self.pause_buttons:
                if b.handle_event(event):
                    break

    # ---------------- 开场对白 ----------------
    def next_intro(self):
        """推进一句对白，最后一句之后开打。"""
        if not self.intro_active:
            return
        self.intro_i += 1
        self.intro_t = 0.0
        if self.intro_i >= len(self.intro_lines):
            self.close_intro()

    def close_intro(self):
        self.intro_active = False
        self.intro_i = max(0, len(self.intro_lines) - 1)
        self.banner_t = 1.6
        self.keys.clear()

    def cancel_charge(self):
        """暂停/失焦时取消蓄力，避免松手事件丢失后卡在蓄力状态。"""
        f = getattr(self, 'fighter', None)
        if f is not None and f.charging:
            f.charging = False
            f.charge_t = 0.0
            f.state = 'idle'

    def resume(self):
        self.paused = False

    def use_potion(self, iid):
        """局内服用丹药：1 回气丹回气血，2 凝神丹回灵力（秘境里只有这两种）。"""
        p = self.game.player
        f = self.fighter
        name = '回气丹' if iid == 'huiqi' else '凝神丹'
        if p.bag.get(iid, 0) <= 0:
            self.push_text(f.x, f.y - 150, f'没有{name}了', (222, 150, 140), 18)
            return
        if iid == 'huiqi':
            if f.hp >= f.max_hp - 0.5:
                self.push_text(f.x, f.y - 150, '气血已满', (222, 150, 140), 18)
                return
            p.remove_item(iid)
            healed = int(f.max_hp * 0.5)
            f.heal(healed)
            self.push_text(f.x, f.y - 150, '回气丹 · 气血 +50%', (140, 230, 160), 20)
            for _ in range(12):
                self.particles.append(Particle(f.x, f.y - 70, (140, 230, 160), life=0.45))
        else:
            if f.mp >= f.max_mp - 0.5:
                self.push_text(f.x, f.y - 150, '灵力已满', MP_BLUE, 18)
                return
            p.remove_item(iid)
            f.mp = float(f.max_mp)
            self.push_text(f.x, f.y - 150, '凝神丹 · 灵力回满', MP_BLUE, 20)
            for _ in range(12):
                self.particles.append(Particle(f.x, f.y - 70, (110, 200, 255), life=0.45))

    def exit_level_save(self):
        """关卡内退出：把当前秘境进度写盘，下次进入可选继续并重打本层。"""
        run = self.game.run
        self.paused = False
        if run is not None and not run.finished and not run.result:
            # 只记录层进度，不保留战斗中的残血：重进本层从头开打
            run.hp = self.game.player.hp
            run.mp = self.game.player.mp
            self.game.pending_run = run.to_dict()
            self.game.save()
            self.game.notify(f'第 {run.layer} 层进度已保存，可从秘境继续挑战',
                             (140, 210, 200), 3.4)
        self.game.run = None
        self.game.goto('cultivation')

    def give_up(self):
        run = self.game.run
        lost = run.on_lose() if run else 0
        self.game.player.hp = 1.0
        self.game.goto('result', win=False, lost_lingshi=lost)

    def do_attack(self):
        f = self.fighter
        # 没有按方向键时，自动面向最近的敌人，避免"朝着空气挥剑"
        alive = [m for m in self.monsters if not m.dead]
        moving = any(k in self.keys for k in
                     (pygame.K_a, pygame.K_d, pygame.K_LEFT, pygame.K_RIGHT))
        if alive and not moving:
            target = min(alive, key=lambda m: abs(m.x - f.x))
            if abs(target.x - f.x) > 6:
                f.facing = 1 if target.x > f.x else -1
        if f.attack():
            combo = max(1, f.combo)
            get_audio().play('slash_mid' if combo == 3 else 'slash_light')
            self.slashes.append(SlashArc(f.x + f.facing * 30, f.y - 70, f.facing,
                                         radius=62 + combo * 8,
                                         color=(255, 248, 214), life=0.2,
                                         reverse=(combo % 2 == 0)))

    # ---------------- 新招式 ----------------
    def press_attack(self):
        """J 键按下：空中→跳斩；移动且离怪较远→冲刺斩；否则起手蓄力（点按=普通三段斩）。"""
        f = self.fighter
        if f.dead:
            return
        alive = [m for m in self.monsters if not m.dead]
        moving = any(k in self.keys for k in
                     (pygame.K_a, pygame.K_d, pygame.K_LEFT, pygame.K_RIGHT))
        nearest = min((abs(m.x - f.x) for m in alive), default=9999)
        if not f.on_ground:
            if f.air_attack():
                get_audio().play('slash_air')
                self.slashes.append(SlashArc(f.x + f.facing * 16, f.y - 56, f.facing,
                                             radius=92, color=(200, 236, 255), life=0.26))
                self.spawn_dust(f.x, f.y, 6, (180, 225, 255))
                self.push_text(f.x, f.y - 150, '跳斩', (186, 232, 255), 20)
                return True
        elif moving and nearest > 150 and f.dash_atk():
            get_audio().play('slash_dash')
            self.slashes.append(SlashArc(f.x + f.facing * 46, f.y - 64, f.facing,
                                         radius=86, color=(255, 234, 186), life=0.24))
            self.spawn_dust(f.x, GROUND_Y - 6, 10, (205, 214, 224))
            self.push_text(f.x, f.y - 150, '冲刺斩', (255, 230, 168), 20)
            return True
        if f.begin_charge():
            for _ in range(8):
                self.particles.append(Particle(f.x + random.uniform(-16, 16),
                                               f.y - random.uniform(20, 80),
                                               (255, 236, 180), vy=-90, size=2, life=0.35,
                                               gravity=-40))
            return True
        self.do_attack()
        return False

    def release_charge(self):
        """J 松开：点按走普通挥剑，长按释放蓄力重击。"""
        f = self.fighter
        if not f.charging:
            return
        held = f.charge_t
        if held < 0.18:
            f.charging = False
            f.charge_t = 0.0
            self.do_attack()
            return
        power = f.release_charge()
        get_audio().play('slash_heavy')
        radius = int(76 + 46 * (power - 1.0))
        color = (255, 246, 210) if power < 1.9 else (255, 206, 132)
        self.slashes.append(SlashArc(f.x + f.facing * 40, f.y - 70, f.facing,
                                     radius=radius, color=color, life=0.3))
        self.waves.append(Shockwave(f.x + f.facing * 26, GROUND_Y - 10,
                                    int(80 + 46 * (power - 1.0)), color=(255, 206, 150)))
        self.shake.shake(int(6 + 8 * (power - 1.0)), 0.2)
        self.push_text(f.x, f.y - 156, '重击' if power < 1.9 else '重击 · 蓄满',
                       (255, 214, 150), 21)
        for _ in range(int(10 + 12 * (power - 1.0))):
            self.particles.append(Particle(f.x + random.uniform(-24, 24), f.y - 70,
                                           (255, 222, 150), life=0.4, gravity=120))

    def spawn_projectile(self, f):
        dmg = int(f.atk * 1.9)
        self.projectiles.append(Projectile(f.x + f.facing * 40, f.y - 78,
                                           f.facing, dmg, 820))
        self.shake.shake(3, 0.1)
        for _ in range(10):
            self.particles.append(Particle(f.x + f.facing * 30, f.y - 70,
                                           (150, 230, 255), life=0.4))

    # ---------------- 更新 ----------------
    def update(self, dt):
        self.t += dt
        self.banner_t = max(0, self.banner_t - dt)
        if self.revive_prompt:
            # 等玩家决定吃不吃复活丹，战场定格
            return
        if self.intro_active:
            # 对白期间战场定格，只让画面轻微呼吸
            self.intro_t += dt
            for m in self.monsters:
                m.anim.update(dt * 0.35)
            self.update_effects(dt)
            return
        if self.result:
            self.end_timer += dt
            for m in self.monsters:
                if m.dead:
                    m.death_t += dt
                    m.anim.update(dt)
            self.update_effects(dt)
            if self.end_timer > 1.4:
                self.finish()
            return
        if self.paused:
            return

        if getattr(self.game, 'demo_mode', False):
            self.demo_t += dt
            alive = [m for m in self.monsters if not m.dead]
            if alive:
                target = min(alive, key=lambda m: abs(m.x - self.fighter.x))
                self.fighter.facing = 1 if target.x > self.fighter.x else -1
                if self.demo_t > 0.72:
                    self.demo_t = 0
                    self.do_attack()

        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer <= 0:
            self.hit_combo = 0

        step = dt
        if self.hitstop > 0:
            self.hitstop -= dt
            step = dt * 0.12
        self.shake.update(dt)

        keys = pygame.key.get_pressed()
        axis = 0
        left = (keys[pygame.K_a] or keys[pygame.K_LEFT]
                or pygame.K_a in self.keys or pygame.K_LEFT in self.keys)
        right = (keys[pygame.K_d] or keys[pygame.K_RIGHT]
                 or pygame.K_d in self.keys or pygame.K_RIGHT in self.keys)
        if left:
            axis -= 1
        if right:
            axis += 1
        self.fighter.update(step, axis)
        self.fighter.mp = min(self.fighter.max_mp, self.fighter.mp + 1.6 * step)

        # 跳斩落地冲击波 / 蓄力灵气汇聚
        if self.fighter.slam_pending:
            self.fighter.slam_pending = False
            self.handle_slam()
        if self.fighter.charging:
            self.charge_fx_t += dt
            if self.charge_fx_t > 0.055:
                self.charge_fx_t = 0
                ang = random.uniform(-math.pi, 0)
                r = random.uniform(46, 74)
                self.particles.append(Particle(
                    self.fighter.x + math.cos(ang) * r,
                    self.fighter.y - 46 + math.sin(ang) * r,
                    (255, 228, 150), vx=-math.cos(ang) * 130, vy=-math.sin(ang) * 130,
                    size=2, life=0.32, gravity=0))

        # 火盆余烬
        self.ember_t += dt
        if self.ember_t > 0.09:
            self.ember_t = 0
            self.particles.append(Particle(random.choice([70, 1210]),
                                           random.uniform(440, 462),
                                           random.choice([(255, 190, 110), (255, 150, 70)]),
                                           vx=random.uniform(-18, 18),
                                           vy=random.uniform(-70, -30),
                                           size=2, life=random.uniform(0.5, 1.1),
                                           gravity=-10))

        for m in self.monsters:
            m.update(step, self.fighter)

        self.resolve_player_hits()
        self.resolve_shadow_hits()
        self.resolve_shadow_slam()
        self.process_monster_events()
        self.resolve_charge_hits()
        self.update_projectiles(step)
        self.update_enemy_shots(step)
        self.update_beams(step)
        self.update_drops(dt)
        self.update_effects(dt)

        if self.fighter.dead and not self.result:
            if self.game.player.bag.get('fuhuo', 0) > 0:
                # 有复活丹也不自动嗑，先问玩家
                self.revive_prompt = True
                self.keys.clear()
                self.cancel_charge()
            else:
                self.result = 'lose'
                self.end_timer = 0.0
                self.banner = '道心崩碎'
        elif all(m.dead for m in self.monsters) and self.monsters and not self.result:
            alive = [m for m in self.monsters if not m.dead]
            if not alive:
                self.result = 'win'
                self.end_timer = 0.0
                self.banner = '秘境肃清'

    def update_effects(self, dt):
        self.floats = [f for f in self.floats if f.update(dt)]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.slashes = [s for s in self.slashes if s.update(dt)]
        self.sparks = [s for s in self.sparks if s.update(dt)]
        self.waves = [w for w in self.waves if w.update(dt)]

    def resolve_player_hits(self):
        f = self.fighter
        if f.attack_t < 0 or f.hit_done:
            return
        kind = f.atk_kind
        if kind == 'air':
            lo, hi, mult, knock = 0.03, 0.34, 1.55, 26
        elif kind == 'dash':
            lo, hi, mult, knock = 0.03, 0.30, 1.30, 22
        elif kind == 'heavy':
            lo, hi, mult, knock = 0.10, 0.36, f.heavy_power, 44
        else:
            lo, hi, mult, knock = 0.05, 0.20, 1.0, 10
        if not (lo <= f.attack_t <= hi):
            return
        hitbox = f.attack_hitbox()
        if kind == 'dash':
            hitbox = hitbox.union(pygame.Rect(
                int(hitbox.centerx - (120 if f.facing > 0 else -40)), hitbox.y, 120, hitbox.h))
        elif kind == 'air':
            hitbox = hitbox.inflate(16, 30)
        hit_any = False
        for m in self.monsters:
            if m.dead:
                continue
            if hitbox.colliderect(m.rect):
                combo = max(1, f.combo)
                if kind == 'normal':
                    base = f.atk * COMBO_MULT[combo - 1] * random.uniform(0.92, 1.08)
                    kb = 26 if combo == 3 else 10
                else:
                    base = f.atk * mult * random.uniform(0.92, 1.08)
                    kb = knock
                crit = random.random() < f.crit
                if crit:
                    base *= 1.9
                dmg = max(1, int(base - m.dfn * 0.45))
                if kind == 'normal' and combo == 3:
                    dmg = int(dmg * 1.15)
                m.take_damage(dmg, knock=kb, direction=f.facing)
                get_audio().play('crit' if crit else 'hit')
                hit_any = True
                self.hit_combo += 1
                self.combo_timer = 1.6
                self.push_text(m.x + random.uniform(-12, 12), m.y - m.body_h - 10,
                               ('暴击 %d' % dmg) if crit else str(dmg),
                               (255, 220, 120) if crit else (255, 245, 225),
                               34 if crit else (28 if kind != 'normal' else 24))
                self.sparks.append(HitSpark(m.x, m.y - m.body_h * 0.6,
                                            (255, 240, 190) if crit else (255, 220, 180),
                                            0.24 if kind != 'normal' else 0.22,
                                            40 if crit or kind != 'normal' else 24))
                self.spawn_dust(m.x, m.y - m.body_h * 0.4, 6, (255, 210, 160))
                self.shake.shake(12 if crit else (9 if kind != 'normal' else 5), 0.18)
                if m.dead:
                    self.on_monster_killed(m)
        if hit_any:
            f.hit_done = True
            self.hitstop = 0.075 if kind != 'normal' else 0.055

    def handle_slam(self):
        """跳斩落地：脚下冲击波 + 范围伤害。"""
        f = self.fighter
        self.waves.append(Shockwave(f.x, GROUND_Y - 8, 132, color=(190, 226, 255)))
        self.spawn_dust(f.x, GROUND_Y - 6, 16, (198, 226, 255))
        self.shake.shake(11, 0.22)
        dmg = max(1, int(f.atk * 0.9))
        for m in self.monsters:
            if m.dead:
                continue
            if abs(m.x - f.x) < 120 and abs(m.y - f.y) < 150:
                dealt = max(1, int(dmg - m.dfn * 0.45))
                m.take_damage(dealt, knock=18, direction=f.facing)
                self.push_text(m.x, m.y - m.body_h - 10, str(dealt), (200, 236, 255), 22)
                if m.dead:
                    self.on_monster_killed(m)

    def resolve_shadow_hits(self):
        """玄影复用主角招式的命中判定：窗口/倍率与玩家一致，伤害走 Boss 攻击。"""
        p = self.fighter
        for m in self.monsters:
            if not isinstance(m, ShadowBoss) or m.dead:
                continue
            f = m.f
            if f.attack_t < 0 or f.hit_done:
                continue
            kind = f.atk_kind
            if kind == 'air':
                lo, hi, mult, knock = 0.03, 0.34, 1.45, 26
            elif kind == 'dash':
                lo, hi, mult, knock = 0.03, 0.30, 1.25, 22
            elif kind == 'heavy':
                lo, hi, mult, knock = 0.10, 0.36, f.heavy_power, 40
            else:
                combo = max(1, f.combo)
                lo, hi, mult, knock = 0.05, 0.20, COMBO_MULT[combo - 1], 12
            if not (lo <= f.attack_t <= hi):
                continue
            hitbox = m.attack_hitbox()          # 玄影判定比主角宽 35%
            if kind == 'dash':
                hitbox = hitbox.union(pygame.Rect(
                    int(hitbox.centerx - (150 if f.facing > 0 else -50)),
                    hitbox.y, 150, hitbox.h))
            elif kind == 'air':
                hitbox = hitbox.inflate(24, 34)
            if not hitbox.colliderect(p.rect):
                continue
            f.hit_done = True
            dealt = self.hurt_player(f.atk * mult * random.uniform(0.92, 1.08),
                                     m, knock, color=(232, 150, 255))
            radius = (62 + max(1, f.combo) * 8) * 1.35
            if kind == 'heavy':
                radius = 96 * max(1.0, f.heavy_power)
            self.slashes.append(SlashArc(
                m.x + f.facing * 42, m.y - 72, f.facing,
                radius=radius, color=(226, 170, 255), life=0.2))
            if dealt:
                get_audio().play('hit')

    def resolve_shadow_slam(self):
        """玄影跳斩落地：紫色冲击波 + 范围伤害。"""
        for m in self.monsters:
            if not isinstance(m, ShadowBoss) or m.dead or not m.slam_pending:
                continue
            m.slam_pending = False
            f = m.f
            self.waves.append(Shockwave(m.x, GROUND_Y - 8, 172, color=(214, 150, 255)))
            self.spawn_dust(m.x, GROUND_Y - 6, 18, (214, 170, 240))
            self.shake.shake(12, 0.24)
            p = self.fighter
            if abs(p.x - m.x) < 161 and abs(p.y - m.y) < 160 and p.on_ground:
                self.hurt_player(f.atk * 0.95, m, 22, color=(232, 150, 255))

    def hurt_player(self, raw, source=None, knock=0.0, color=(255, 140, 120)):
        """统一的玩家受伤入口：飘字、震屏、荆棘反伤。"""
        f = self.fighter
        dmg = f.take_damage(max(1, int(raw - f.dfn * 0.35)))
        if not dmg:
            return 0
        self.push_text(f.x, f.y - 130, '-' + str(dmg), color, 26)
        self.shake.shake(8, 0.2)
        self.sparks.append(HitSpark(f.x, f.y - 70, color, 0.2, 26))
        self.spawn_dust(f.x, f.y - 60, 8, color)
        if knock and source is not None and abs(source.x - f.x) > 1:
            f.x += (1 if f.x > source.x else -1) * min(30, knock * 0.8)
            f.x = max(40, min(1240, f.x))
        if self.thorns > 0 and hasattr(source, 'take_damage'):
            back = max(1, int(dmg * self.thorns))
            source.take_damage(back)
            self.push_text(source.x, source.y - source.body_h, str(back), (170, 230, 220), 18)
        return dmg

    def process_monster_events(self):
        """处理怪物招式产生的事件：近战判定、投石、重砸、激光、瞬移"""
        f = self.fighter
        for m in self.monsters:
            if not m.events:
                continue
            for ev in m.events:
                kind = ev[0]
                if kind == 'melee':
                    mult, knock, box = ev[1], ev[2], ev[3]
                    if box.colliderect(f.rect):
                        self.hurt_player(m.atk * mult * random.uniform(0.92, 1.08), m, knock)
                    self.slashes.append(SlashArc(m.x + m.facing * 32, m.y - m.body_h * 0.7,
                                                 m.facing, radius=int(52 * m.scale),
                                                 color=(255, 176, 150), life=0.18))
                elif kind == 'stone':
                    sx, sy, facing, mult, atk, tx, ty = ev[1:8]
                    # 按 0.62 秒的飞行时间反推抛物线速度，保证“瞄得准但要躲”
                    t_fly = 0.62
                    g = 1400.0
                    vx = (tx - sx) / t_fly
                    vy = (ty - sy) / t_fly - 0.5 * g * t_fly
                    self.enemy_shots.append(
                        StoneShot(sx, sy, vx, vy, atk * mult, gravity=g))
                    self.spawn_dust(sx, sy, 4, (160, 150, 135))
                elif kind == 'smash':
                    mult, radius, box = ev[1], ev[2], ev[3]
                    self.waves.append(Shockwave(m.x, GROUND_Y - 8, radius))
                    self.shake.shake(13, 0.32)
                    self.spawn_dust(m.x, GROUND_Y - 6, 18, (205, 175, 145))
                    in_box = box.colliderect(f.rect)
                    in_wave = abs(f.x - m.x) < radius * 0.8
                    if f.on_ground and (in_box or in_wave):
                        self.hurt_player(m.atk * mult, m, 20, color=(255, 170, 120))
                    elif in_box:
                        self.hurt_player(m.atk * mult * 0.7, m, 12, color=(255, 170, 120))
                elif kind == 'aim':
                    beam = LaserBeam(ev[1] + ev[3] * 24, ev[2], ev[3], ev[4],
                                     m.atk * (0.85 if m.kind == 'boss' else 0.75),
                                     charge=0.70 if m.kind == 'boss' else 0.85,
                                     fire=0.90 if m.kind == 'boss' else 0.60,
                                     height=48 if m.kind == 'boss' else 26,
                                     boss=m.kind == 'boss')
                    self.beams.append(beam)
                    m._beam = beam
                    self.spawn_dust(ev[1], ev[2], 6, (235, 150, 220))
                elif kind == 'fire':
                    beam = getattr(m, '_beam', None)
                    if beam is not None and beam.alive:
                        beam.start_fire()
                    self.shake.shake(7, 0.16)
                elif kind == 'vanish':
                    for _ in range(12):
                        self.particles.append(Particle(ev[1], ev[2], (160, 140, 225),
                                                       life=0.55))
                elif kind == 'blink':
                    for _ in range(16):
                        self.particles.append(Particle(ev[1], ev[2], (185, 160, 240),
                                                       life=0.5))
                elif kind == 'dust':
                    self.spawn_dust(ev[1], ev[2], 3, (195, 175, 155))
            m.events.clear()

    def resolve_charge_hits(self):
        """野猪冲撞：贴身撞到玩家时结算一次"""
        f = self.fighter
        for m in self.monsters:
            if m.dead or not m.charging or m.charge_hit:
                continue
            if m.rect.colliderect(f.rect):
                m.charge_hit = True
                self.hurt_player(m.atk * 1.15 * random.uniform(0.95, 1.1), m, 32)
                self.shake.shake(10, 0.22)

    def update_enemy_shots(self, dt):
        f = self.fighter
        for s in self.enemy_shots:
            s.update(dt)
            if not s.alive:
                self.spawn_dust(s.x, GROUND_Y - 6, 4, (150, 140, 128))
                continue
            if s.rect.colliderect(f.rect):
                self.hurt_player(s.damage, s, 12, color=(230, 190, 150))
                s.alive = False
                self.sparks.append(HitSpark(s.x, s.y, (225, 210, 190), 0.2, 22))
        self.enemy_shots = [s for s in self.enemy_shots if s.alive]

    def update_beams(self, dt):
        f = self.fighter
        for b in self.beams:
            b.update(dt)
            if b.phase == 'fire':
                b.tick -= dt
                if b.tick <= 0 and b.rect.colliderect(f.rect):
                    b.tick = 0.32
                    self.hurt_player(b.damage, b, 8, color=(255, 150, 220))
        self.beams = [b for b in self.beams if b.alive]

    def update_drops(self, dt):
        f = self.fighter
        for d in self.drops:
            d.update(dt)
            if abs(d.x - f.x) < 66 and abs(f.y - d.y) < 160:
                self.collect_drop(d)
                d.alive = False
        self.drops = [d for d in self.drops if d.alive]

    def collect_drop(self, d):
        p = self.game.player
        if d.iid is None:
            p.lingshi += 150
            self.push_text(d.x, d.y - 70, '+150 灵石', (240, 220, 150), 20)
            self.game.notify('拾取灵石 +150', (240, 220, 150), 2.6)
            return
        p.add_item(d.iid)
        self.push_text(d.x, d.y - 76, d.name, (255, 224, 160), 22)
        self.game.notify('拾取法宝：' + d.name + '（背包中可装备）', GOLD, 3.2)

    def roll_equipment_drop(self, m):
        """击杀掉落：小怪概率低、精英较高、Boss 必掉；
        武器可重复掉落（攒够 3 把用于融合升星），其余法宝已有的折算灵石"""
        chance = {'battle': 0.14, 'elite': 0.55, 'boss': 1.0}.get(m.kind, 0.12)
        if random.random() > chance:
            return
        from items import ITEMS, item_name
        p = self.game.player
        pool = []
        for iid in ('jian', 'dun', 'jia', 'xue', 'zhu', 'feng', 'yun'):
            item = ITEMS.get(iid)
            if not item:
                continue
            if item['type'] == 'weapon':
                # 武器允许重复掉落（融合需要攒 3 把），权重加倍好凑材料
                if p.star_of(iid) < 3 and p.bag.get(iid, 0) < 9:
                    pool.append(iid)
                    pool.append(iid)
            elif p.bag.get(iid, 0) <= 0 and iid not in p.equipped.values():
                pool.append(iid)
        if pool:
            iid = random.choice(pool)
            d = GroundDrop(m.x, m.y - m.body_h * 0.5, iid, ITEMS[iid]['type'], item_name(iid))
        else:
            d = GroundDrop(m.x, m.y - m.body_h * 0.5, None, 'lingshi', '灵石 +150')
        self.drops.append(d)
        if not self.drop_hint_shown:
            self.drop_hint_shown = True
            self.game.notify('地上出现掉落，走过去自动拾取', GOLD, 3.0)

    def update_projectiles(self, dt):
        for proj in self.projectiles:
            proj.update(dt)
            for m in self.monsters:
                if m.dead or not proj.alive:
                    continue
                if proj.rect.colliderect(m.rect):
                    dmg = max(1, int(proj.damage - m.dfn * 0.3))
                    m.take_damage(dmg, knock=18, direction=proj.direction)
                    self.push_text(m.x, m.y - m.body_h - 6, str(dmg), (160, 235, 255), 26)
                    self.sparks.append(HitSpark(m.x, m.y - m.body_h * 0.6, (150, 230, 255), 0.24, 30))
                    proj.alive = False
                    self.shake.shake(6, 0.14)
                    if m.dead:
                        self.on_monster_killed(m)
        self.projectiles = [p for p in self.projectiles if p.alive]

    def on_monster_killed(self, m):
        self.kills_this_fight += 1
        get_audio().play('kill')
        for _ in range(26):
            self.particles.append(Particle(m.x, m.y - m.body_h * 0.5,
                                           random.choice([(255, 210, 140), (255, 150, 120),
                                                          (200, 220, 255)]),
                                           life=random.uniform(0.4, 0.9)))
        self.push_text(m.x, m.y - m.body_h - 30, '击杀', GOLD, 22)
        # 掉落与奖励
        run = self.game.run
        if run:
            spec = dict(m.spec)
            ls, cw, drop = run.battle_win(spec)
            self.push_text(m.x, m.y - m.body_h - 60, f'+{ls} 灵石', (240, 220, 150), 20)
            self.push_text(m.x + 40, m.y - m.body_h - 84, f'+{cw} 修为', QI_CYAN, 18)
            if drop:
                from items import item_name
                self.game.notify('获得掉落：' + item_name(drop), GOLD)
            # 第 4 只起每多杀一只补 30 灵石（人多了收益也跟上）
            if self.kills_this_fight > 3:
                self.game.player.lingshi += 30
                self.push_text(m.x - 34, m.y - m.body_h - 60, '额外 +30 灵石',
                               (255, 214, 130), 16)
        if self.lifesteal > 0:
            heal = int(self.fighter.max_hp * self.lifesteal)
            self.fighter.heal(heal)
            self.push_text(self.fighter.x, self.fighter.y - 140, '+' + str(heal), (140, 230, 160), 22)
        # 装备掉落（走过去自动拾取）
        self.roll_equipment_drop(m)

    # ---------------- 结算 ----------------
    def confirm_revive(self):
        """玩家确认服用复活丹。"""
        self.revive_prompt = False
        if self.revive_if_possible():
            return
        self.decline_revive()

    def decline_revive(self):
        """不复活，直接判定战败。"""
        self.revive_prompt = False
        self.result = 'lose'
        self.end_timer = 0.0
        self.banner = '道心崩碎'

    def revive_if_possible(self):
        p = self.game.player
        if p.bag.get('fuhuo', 0) <= 0:
            return False
        p.remove_item('fuhuo')
        f = self.fighter
        f.dead = False
        f.hp = max(1, int(f.max_hp * 0.5))
        f.invincible_t = 1.4
        self.result = None
        self.push_text(f.x, f.y - 150, '复活丹生效', GOLD, 26)
        self.game.notify('服下复活丹，原地复活（气血 50%）', GOLD, 3)
        return True

    def finish(self):
        if self.finish_guard:
            return
        self.finish_guard = True
        # 胜利离场前把地上的掉落自动收走，避免踩漏
        if self.result == 'win':
            for d in list(self.drops):
                self.collect_drop(d)
            self.drops = []
        p = self.game.player
        f = self.fighter
        p.hp = max(0.0, f.hp / f.max_hp)
        p.mp = f.mp / f.max_mp
        run = self.game.run
        if self.result == 'win':
            if run:
                run.pop_node()
                run.advance()
                if run.finished:
                    bonus = run.on_clear()
                    self.game.goto('result', win=True, bonus=bonus)
                    return
                self.game.goto('talent')
            else:
                self.game.goto('cultivation')
        else:
            if run:
                lost = run.on_lose()
            else:
                lost = 0
            p.hp = 1.0
            p.mp = 1.0
            self.game.goto('result', win=False, lost_lingshi=lost)

    # ---------------- 小工具 ----------------
    def push_text(self, x, y, text, color=TEXT, size=22):
        self.floats.append(FloatingText(x, y, text, color, size))

    def spawn_dust(self, x, y, n=6, color=(160, 160, 180)):
        for _ in range(n):
            self.particles.append(Particle(x, y, color, vy=random.uniform(-220, -60),
                                           life=random.uniform(0.25, 0.5)))

    # ---------------- 绘制 ----------------
    def draw(self, surf):
        ox, oy = self.shake.offset()
        world = pygame.Surface((WIDTH, HEIGHT))
        world.blit(self.bg, (0, 0))

        # 地面投影
        def shadow(x, w):
            s = pygame.Surface((w, max(8, int(w * 0.22))), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (0, 0, 0, 120), s.get_rect())
            world.blit(s, (int(x - w / 2), GROUND_Y - int(w * 0.09)))

        shadow(self.fighter.x, 96)
        for m in self.monsters:
            shadow(m.x, int(86 * m.scale))

        # 出场光效
        for i, (x, t) in enumerate(self.spawned):
            self.spawned[i][1] = min(1.4, t + 1 / 60)
            if t < 1.0:
                k = 1 - t
                s = pygame.Surface((160, 160), pygame.SRCALPHA)
                pygame.draw.circle(s, (255, 120, 120, int(120 * k)), (80, 80), int(40 + 50 * (1 - k)))
                world.blit(s, (x - 80, GROUND_Y - 130))

        # 怪物
        for m in sorted(self.monsters, key=lambda mm: mm.y):
            if m.kind == 'boss' and not m.dead:
                aura = pygame.Surface((360, 360), pygame.SRCALPHA)
                pulse = 0.5 + 0.5 * math.sin(self.t * 2.4)
                tone = m.spec.get('aura') or (170, 80, 200)
                for k in range(12):
                    pygame.draw.circle(aura, (*tone, 5),
                                       (180, 180), int(70 + k * 9 + pulse * 10))
                world.blit(aura, (int(m.x) - 180, int(m.y) - 200))
            m.draw(world)
        # 地面冲击波与掉落物（在角色身后）
        for w in self.waves:
            w.draw(world)
        for d in self.drops:
            d.draw(world)
        # 剑气
        for proj in self.projectiles:
            proj.draw(world)
        # 玩家
        self.fighter.draw(world)
        # 怪物投石与激光（在角色之前，命中更清楚）
        for s in self.enemy_shots:
            s.draw(world)
        for b in self.beams:
            b.draw(world)
        # 特效
        for s in self.slashes:
            s.draw(world)
        for sp in self.sparks:
            sp.draw(world)
        for pt in self.particles:
            pt.draw(world)
        for ft in self.floats:
            ft.draw(world)

        surf.blit(world, (ox, oy))
        surf.blit(build_vignette(), (0, 0))
        self.draw_hud(surf)

        if self.paused:
            self.draw_pause(surf)
        if self.revive_prompt:
            self.draw_revive_prompt(surf)
        if self.result:
            self.draw_result_banner(surf)
        if self.intro_active:
            self.draw_intro(surf)

    def draw_revive_prompt(self, surf):
        """战败时的复活丹确认框。"""
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 12, 180))
        surf.blit(dim, (0, 0))
        panel = pygame.Rect(400, 292, 480, 214)
        draw_panel(surf, panel, alpha=238)
        draw_text(surf, '气 血 已 尽', (WIDTH // 2, 314), 28, (226, 118, 108),
                  True, center=True)
        n = self.game.player.bag.get('fuhuo', 0)
        draw_text(surf, f'背包里还有 {n} 颗复活丹', (WIDTH // 2, 358), 18, GOLD,
                  center=True)
        draw_text(surf, '服下可原地复活（气血 50%），要使用吗？',
                  (WIDTH // 2, 386), 16, TEXT, center=True)
        for b in self.revive_buttons:
            b.draw(surf)

    def draw_intro(self, surf):
        """底部对话框：最终 Boss 的三句开场白。"""
        lines = self.intro_lines
        if not lines:
            return
        i = min(self.intro_i, len(lines) - 1)
        speaker, text = lines[i]
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 14, 90))
        surf.blit(dim, (0, 0))

        box = pygame.Rect(140, 502, 1000, 178)
        draw_panel(surf, box, alpha=238)

        # 说话人名字直接写在框内左上角（不要小牌子，避免和框线叠在一起）
        is_boss = speaker != '主角'
        draw_text(surf, speaker, (box.x + 38, box.y + 20), 21,
                  (236, 140, 128) if is_boss else GOLD, True)

        draw_text(surf, f'“{text}”', (box.x + 38, box.y + 78), 24,
                  (238, 226, 214) if is_boss else TEXT, center=False)
        draw_text(surf, f'{i + 1} / {len(lines)}',
                  (box.right - 52, box.bottom - 34), 14, TEXT_DIM)
        hint = '空格 / 回车 / 点击左键　继续　·　ESC 跳过'
        draw_text(surf, hint, (box.x + 38, box.bottom - 36), 15, TEXT_DIM)

    def draw_hud(self, surf):
        f = self.fighter
        draw_panel(surf, pygame.Rect(24, 20, 380, 104), alpha=190)
        draw_text(surf, self.game.player.realm_name(), (40, 30), 20, GOLD, True)
        draw_bar(surf, pygame.Rect(40, 62, 344, 16), f.hp / f.max_hp, HP_RED)
        draw_text(surf, f'{int(f.hp)} / {int(f.max_hp)}', (212, 64), 13, WHITE, center=True)
        draw_bar(surf, pygame.Rect(40, 86, 344, 10), f.mp / f.max_mp, MP_BLUE)
        draw_text(surf, f'灵力 {int(f.mp)}/{int(f.max_mp)}', (212, 100), 12, TEXT_DIM, center=True)

        # 连击
        if self.hit_combo > 1:
            alpha = min(1.0, self.combo_timer)
            draw_text(surf, f'{self.hit_combo} 连击', (430, 46), 26,
                      (255, 220, 130), True)

        # 顶部标题
        draw_text(surf, self.banner if self.banner_t > 0 else self.stage_title,
                  (WIDTH // 2, 30), 24, TEXT if self.banner_t <= 0 else GOLD, True, center=True)

        # 增益（同名合并 + 自动换行，不越出左侧面板）
        run = self.game.run
        if run and run.talent_names:
            lines = wrap_buffs(buff_tokens(run.talent_names), 340, 14, max_lines=2)
            draw_text(surf, '局内增益', (26, 132), 13, (120, 160, 168))
            for i, line in enumerate(lines):
                draw_text(surf, line, (26, 148 + i * 18), 14, QI_CYAN)

        # 招式冷却
        chips = [('跳斩', '空中J', f.air_cd, 1.2),
                 ('冲刺斩', '移动J', f.dash_atk_cd, 1.8),
                 ('蓄力重击', '长按J', f.heavy_cd, 2.4)]
        cw, gap = 104, 8
        x0 = WIDTH - 24 - cw * 3 - gap * 2
        for i, (name, key, cd, total) in enumerate(chips):
            r = pygame.Rect(x0 + i * (cw + gap), 22, cw, 40)
            ready = cd <= 0.01
            bg = pygame.Surface(r.size, pygame.SRCALPHA)
            pygame.draw.rect(bg, (16, 18, 26, 200), bg.get_rect(), border_radius=8)
            surf.blit(bg, r.topleft)
            border = (*GOLD_DIM, 220) if ready else (70, 74, 86)
            pygame.draw.rect(surf, border, r, width=1, border_radius=8)
            draw_text(surf, name, (r.centerx, r.y + 8), 14,
                      (238, 224, 190) if ready else (120, 124, 136), True, center=True)
            if name == '蓄力重击' and f.charging:
                draw_text(surf, f'蓄力 {int(min(1.0, f.charge_t / 1.6) * 100)}%',
                          (r.centerx, r.y + 24), 12, (255, 214, 140), center=True)
            elif ready:
                draw_text(surf, key, (r.centerx, r.y + 24), 12, (120, 196, 200), center=True)
            else:
                draw_text(surf, f'{cd:.1f}s', (r.centerx, r.y + 24), 12, (150, 152, 164),
                          center=True)
            if not ready:
                k = cd / total
                bar = pygame.Rect(r.x + 6, r.bottom - 5, int((r.width - 12) * k), 3)
                pygame.draw.rect(surf, (110, 150, 200), bar, border_radius=2)

        # 底部丹药与键位提示（对白过场时隐藏，避免和对话框挤在一起）
        if not self.intro_active:
            bag = self.game.player.bag
            draw_text(surf, f'1 回气丹 ×{bag.get("huiqi", 0)}      '
                            f'2 凝神丹 ×{bag.get("ningshen", 0)}',
                      (32, HEIGHT - 56), 14, (150, 205, 205))
            draw_text(surf, 'J 挥剑/长按蓄力重击    空中J 跳斩    移动J 冲刺斩    K 剑气    '
                            'L 闪避    空格 跳跃    A/D 移动    ESC 暂停',
                      (32, HEIGHT - 30), 14, TEXT_DIM)

        # Boss 血条：名字与血条上下排在同一个面板内，不再叠线
        boss = next((m for m in self.monsters if m.kind == 'boss' and not m.dead), None)
        if boss and not self.intro_active:
            panel = pygame.Rect(300, 566, 680, 62)
            draw_panel(surf, panel, alpha=190)
            draw_text(surf, boss.name, (panel.x + 22, panel.y + 9), 16,
                      (240, 160, 140), True)
            bar = pygame.Rect(panel.x + 22, panel.y + 34, panel.width - 44, 16)
            draw_bar(surf, bar, boss.hp / boss.max_hp, (216, 96, 80))
            draw_text(surf, f'{int(boss.hp)} / {int(boss.max_hp)}',
                      (bar.centerx, bar.y + 1), 12, WHITE, center=True)

    def draw_pause(self, surf):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((6, 8, 12, 170))
        surf.blit(dim, (0, 0))
        draw_text(surf, '暂 停', (WIDTH // 2, 296), 40, GOLD, True, center=True)
        draw_text(surf, '退出关卡会保存本层进度　·　放弃秘境将损失 20% 灵石',
                  (WIDTH // 2, 342), 16, TEXT_DIM, center=True)
        for b in self.pause_buttons:
            b.draw(surf)

    def draw_result_banner(self, surf):
        k = min(1.0, self.end_timer / 0.4)
        dim = pygame.Surface((WIDTH, 200), pygame.SRCALPHA)
        dim.fill((0, 0, 0, int(120 * k)))
        surf.blit(dim, (0, HEIGHT // 2 - 100))
        if self.result == 'win':
            draw_text(surf, '秘 境 肃 清', (WIDTH // 2, HEIGHT // 2 - 30), 52, GOLD, True, center=True)
            draw_text(surf, f'斩敌 {self.kills_this_fight}  ·  气血残留 {int(self.fighter.hp / self.fighter.max_hp * 100)}%',
                      (WIDTH // 2, HEIGHT // 2 + 36), 18, TEXT, center=True)
        else:
            draw_text(surf, '道 心 崩 碎', (WIDTH // 2, HEIGHT // 2 - 30), 52, (220, 90, 90), True, center=True)
            draw_text(surf, '你被秘境之力击退，损失部分灵石', (WIDTH // 2, HEIGHT // 2 + 36), 18, TEXT_DIM, center=True)