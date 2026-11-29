# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""휴식 캐릭터와 키 입력마다 생성되는 펀치를 그린다."""
from codes.animation import draw_frame


class RestAnimation:
    PUNCH_SECONDS = .36
    OFFSETS = (0, -46, 46, -87, 87, -24, 24)

    def __init__(self):
        self.broken_at = None
        self.punches = []
        self.count = 0

    def hit(self, now):
        # 첫 펀치가 닿을 때 캐릭터 그림을 한 번만 바꾼다.
        first = self.broken_at is None
        if first:
            self.broken_at = now + self.PUNCH_SECONDS
