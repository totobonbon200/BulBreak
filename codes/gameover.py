# 이곳에는 게임오버기준 3가지를 만들어서 여기서 조건을 충족하는지 검사할 것
# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""게임오버 판정을 표시 및 입력 처리와 분리한다."""
import random


class GameOverRules:
    MAX_IDLE_TIME = 3.0
    ACTION_BONUS = 1.0
    EXIT_ACTION_BONUS = 0.5
    MAZE_LIMIT = 3.0
    invincible = False
    damage_count = 0

    def __init__(self, now=0.0, rule=None, mode="battle"):
        self.mode = mode
        self.rule = 1 if rule is None else rule
        self.max_idle_time = self.MAX_IDLE_TIME
        if self.rule not in (1, 2, 3):
            raise ValueError(self.rule)
        self.remaining = self.MAX_IDLE_TIME
        self.last_update = now
        self.health = 3
        self.maze_elapsed = 0.0

    # 무적 상태에서는 어떤 피해가 들어와도 체력을 3으로 유지한다.
    @property
    def health(self):
        return self._health

    @health.setter
    def health(self, value):
        # 실제 피해만 기록해 회복하거나 무적으로 막은 피해를 구분한다.
        health = 3 if self.invincible else value
        if health < getattr(self, '_health', health):
            self.damage_count += 1
        self._health = health

    @property
    def is_over(self):
        return self.health <= 0

    @property
    def animation_frame_seconds(self):
        """미로와 같은 기본 0.15초 간격을 최대 타이머에 비례 조정한다."""
        return min(0.15, max(0.075, 0.075 + (self.max_idle_time - 1.0) * 0.0375))

    def update(self, now, *, countdown_seconds=None):
        elapsed = max(0.0, now - self.last_update)
        self.last_update = now
        # 제약별 연출은 프레임 중 타이머를 차감할 구간만 넘길 수 있다.
        self.remaining -= elapsed if countdown_seconds is None else countdown_seconds
        while self.remaining <= 0 and self.health > 0:
            self.health -= 1
            self.remaining += self.max_idle_time
        if self.is_over:
            self.remaining = 0.0

    def record_action(self, now, *, recover=False):
        self.update(now)
        # 방향 선택형 출구는 전투보다 입력당 적은 시간을 회복한다.
        if (self.mode == 'battle' or recover) and not self.is_over:
            bonus = self.ACTION_BONUS if self.mode == 'battle' else self.EXIT_ACTION_BONUS
            self.remaining = min(self.max_idle_time, self.remaining + bonus)

    def enter_maze(self, now, *, idle_limit=None):
        self.mode = "maze"
        self.last_update = now
        self.max_idle_time = self.MAZE_LIMIT if idle_limit is None else idle_limit
        self.remaining = self.max_idle_time

    def enter_battle(self, now):
        self.mode = "battle"
        self.max_idle_time = self.MAX_IDLE_TIME  # 미로의 제약별 최대치를 전투로 넘기지 않는다.
        self.last_update = now

    def record_wrong_defense(self, health_damage=0):
        self.remaining = max(0.0, self.remaining - 0.5)
        self.health = max(0, self.health - health_damage)
        # 방어 실패로 타이머가 소진된 경우에도 공통 피해 판정을 적용한다.
        self.update(self.last_update)

    def idle_remaining(self, now):
        return max(0.0, self.remaining - max(0.0, now - self.last_update))
