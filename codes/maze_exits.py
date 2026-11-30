# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""출구 이동, 방향 확인, 오입력 피격 연출을 처리한다."""
from math import pi, sin
from random import choice

from codes.animation import Animation, draw_frame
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
    NUDGE_SECONDS = .3
    PUNCH_SECONDS = 1.5
    ARROWS = {(-1, 0): '↑', (1, 0): '↓', (0, -1): '←', (0, 1): '→'}

    def __init__(self):
        self.direction = None
        self.attack = None
        self.pressed = None
        self.started = 0.0

    def after_step(self, result):
        if result == 'exit':
            self.direction = choice(tuple(self.ARROWS))
            return 'moved'
        return result

    def handle_direction(self, mode, direction):
        if self.pressed is not None:
            return
        self.pressed, self.started = direction, mode.framework.clock()
        if direction == self.direction:
            play_go_sound(mode.assets)
        else:
            mode.framework.constraint_damage = None  # 실패로 통과하면 돌파 점수는 주지 않는다.

    def finish_if_ready(self, mode, now):
        failed = self.pressed != self.direction
        duration = self.NUDGE_SECONDS + (self.PUNCH_SECONDS if failed else 0)
        if now >= self.started + duration:
            mode.complete_maze()

    def attacking(self, now):
        return self.attack is not None and not self.attack.finished(now)

    def draw_body(self, assets, x, y):
        sheet = getattr(assets, 'maze_gumjjok', None)
        if sheet is None:
            draw_frame(assets.maze_sheet, 2, 4, (0, 0), x, y, 115, 115, pi / 3)
            return
        draw_frame(sheet, 1, 2, (0, 0), x, y, 220, 220, pi / 3)
        for dx, dy in ((-117, 0), (117, 0), (0, -108)):
            draw_frame(sheet, 1, 2, (0, 1), x + dx, y + dy, 142, 142)

    def draw_trial(self, mode):
        panel(100, 100, 500, 500, dark=True)
        row, col = self.pressed or (0, 0)
        progress = min(1.0, max(0.0, (mode.now - self.started) / self.NUDGE_SECONDS))
        offset = 33 * sin(pi * progress)
        self.draw_body(mode.assets, 300 + col * offset, 300 - row * offset)
        info_text(mode.assets.notice_font, 289, 426, self.ARROWS[self.direction])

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
        self.draw_trial(mode)
        elapsed = mode.now - self.started - self.NUDGE_SECONDS
        if self.pressed is not None and self.pressed != self.direction and 0 <= elapsed < self.PUNCH_SECONDS:
            self.draw_punch(mode.assets, elapsed)

    def draw_previous(self, mode):
        assets, now, maze = mode.assets, mode.now, mode.maze
        x, y = maze.center(maze.exit)
        if self.attacking(now):
            frame = self.attack.frame(now)
            size = maze.cell_size
            draw_frame(assets.character_sheet, 4, 4, (0, 2 + frame[1] % 2),
                       x - size * .18, y, size, size)
            draw_frame(assets.enemy_sheet, 4, 4, frame, x + size * .24, y, size, size)
        else:
            info_text(assets.font, x - 8, y + maze.cell_size * .37, self.ARROWS[self.direction])
