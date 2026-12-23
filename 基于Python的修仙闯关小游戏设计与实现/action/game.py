# -*- coding: utf-8 -*-
"""game.py —— 游戏主控：场景切换、存档、主循环"""
import os
import shutil
import sys

ACTION_DIR = os.path.dirname(os.path.abspath(__file__))
CORE_DIR = os.path.join(ACTION_DIR, 'core')
for path in (CORE_DIR, ACTION_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import pygame

import config
import settings as st
from assets import load_monster_anims, load_player_images
from audio import get_audio
from dungeon import DungeonRun
from effects import ScreenShake
from player import Player
from save import SAVE_PATH, load_game, save_game
from settings import FPS, GOLD, HEIGHT, TITLE, WIDTH
from ui import Toast

from scenes_battle import BattleScene
from scenes_cultivation import CultivationScene
from scenes_dungeon import DungeonScene
from scenes_menu import BagScene, ResultScene, ShopScene, TalentScene


class Game:
    def __init__(self):
        if sys.platform == 'win32':
            try:
                import ctypes
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        os.environ.setdefault('SDL_VIDEO_CENTERED', '1')
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.fullscreen = False
        self.window_size = self._pick_window_size()
        self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
        self.window_size = tuple(self.screen.get_size())
        st.set_window_size(*self.window_size)
        self.buffer = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.clock = pygame.time.Clock()
        self.running = True
        self.save_timer = 0.0
        self.global_shake = ScreenShake()
        self.toast = Toast()
        self.audio = get_audio()

        self.player_images = load_player_images()
        self.monster_anims = load_monster_anims()
        self._set_icon()
        self._detach_ime()
        if not self.monster_anims:
            print('[警告] 未找到怪物素材，请检查 assets/monsters 目录')

        loaded, offline_msg, pending_run = load_game()
        self.player = loaded or Player()
        self.run = None
        self.pending_run = pending_run      # 上次未打完的秘境进度

        self.scene_classes = {
            'cultivation': CultivationScene,
            'dungeon': DungeonScene,
            'battle': BattleScene,
            'talent': TalentScene,
            'shop': ShopScene,
            'bag': BagScene,
            'result': ResultScene,
        }
        self.scene_cache = {}
        self.scene = None
        self.demo_mode = False
        self.goto('cultivation')
        debug_scene = os.environ.get('XIUJIAN_SCENE')
        if debug_scene:
            self.debug_jump(debug_scene)
        if offline_msg:
            self.notify(offline_msg, GOLD, 6.0)
        elif os.environ.get('XIUJIAN_QUIET') != '1':
            self.notify('欢迎回来，道友。按 J 挥剑，A/D 移动', GOLD, 3.5)

    # ---------------- 场景 ----------------
    def goto(self, name, **kwargs):
        scene = self.scene_cache.get(name)
        if scene is None:
            scene = self.scene_classes[name](self)
            self.scene_cache[name] = scene
        self.scene = scene
        scene.on_enter(**kwargs)
        # 战斗换战斗曲，其余界面统一用洞府曲
        self.audio.play_music('battle' if name == 'battle' else 'calm')

    def start_dungeon(self):
        """进入秘境：有未打完的进度就交给场景弹窗询问「继续 / 重新开始」。"""
        pending = self.pending_run
        if self.run is not None and not self.run.finished:
            pending = self.run.to_dict()
        if pending:
            self.run = None
            self.goto('dungeon', resume=pending)
        else:
            self.run = DungeonRun(self.player)
            self.goto('dungeon')

    def resume_run(self, data):
        """按存档里的进度继续秘境。"""
        self.run = DungeonRun.from_dict(self.player, data)
        self.pending_run = None
        self.goto('dungeon')

    def start_new_run(self):
        """放弃旧进度，重开一局（同时把旧进度从存档里清掉）。"""
        self.pending_run = None
        self.run = DungeonRun(self.player)
        self.goto('dungeon')
        self.save()

    def start_battle(self, node_kind):
        self.goto('battle', node_kind=node_kind)

    # ---------------- 调试/截图入口 ----------------
    def debug_jump(self, name):
        self.player.lingshi = 1860
        if name in ('dungeon', 'talent', 'battle', 'boss', 'final'):
            self.player.realm = 2
            self.player.sub = 4
            self.player.cultivation = 2600
            self.player.hp = 0.78
            self.player.mp = 0.62
            self.run = DungeonRun(self.player)
            self.run.layer = 3
            self.run.nodes = ['battle', 'chest', 'shrine']
            self.run.talent_names = ['剑意', '铁骨']
            self.run.mods = {'atk_mult': 1.15, 'def_mult': 1.2}
            for iid in ('huiqi', 'ningshen', 'tupo', 'jian'):
                self.player.add_item(iid)
        if name == 'dungeon':
            self.goto('dungeon')
        elif name == 'talent':
            self.goto('talent')
        elif name == 'battle':
            self.demo_mode = os.environ.get('XIUJIAN_DEMO', '1') != '0'
            self.goto('battle', node_kind='elite')
        elif name == 'boss':
            self.player.realm = 4
            self.player.sub = 6
            self.player.hp = 0.85
            self.run.layer = 5
            self.run.nodes = ['boss']
            self.demo_mode = os.environ.get('XIUJIAN_DEMO', '1') != '0'
            self.goto('battle', node_kind='boss')
        elif name == 'final':
            self.player.realm = 6
            self.player.sub = 4
            self.player.hp = 0.95
            self.player.mp = 0.9
            self.run.layer = 15
            self.run.nodes = ['boss']
            self.run.talent_names = ['剑意', '剑意', '疾风', '铁骨', '残卷']
            self.run.mods = {'atk_mult': 1.45, 'def_mult': 1.25, 'hp_mult': 1.2}
            self.demo_mode = os.environ.get('XIUJIAN_DEMO', '1') != '0'
            self.goto('battle', node_kind='boss')
        elif name == 'shop':
            self.goto('shop')
        elif name == 'bag':
            for iid in ('huiqi', 'ningshen', 'tupo', 'xiuwei', 'jian'):
                self.player.add_item(iid)
            self.goto('bag')
        elif name == 'result':
            self.player.realm = 2
            self.player.sub = 6
            self.player.records['kills'] = 37
            self.player.records['max_layer'] = 8
            self.goto('result', win=True, bonus=900)
        if os.environ.get('XIUJIAN_QUIET') != '1':
            self.notify('调试场景：' + name, GOLD, 3)

    # ---------------- 通用 ----------------
    def _set_icon(self):
        try:
            img = self.player_images['idle']
            mask = pygame.mask.from_surface(img)
            rects = mask.get_bounding_rects()
            if rects:
                sub = img.subsurface(rects[0].inflate(6, 6).clip(img.get_rect())).copy()
                icon = pygame.transform.smoothscale(sub, (32, 32))
                pygame.display.set_icon(icon)
        except Exception:
            pass

    def _detach_ime(self):
        """解除输入法与游戏窗口的关联：避免中文输入法吞掉 A/D/J 等字母键。"""
        try:
            pygame.key.stop_text_input()
        except Exception:
            pass
        if sys.platform != 'win32':
            return
        try:
            import ctypes
            hwnd = pygame.display.get_wm_info().get('window')
            if hwnd:
                ctypes.windll.imm32.ImmAssociateContext(int(hwnd), 0)
        except Exception:
            pass

    # ---------------- 显示适配 ----------------
    def _desktop_size(self):
        """取桌面分辨率（DPI 已感知，返回物理像素）。"""
        try:
            sizes = pygame.display.get_desktop_sizes()
            if sizes:
                return int(sizes[0][0]), int(sizes[0][1])
        except Exception:
            pass
        try:
            info = pygame.display.Info()
            if info.current_w > 0 and info.current_h > 0:
                return int(info.current_w), int(info.current_h)
        except Exception:
            pass
        return (st.DEFAULT_WIN_W, st.DEFAULT_WIN_H)

    def _pick_window_size(self):
        """默认 1600x900；桌面放不下时按 94%x90% 等比缩小，留出标题栏和边框。"""
        dw, dh = self._desktop_size()
        w, h = st.DEFAULT_WIN_W, st.DEFAULT_WIN_H
        k = min(dw * 0.94 / float(w), dh * 0.90 / float(h), 1.0)
        w, h = int(w * k), int(h * k)
        w = max(960, min(w, max(960, dw - 80)))
        h = max(540, min(h, max(540, dh - 80)))
        return (w, h)

    def _toggle_fullscreen(self):
        if not self.fullscreen:
            self.window_size = tuple(self.screen.get_size())
            dw, dh = self._desktop_size()
            # 无边框窗口铺满桌面：不切换显示模式，切回窗口也不会闪黑
            self.screen = pygame.display.set_mode((dw, dh), pygame.NOFRAME)
            self.fullscreen = True
        else:
            self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)
            self.fullscreen = False
            try:                      # 从全屏切回来时把窗口摆回屏幕中央
                dw, dh = self._desktop_size()
                ww, wh = self.window_size
                pygame.display.set_window_position((max(0, (dw - ww) // 2),
                                                    max(0, (dh - wh) // 2 - 24)))
            except Exception:
                pass
        st.set_window_size(*self.screen.get_size())
        # 显示模式变了，重新 convert 画布，保持像素格式一致
        self.buffer = pygame.Surface((WIDTH, HEIGHT)).convert()

    def _on_resize(self, w, h):
        if self.fullscreen:
            return
        w, h = max(960, int(w)), max(540, int(h))
        if (w, h) != tuple(self.screen.get_size()):
            self.screen = pygame.display.set_mode((w, h), pygame.RESIZABLE)
        self.window_size = tuple(self.screen.get_size())
        st.set_window_size(*self.window_size)

    def _translate_mouse(self, event):
        """窗口坐标 -> 逻辑坐标，保证缩放/全屏后按钮点得准。"""
        try:
            event.pos = st.to_logic(event.pos)
        except Exception:
            pass
        if getattr(event, 'rel', None):
            sw, sh = self.screen.get_size()
            try:
                event.rel = (int(event.rel[0] * WIDTH / sw), int(event.rel[1] * HEIGHT / sh))
            except Exception:
                pass

    def present(self):
        """把 1280x720 画布拉伸铺满窗口/全屏后送显。"""
        sw, sh = self.screen.get_size()
        if (sw, sh) != tuple(st.window_size()):
            st.set_window_size(sw, sh)
        if (sw, sh) == (WIDTH, HEIGHT):
            scaled = self.buffer
        else:
            scaled = pygame.transform.smoothscale(self.buffer, (sw, sh))
        if self.global_shake.time > 0:
            ox, oy = self.global_shake.offset()
            ox = int(ox * sw / float(WIDTH))
            oy = int(oy * sh / float(HEIGHT))
            self.screen.fill((0, 0, 0))
            self.screen.blit(scaled, (ox, oy))
        else:
            self.screen.blit(scaled, (0, 0))

    def notify(self, text, color=None, life=2.6):
        self.toast.push(text, color or (226, 226, 232), life)

    def shake(self, mag=6, time=0.2):
        self.global_shake.shake(mag, time)

    def save(self, with_run=True):
        try:
            save_game(self.player, self.run if with_run else None,
                      preserve_run=not with_run)
            self.save_timer = 0.0
            return True
        except Exception as exc:
            print('[保存失败]', exc)
            return False

    def new_save(self):
        """新建存档：旧存档先备份成「存档_备份_时间.json」，再重置为初始角色。"""
        import time as _time
        bak = ''
        if os.path.exists(SAVE_PATH):
            bak = os.path.join(os.path.dirname(SAVE_PATH),
                               '存档_备份_%s.json' % _time.strftime('%Y%m%d_%H%M%S'))
            try:
                shutil.copy2(SAVE_PATH, bak)
            except Exception as exc:
                print('[备份失败]', exc)
                return False, ''
        self.player = Player()
        self.run = None
        self.pending_run = None
        self.demo_mode = False
        self.scene_cache = {}
        self.goto('cultivation')
        self.save()
        return True, os.path.basename(bak) if bak else ''

    # ---------------- 主循环 ----------------
    def run_loop(self):
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.WINDOWFOCUSGAINED:
                    self._detach_ime()
                elif event.type == pygame.VIDEORESIZE:
                    self._on_resize(event.w, event.h)
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                    self._toggle_fullscreen()
                elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP,
                                    pygame.MOUSEMOTION):
                    self._translate_mouse(event)
                    self.scene.handle_event(event)
                else:
                    self.scene.handle_event(event)

            self.scene.update(dt)
            self.toast.update(dt)
            self.global_shake.update(dt)

            self.scene.draw(self.buffer)
            self.toast.draw(self.buffer)
            self.draw_fps(self.buffer)
            self.present()
            pygame.display.flip()

            self.save_timer += dt
            if self.save_timer > 30:
                self.save(with_run=False)

        self.save()
        pygame.quit()

    def draw_fps(self, surf):
        import pygame as pg
        from settings import get_font
        font = get_font(13)
        img = font.render(f'{int(self.clock.get_fps())} FPS', True, (110, 116, 130))
        surf.blit(img, (WIDTH - 66, HEIGHT - 22))


def main():
    Game().run_loop()


if __name__ == '__main__':
    main()