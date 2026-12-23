# -*- coding: utf-8 -*-
"""scene_base.py —— 场景基类"""


class Scene:
    def __init__(self, game):
        self.game = game
        self.buttons = []

    def on_enter(self, **kwargs):
        pass

    def handle_event(self, event):
        for b in self.buttons:
            if b.handle_event(event):
                break

    def update(self, dt):
        pass

    def draw(self, surf):
        pass