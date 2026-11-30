# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""휴식 캐릭터와 키 입력마다 생성되는 펀치를 그린다."""
from math import pi

from codes.animation import draw_frame


class RestAnimation:
    PUNCH_SECONDS = .27  # 각 펀치가 내려찍기까지 걸리는 시간이다.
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
        offset = self.OFFSETS[self.count % len(self.OFFSETS)]
        self.punches.append((now, offset))
        self.count += 1
        return first

    def busy(self, now):
        # 제한시간 전에 시작한 펀치는 내려찍기까지 재생한다.
        if self.broken_at is not None and now < self.broken_at + .12:
            return True  # 종료 직전의 첫 피격도 그림이 바뀐 뒤 전환한다.
        return bool(self.punches) and now < self.punches[-1][0] + self.PUNCH_SECONDS

    def game_over_pose(self, assets):
        # 첫 펀치가 내려오기 전 표시 중이던 휴식 캐릭터를 사용한다.
        character = getattr(assets, 'rest_images', {}).get('character_rest')
        if character is not None:
            return character, 1, 1, (0, 0), 300, 236, 232, 0.0, ''
        return assets.character_sheet, 4, 4, (3, 0), 300, 236, 232, 0.0, ''

    def draw(self, assets, now):
        images = getattr(assets, 'rest_images', {})
        broken = self.broken_at is not None and now >= self.broken_at
        character = images.get('character_broken' if broken else 'character_rest')
        if character is None:
            frame = (0, 3) if broken else (3, 0)
            draw_frame(assets.character_sheet, 4, 4, frame, 300, 236, 232, 232)
        else:
            character.draw(300, 236, 232, 232)
        self.punches = [(start, x) for start, x in self.punches
                        if now < start + self.PUNCH_SECONDS]
        for start, offset in self.punches:
            # 각 펀치는 자기 시작 시각을 써서 동시에 진행할 수 있다.
            progress = (now - start) / self.PUNCH_SECONDS
            x, y = 300 + offset, 458 - 159 * progress ** 2
            punch = images.get('punch')
            if punch is None:
                draw_frame(assets.effect_attack_sheet, 1, 4, (0, 3), x, y, 108, 144)
            else:
                punch.composite_draw(pi, '', x, y, 108, 144)
