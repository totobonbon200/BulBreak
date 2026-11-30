# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md의 최신 기준을 확인한다.
"""미로와 전투가 공유하는 파괴 이미지와 게임오버 결과 연출."""
from math import sin, tau
from codes.animation import draw_frame

def draw_crack(sheet, opacity):
    sheet.opacify(opacity)
    try:
        draw_frame(sheet, 2, 4, (0, 3), 400, 300, 800, 600)
    finally:
        sheet.opacify(1.0)  # 이후 미로 타일에 투명도가 남지 않게 한다.


class GameOverScene:
    # 이동, 파괴 결과, 스티커, 선택지 표시의 경계를 초 단위로 관리한다.
    ROTATE_END, STAMP_START, READY_START = 1.0, 1.3, 2.0
    BROKEN_WIDTH, BROKEN_HEIGHT, BROKEN_BOTTOM = 232, round(232 * .6), 120
    POSITION = (140, BROKEN_BOTTOM + BROKEN_HEIGHT / 2)

    def __init__(self, started, pose, score):
        self.started, self.pose, self.score = started, pose, score

    def draw(self, assets, now):
        draw_crack(assets.maze_sheet, .5)  # 기존 치명타 파괴 이미지를 결과 연출 뒤에 유지한다.
        elapsed = now - self.started
        phase = self.phase(now)
        if phase == 'rotate':
            self.draw_rotate(elapsed)
            return
        self.draw_broken(assets)
        if phase in ('stamp', 'ready'):
            self.draw_stamp(assets, elapsed)

    def draw_rotate(self, elapsed):
        sheet, rows, columns, frame, x, y, size, rotation, flip = self.pose
        progress = min(1.0, max(0.0, elapsed / self.ROTATE_END))
        end_x, end_y = self.POSITION
        draw_frame(sheet, rows, columns, frame, x + (end_x - x) * progress,
                   y + (end_y - y) * progress, size, size,
                   rotation + 3 * tau * progress, flip)

    def draw_broken(self, assets):
        x, y = self.POSITION
        # 기존 휴식 파괴 이미지의 가로 크기와 하단을 유지한다.
        size = self.BROKEN_WIDTH, self.BROKEN_HEIGHT
        broken = getattr(assets, 'rest_images', {}).get('character_broken')
        if broken is None:
            draw_frame(assets.character_sheet, 4, 4, (0, 3), x, y, *size)
        else:
            broken.draw(x, y, *size)
        assets.notice_font.draw(260, y, f'돌파 {self.score}', (255, 255, 255))

    def stamp_column(self, attached_for):
        # 부착 뒤 최상위 등급만 3열과 4열을 번갈아 표시한다.
        if self.score <= 10:
            return 0
        if self.score <= 29:
            return 1
        return 2 + int(max(0, attached_for) / .15) % 2

    def draw_stamp(self, assets, elapsed):
        flight = min(1.0, max(0.0, (elapsed - self.STAMP_START) / .4))
        attached_for = elapsed - (self.STAMP_START + .4)
        shake = max(0.0, 1.0 - max(0.0, attached_for) / .3)
        # 오른쪽 메뉴 영역 위쪽에 크게 붙여 하단 선택지와 겹치지 않도록 한다.
        x = 630 + 9 * shake * sin(tau * 15 * max(0.0, attached_for))
        size = 250 * (1 + 2.5 * (1 - flight) ** 2)
        draw_frame(assets.result_sheet, 2, 4, (0, self.stamp_column(attached_for)),
                   x, 335 + 315 * (1 - flight) ** 2, size, size)

    def phase(self, now):
        if now < self.started + self.ROTATE_END:
            return 'rotate'
        if now < self.started + self.STAMP_START:
            return 'broken'
        return 'stamp' if now < self.started + self.READY_START else 'ready'
