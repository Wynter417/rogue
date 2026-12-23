# -*- coding: utf-8 -*-
"""audio.py —— 背景音乐（可循环）与战斗音效

素材来源见 assets/素材来源.txt：
  BGM  Liyan（elerya, CC-BY 3.0）/ Asian Drums（Kevin MacLeod, CC-BY 4.0）
  SFX  20 Sword Sound Effects（StarNinjas, CC0）
"""
import os

import pygame

from settings import ASSETS_DIR

AUDIO_DIR = os.path.join(ASSETS_DIR, 'audio')

MUSIC_VOL = 0.34          # 背景音乐固定音量
SFX_VOL = 0.60            # 音效基准音量（单个音效再乘自身增益）

MUSIC_TRACKS = {
    'calm': 'bgm/calm.ogg',      # 洞府 / 地图 / 坊市 / 背包 / 结算
    'battle': 'bgm/battle.ogg',  # 战斗
}

SFX_FILES = {
    'slash_light': ('sfx/slash_light.ogg', 0.50),
    'slash_mid': ('sfx/slash_mid.ogg', 0.60),
    'slash_heavy': ('sfx/slash_heavy.ogg', 0.85),
    'slash_air': ('sfx/slash_air.ogg', 0.70),
    'slash_dash': ('sfx/slash_dash.ogg', 0.70),
    'hit': ('sfx/hit.ogg', 0.70),
    'crit': ('sfx/crit.ogg', 0.90),
    'kill': ('sfx/kill.ogg', 0.80),
}


class Audio:
    """音频总控：一次初始化，场景切换时换 BGM，战斗时按事件配音效。"""

    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.gains = {}
        self.music_key = None
        self.enabled = os.environ.get('XIUJIAN_MUTE') != '1'
        if not self.enabled:
            return
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(24)
            self.ok = True
        except pygame.error as exc:      # 没声卡/驱动异常时静默降级
            print('[音频] 初始化失败，已静音运行:', exc)
            self.ok = False
            return
        self._load_sfx()

    def _load_sfx(self):
        for name, (rel, gain) in SFX_FILES.items():
            path = os.path.join(AUDIO_DIR, rel)
            if not os.path.exists(path):
                continue
            try:
                self.sounds[name] = pygame.mixer.Sound(path)
                self.gains[name] = gain
            except pygame.error as exc:
                print('[音频] 音效加载失败', name, exc)

    def play(self, name):
        if not self.ok:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        try:
            channel = snd.play()
        except pygame.error:
            return
        if channel is not None:
            channel.set_volume(SFX_VOL * self.gains.get(name, 1.0))

    def play_music(self, key):
        if not self.ok or key == self.music_key:
            return
        rel = MUSIC_TRACKS.get(key)
        if rel is None:
            return
        path = os.path.join(AUDIO_DIR, rel)
        if not os.path.exists(path):
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(MUSIC_VOL)
            pygame.mixer.music.play(-1)
            self.music_key = key
        except pygame.error as exc:
            print('[音频] BGM 播放失败', key, exc)

    def stop_music(self):
        if not self.ok:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass
        self.music_key = None


_audio = None


def get_audio():
    global _audio
    if _audio is None:
        _audio = Audio()
    return _audio