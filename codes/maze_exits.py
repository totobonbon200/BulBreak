# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""출구 이동, 방향 확인, 오입력 피격 연출을 처리한다."""
from math import pi, sin
from random import choice

from pico2d import draw_rectangle, get_canvas_width, get_canvas_height

from codes.animation import draw_frame
from codes.clap_sound import play_go_sound
from codes.hud import info_text, panel


class ShyExit:
    def __init__(self):
        self.relocated = False

    def after_step(self, maze, position, result):
        # 첫 접근에서만 현재 위치와 이어진 다른 통로를 고른다.
        distance = sum(abs(a - b) for a, b in zip(position, maze.exit))
        if self.relocated or distance > 1:
            return result
        reachable = {position}
        frontier = [position]
        for row, col in frontier:
            for cell in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if (all(0 <= value < maze.size for value in cell)
                        and cell not in maze.walls and cell not in reachable):
                    reachable.add(cell)
                    frontier.append(cell)
        candidates = reachable - {position, maze.entrance, maze.exit}
        if not candidates:
            candidates = {(r, c) for r in range(maze.size) for c in range(maze.size)
                          if (r, c) not in maze.walls} - {position, maze.entrance, maze.exit}
        maze.exit = choice(sorted(candidates))
        self.relocated = True
        return 'moved' if result == 'exit' else result


class DemandingExit:
    # 방향으로 움직였다 돌아온 뒤 실패 시 구타를 재생한다.
    TRIALS_PER_EXIT = 6
    PUNCH_SECONDS = 1.5
    ARROWS = {(-1, 0): '↑', (1, 0): '↓', (0, -1): '←', (0, 1): '→'}

    def __init__(self):
        self.direction = None
        self.pressed = None
        self.started = 0.0
        self.trials = 0  # 출구에서 연출까지 마친 방향 입력만 센다.

    def set_direction(self, maze):
        # 중앙 칸에서 열린 출구까지의 방향을 화면에 표시한다.
        row, column = maze.entrance
        self.direction = maze.exit[0] - row, maze.exit[1] - column

    def handle_direction(self, mode, direction):
        if self.pressed is not None:
            return
        now = mode.framework.clock()
        mode.player.rules.record_action(now, recover=True)
        if mode.is_game_over:
            return
        self.pressed, self.started = direction, now
        if direction == self.direction:
            play_go_sound(mode.assets)
        else:
            mode.framework.constraint_damage = None  # 실패로 통과하면 돌파 점수는 주지 않는다.

    def countdown_elapsed(self, rules, now):
        # 프레임과 오답 연출 구간이 겹치는 시간의 3분의 1만 차감한다.
        if self.pressed == self.direction:
            return 0.0
        start = self.started + 2 * rules.animation_frame_seconds
        overlap = min(now, start + self.PUNCH_SECONDS) - max(rules.last_update, start)
        return max(0.0, overlap) / 3

    def finish_if_ready(self, mode, now):
        failed = self.pressed != self.direction
        duration = 2 * mode.player.rules.animation_frame_seconds + (self.PUNCH_SECONDS if failed else 0)
        if now < self.started + duration:
            return
        self.trials += 1
        self.pressed = None
        if self.trials == self.TRIALS_PER_EXIT:
            mode.complete_maze()
        else:
            mode.maze.choose_exit()
            self.set_direction(mode.maze)

    def draw_body(self, assets, x, y, shake_time=None):
        # 몸체는 빠르게 흔들고 양옆과 아래의 손은 제자리에 둔다.
        dx, dy, angle = 0.0, 0.0, pi / 3
        if shake_time is not None:
            dx = 19 * sin(shake_time * 116)
            dy = 12 * sin(shake_time * 149)
            angle += .32 * sin(shake_time * 91)
        sheet = getattr(assets, 'maze_gumjjok', None)
        if sheet is None:
            draw_frame(assets.maze_sheet, 2, 4, (0, 0), x + dx, y + dy, 115, 115, angle)
            return
        draw_frame(sheet, 1, 2, (0, 0), x + dx, y + dy, 220, 220, angle)
        for dx, dy in ((-117, 0), (117, 0), (0, -108)):
            draw_frame(sheet, 1, 2, (0, 1), x + dx, y + dy, 142, 142)

    def draw_trial(self, mode, shake_time=None):
        panel(100, 100, 500, 500, dark=True)
        row, col = self.pressed or (0, 0)
        nudge_seconds = 2 * mode.player.rules.animation_frame_seconds
        progress = min(1.0, max(0.0, (mode.now - self.started) / nudge_seconds))
        offset = 33 * sin(pi * progress)
        self.draw_body(mode.assets, 300 + col * offset, 300 - row * offset, shake_time)
        info_text(mode.assets.notice_font, 289, 426, self.ARROWS[self.direction])
        info_text(mode.assets.font, 280, 120, f'{self.trials}/{self.TRIALS_PER_EXIT}')

    def draw_punch(self, assets, elapsed):
        # 다섯 번의 펀치가 화면 위에서 내려와 서로 다른 위치를 친다.
        beat = elapsed / (self.PUNCH_SECONDS / 5)
        x = (290, 505, 175, 400, 315)[int(beat) % 5]
        y = 660 - 345 * sin(pi * (beat % 1))
        punch = getattr(assets, 'rest_images', {}).get('punch')
        if punch is not None:
            punch.composite_draw(pi, '', x, y, 245, 326)
        else:
            draw_frame(assets.effect_attack_sheet, 1, 4, (0, 3), x, y, 210, 210)

    def draw(self, mode):
        if self.direction is None:
            return
        elapsed = mode.now - (self.started + 2 * mode.player.rules.animation_frame_seconds)
        shaking = self.pressed is not None and self.pressed != self.direction and 0 <= elapsed < self.PUNCH_SECONDS
        self.draw_trial(mode, elapsed if shaking else None)
        if shaking:
            draw_rectangle(0, 0, get_canvas_width() - 1, get_canvas_height() - 1,
                           220, 24, 35, 46, filled=True)
