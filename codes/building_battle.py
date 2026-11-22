# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""건물부수기의 낙하, 충돌과 층별 타격 상태를 관리한다."""
from pico2d import draw_line
from codes.hud import info_text

class BuildingBattle:
    CENTER_X, WIDTH = 350, 190
    FLOOR, PLAYER_SIZE, FLOOR_HEIGHT = 130, 100, 42
    CRUSH_BOTTOM = FLOOR + PLAYER_SIZE - 20  # 지상 피격 범위 안으로 20픽셀 들어오면 피해를 준다.
    GRAVITY, HITS_PER_FLOOR = 1000, 8  # 각 층은 8번 타격하면 부서진다.
    BUILDING_RATE = .5
    LAUNCH_GAP = 10  # 건물을 띄울 수 있는 최대 간격이다.
    CONTACT_SECONDS = .45  # 공중에서 밑면을 따라가는 시간이다.
    DETACH_RATE = 2.2

    def __init__(self, now):
        self.floors = 3  # 전투마다 최대 층수인 3층으로 시작한다.
        self.hits = 0
        self.bottom, self.fall_speed = 540, 0
        self.feet, self.jump_speed = self.FLOOR, 0
        self.launched_in_jump = False
        self.player_gravity = self.GRAVITY
        self.follow_until = None
        self.impact_at = None
        self.slow_until = now
        self.updated_at = now

    def fall(self, dt, gravity):
        # 건물은 지상 피격 높이까지만 내려간다.
        rest = self.CRUSH_BOTTOM
        self.bottom = max(rest, self.bottom + self.fall_speed * dt - .5 * gravity * dt ** 2)
        self.fall_speed = self.fall_speed - gravity * dt if self.bottom > rest else 0

    def update(self, now):
        if now <= self.updated_at:
            return
        dt = now - self.updated_at
        self.updated_at = now
        # 피격 후 감속 구간이 끝나는 프레임은 두 가속도로 나눠 계산한다.
        slow_dt = min(dt, max(0, self.slow_until - (now - dt)))
        if slow_dt:
            self.fall(slow_dt * self.BUILDING_RATE, self.GRAVITY * .35)
        if slow_dt < dt:
            self.fall((dt - slow_dt) * self.BUILDING_RATE, self.GRAVITY)
        if self.floors and self.feet == self.FLOOR and self.bottom <= self.CRUSH_BOTTOM:
            return self.crush_grounded(now)
        # 공중에서도 건물이 내려오면 주인공의 머리가 밑면을 통과하지 않는다.
        limit = max(self.FLOOR, self.bottom - self.PLAYER_SIZE)
        if self.follow_until is not None:
            self.follow_bottom(limit, now)
            return
        next_feet = self.feet + self.jump_speed * dt - .5 * self.player_gravity * dt ** 2
        if limit > self.FLOOR and next_feet >= limit:
            self.follow_until = now + self.CONTACT_SECONDS
            self.impact_at = now
            self.follow_bottom(limit, now)
            return
        self.feet = min(limit, max(self.FLOOR, next_feet))
        self.jump_speed = self.jump_speed - self.player_gravity * dt if self.FLOOR < self.feet < limit else 0

    @property
    def gap(self):
        # 주인공 머리에서 건물 밑면까지의 수직 간격이다.
        return self.bottom - (self.feet + self.PLAYER_SIZE)

    def follow_bottom(self, limit, now):
        # 이탈 후 속도와 가속도는 실제 시간 기준 건물 낙하의 2.2배로 맞춘다.
        self.feet = limit
        self.jump_speed = self.fall_speed * self.BUILDING_RATE
        if now >= self.follow_until:
            self.follow_until = None
            self.jump_speed = min(-30, self.jump_speed * self.DETACH_RATE)
            self.player_gravity = self.GRAVITY * self.BUILDING_RATE ** 2 * self.DETACH_RATE

    def jump(self):
        # 건물이 가까우면 건물을 띄우고, 떨어져 있으면 바닥에서만 점프한다.
        if self.gap <= self.LAUNCH_GAP:
            # 지상에서는 제한 없이, 공중에서는 이번 점프에 한 번만 띄운다.
            airborne = self.feet > self.FLOOR
            if airborne and self.launched_in_jump:
                return False
            self.launched_in_jump = airborne
            self.fall_speed = 475
            return True
        if self.feet == self.FLOOR:
            self.launched_in_jump = False
            self.jump_speed = 520  # 자유 점프의 꼭짓점은 건물의 상승 높이보다 높다.
            self.player_gravity = self.GRAVITY
            return True
        return False

    def attack(self):
        # 맞닿은 맨 아래층의 내구도를 소모하며 윗층은 다시 떨어진다.
        if self.floors == 0 or self.gap > 1:
            return False
        self.hits = (self.hits + 1) % self.HITS_PER_FLOOR
        if self.hits == 0:
            self.break_floor()
        return True

    def break_floor(self):
        # 타격과 지상 충돌 모두 현재 밑층만 제거한다.
        self.follow_until = None
        self.floors -= 1
        self.bottom += self.FLOOR_HEIGHT

    def crush_grounded(self, now):
        # 압착된 층의 남은 내구도를 완료 진행에 반영한다.
        remaining = self.HITS_PER_FLOOR - self.hits
        self.break_floor()
        self.hits = 0
        self.fall_speed = self.jump_speed = 0
        self.impact_at = now
        self.slow_until = now + .6
        return remaining

    def draw(self, assets):
        # 메뉴 패널을 한 층씩 쌓고 주인공이 서는 바닥을 표시한다.
        draw_line(120, self.FLOOR, 490, self.FLOOR, 255, 255, 255)
        for floor in range(self.floors):
            y = self.bottom + (floor + .5) * self.FLOOR_HEIGHT
            assets.menu_image.draw(self.CENTER_X, y, self.WIDTH, self.FLOOR_HEIGHT)
        info_text(assets.font, 95, 85, '←·→ 타격   ↑ 점프 / 건물 띄우기')
        if self.floors:
            remaining = self.HITS_PER_FLOOR - self.hits
            info_text(assets.font, 95, self.bottom + 21, f'맨 아래층 내구도 {remaining}')
            # 건물 밑면과 주인공 머리 높이를 다른 색과 길이로 표시한다.
            x, half_width = self.CENTER_X, self.WIDTH // 2
            head = self.feet + self.PLAYER_SIZE
            draw_line(x - half_width, self.bottom, x + half_width, self.bottom, 255, 200, 80)
            draw_line(x - 60, head, x + 60, head, 95, 225, 255)
        self.draw_impact()

    def draw_impact(self):
        # 밑층이 부서져도 주인공과 닿았던 높이에서 충돌선을 표시한다.
        if self.impact_at is None or self.updated_at - self.impact_at >= .18:
            return
        x, y = self.CENTER_X, min(self.bottom, self.feet + self.PLAYER_SIZE)
        for side in (-1, 1):
            draw_line(x + side * 44, y - 3, x + side * 68, y - 14, 255, 232, 105)
            draw_line(x + side * 43, y + 1, x + side * 64, y + 6, 255, 255, 255)
