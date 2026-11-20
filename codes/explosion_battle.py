# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""터질듯한 과제의 입력 제한 시간과 타격을 관리한다."""


class ExplosionBattle:
    TARGET = 15
    EFFECT_SECONDS = .3

    def __init__(self, now, duration):
        self.deadline, self.hits = now + duration, []
