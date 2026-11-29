# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""연결된 테트로미노 네 개로 통로를 순차 개방한다."""
from random import choice, randrange

from pico2d import draw_rectangle

from codes.maze import Maze


class TetrisMaze(Maze):
    SHAPES = (
        ((0, 0), (0, 1), (0, 2), (0, 3)),
        ((1, 2), (1, 3), (2, 2), (2, 3)),
        ((3, 1), (3, 2), (3, 3), (4, 2)),
        ((4, 3), (4, 4), (4, 5), (5, 5)),
    )
    DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1))

    def __init__(self, now, idle_limit):
        self.size = 6
        turns, mirror = randrange(4), choice((False, True))
        self.blocks = [tuple(self.rotate(cell, turns, mirror) for cell in block)
                       for block in self.SHAPES]
        self.entrance = self.blocks[0][0]
        self.exit = choice(choice(self.blocks[2:]))
        self.started = now
        self.interval = idle_limit / (2 * len(self.blocks))
        self.sides = [choice(self.DIRECTIONS) for _ in self.blocks]
        self.placed = 0
        self.locked = {cell for block in self.blocks for cell in block}
        self.walls = {(r, c): 2 for r in range(self.size) for c in range(self.size)}
        # 첫 블록이 들어오는 동안 주인공이 서 있는 입구만 열어 둔다.
        del self.walls[self.entrance]

    def rotate(self, position, turns, mirror):
        row, col = position
        if mirror:
            col = self.size - 1 - col
        for _ in range(turns):
            row, col = col, self.size - 1 - row
        return row, col

    def update(self, now):
        # 각 블록이 제자리에 닿는 순간 해당 칸들을 통로로 바꾼다.
        while (self.placed < len(self.blocks)
               and now >= self.started + (self.placed + 1) * self.interval):
            for cell in self.blocks[self.placed]:
                self.walls.pop(cell, None)
                self.locked.remove(cell)
            self.placed += 1

    def step(self, position, direction):
        target = tuple(a + b for a, b in zip(position, direction))
        if target in self.locked:
            return position, 'blocked'
        position, result = super().step(position, direction)
        if result == 'exit' and self.locked:
            return position, 'moved'
        return position, result

    def draw(self, sheet, font, now=0.0, *, show_exit=True):
        super().draw(sheet, font, now, show_exit=show_exit and self.exit not in self.locked)
        if self.placed == len(self.blocks):
            return
        # 아직 놓이지 않은 블록은 선택된 변에서 통로 자리로 미끄러진다.
        progress = min(1, max(0, (now - self.started) / self.interval - self.placed))
        dx, dy = self.sides[self.placed]
        offset = (1 - progress) * self.DISPLAY_SIZE
        half = self.cell_size / 2
        for cell in self.blocks[self.placed]:
            x, y = self.center(cell)
            x, y = x + dx * offset, y + dy * offset
            left, right = max(100, x - half), min(500, x + half)
            bottom, top = max(100, y - half), min(500, y + half)
            if left < right and bottom < top:
                draw_rectangle(left, bottom, right, top, 255, 215, 65)
