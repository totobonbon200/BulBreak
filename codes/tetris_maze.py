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
