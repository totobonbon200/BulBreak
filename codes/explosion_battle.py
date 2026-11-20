# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""터질듯한 과제의 입력 제한 시간과 타격을 관리한다."""
from codes.animation import draw_frame
from codes.clap_sound import EXPLOSION_SECONDS


class ExplosionBattle:
    TARGET = 15
    EFFECT_SECONDS = .3
    RESULT_SECONDS = EXPLOSION_SECONDS + .3  # 폭발음이 끝난 뒤에도 결과를 잠시 표시한다.

    def __init__(self, now, duration):
        self.deadline, self.hits = now + duration, []
        self.result_at = None

    def press(self, now):
        # 제한 시각 이후에는 마지막 타격도 받지 않는다.
        if now >= self.deadline or len(self.hits) >= self.TARGET:
            return False
        self.hits.append(now)
        return True

    def resolve(self, now):
        # 결과 시각을 한 번만 기록해 피해와 효과음의 중복을 막는다.
        if self.result_at is None and (len(self.hits) == self.TARGET or now >= self.deadline):
            self.result_at = now
            return True
        return False

    def showing_result(self, now):
        return self.result_at is not None and now < self.result_at + self.RESULT_SECONDS

    def draw(self, assets, now):
        # 판정이 끝나면 적 위치의 과제를 결과 이미지로 바꾼다.
        name = 'explode'
        if self.result_at is not None:
            name = 'exploded' if len(self.hits) == self.TARGET else 'notexploded'
        self.draw_image(assets, name, 350, 1.0)
        for hit in self.hits:
            progress = (now - hit) / self.EFFECT_SECONDS
            if 0 <= progress < 1:
                self.draw_image(assets, 'explode', 350 + 380 * progress, 1 - progress)

    def draw_result(self, assets, now):
        if self.showing_result(now):
            # 초반에 빠르게 확대하고 전환 직전까지 부드럽게 커진다.
            progress = (now - self.result_at) / self.RESULT_SECONDS
            size = 150 + 210 * (1 - (1 - progress) ** 2)
            name = 'exploded' if len(self.hits) == self.TARGET else 'notexploded'
            self.draw_image(assets, name, 350, 1.0, size)

    def draw_image(self, assets, name, x, opacity, size=150):
        image = assets.explosion_images.get(name)
        if image is not None:
            self.draw_sprite(image, x, opacity, size)
            return
        # 원본이 없는 체크아웃에서도 기존 효과 시트로 제약을 실행한다.
        sheet = assets.effect_sheet
        frame = {'explode': (0, 2), 'exploded': (0, 0), 'notexploded': (0, 1)}[name]
        sheet.opacify(opacity)
        try:
            draw_frame(sheet, 2, 4, frame, x, 360, size, size)
        finally:
            sheet.opacify(1.0)

    def draw_sprite(self, image, x, opacity, size):
        # 원본 비율을 유지하고 다음 프레임에 쓸 불투명도를 복원한다.
        scale = size / max(image.w, image.h)
        image.opacify(opacity)
        try:
            image.draw(x, 360, image.w * scale, image.h * scale)
        finally:
            image.opacify(1.0)
