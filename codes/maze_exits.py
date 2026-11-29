# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""출구 이동, 방향 확인, 오입력 피격 연출을 처리한다."""
from random import choice

from codes.animation import Animation, draw_frame
from codes.clap_sound import play_go_sound
from codes.hud import info_text


class ShyExit:
    def __init__(self):
        self.relocated = False

    def after_step(self, maze, position, result):
        # 첫 접근에서만 현재 위치와 이어진 다른 통로를 고른다.
        distance = sum(abs(a - b) for a, b in zip(position, maze.exit))
        if self.relocated or distance > 1:
            return result
        reachable = {position}
