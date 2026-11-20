"""중앙의 주인공을 향해 날아오는 노트를 맞히는 디버그 제약."""
# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT, SDLK_UP
from pico2d import draw_circle, draw_line, draw_rectangle
from codes.animation import draw_frame
from codes.clap_sound import play_go_sound
from codes.hud import info_text
from codes.menu_modes import MenuMode
from codes.osm_post import DURATION as POST_DURATION, play_post
from codes.rhythm import Rhythm


class OsmMode(MenuMode):
    CENTER = (300, 300)
    SPEED = 1.25  # 채보 박자와 화살표 이동에 같은 배속을 적용한다.
    TRAVEL = .5 / SPEED
    RADIUS = 180
    HIT_RADIUS = 34  # 기존 67픽셀의 절반을 정수 픽셀로 반올림한다.
    SUCCESS_SECONDS = .2 / SPEED
    WINDOW = Rhythm.WINDOW / SPEED  # 빨라진 이웃 노트의 판정 범위가 겹치지 않게 한다.
    # 입력과 화살표는 노트가 출발한 쪽을 가리킨다.
    DIRECTIONS = {SDLK_UP: (0, 1), SDLK_DOWN: (0, -1),
                  SDLK_LEFT: (-1, 0), SDLK_RIGHT: (1, 0)}
    # 120 BPM의 8분음표 칸에 도입·교차·마무리 구절을 배치한다.
    TICK = .25 / SPEED
    PATTERN = (SDLK_LEFT, SDLK_UP, SDLK_LEFT, SDLK_DOWN, SDLK_UP, SDLK_RIGHT, SDLK_DOWN, SDLK_LEFT,
               SDLK_DOWN, SDLK_RIGHT, SDLK_UP, SDLK_LEFT, SDLK_UP, SDLK_RIGHT, SDLK_DOWN, SDLK_UP,
               SDLK_RIGHT, SDLK_LEFT, SDLK_DOWN, SDLK_RIGHT, SDLK_UP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT)
    TICKS = (2, 6, 10, 12, 14, 18, 22, 24, 26, 28, 29, 30,
             32, 34, 35, 36, 38, 40, 41, 42, 44, 45, 46, 47)
    DURATION = (TICKS[-1] + 1) * TICK

    def __init__(self, assets, *, embedded=False):
        super().__init__(assets.font, '[미로] OSM', (), {})
        self.assets = assets
        self.embedded = embedded  # 일반 미로 진행이 결과 이후의 전환을 맡는다.

    def enter(self, first_visit):
        super().enter(first_visit)
        # 목록에서 다시 시작하면 첫 노트부터 진행한다.
        self.hits = 0
        self.index = 0
        self.hit_keys = set()
        self.feedback = ''
        self.now = self.framework.clock()
        self.success_until = self.now
        self.started = self.now
        self.post_music, self.post_started = None, False
        self.song_duration, self.window = self.DURATION, self.WINDOW
        self.notes = tuple((tick * self.TICK, (key,)) for tick, key in zip(self.TICKS, self.PATTERN))
        post = getattr(self.assets, 'osm_post', None)
        if post is not None and not self.embedded and getattr(self.framework, 'previous_mode', None) == 'start_mode':
            # 첫 노트가 보이는 동안 음원 시작을 기다린다.
            self.notes, self.post_music = post
            self.started += self.TRAVEL
            self.song_duration, self.window = POST_DURATION, .04
        self.arrival = self.started + self.notes[0][0]
        music = None if self.post_music is not None else getattr(self.assets, 'osm_music', None)
        if music is not None:
            music.play()  # 채보 시계를 기록한 순간부터 같은 박자의 음악을 재생한다.

    def exit(self):
        if self.post_started and self.post_music is not None:
            self.post_music.stop()  # 곡 도중 창을 닫을 때도 재생을 멈춘다.
        super().exit()

    def next_note(self):
        # 입력 시각과 관계없이 다음 노트는 원래 박자에 도착한다.
        self.index += 1
        self.hit_keys.clear()
        if self.index < len(self.notes):
            self.arrival = self.started + self.notes[self.index][0]

    def update(self, now):
        self.now = now
        if self.post_music is not None and now >= self.started + self.song_duration:
            self.post_music.stop()  # 지정된 구간의 끝에서 남은 음원을 끊는다.
            self.post_music = None
        if self.post_music is not None and not self.post_started and now >= self.started:
            self.post_started = True
            play_post(self.post_music, now - self.started)
        while self.index < len(self.notes) and now > self.arrival + self.window + 1e-9:
            self.feedback = '놓침'
            self.next_note()

    def handle_event(self, event):
        if event.type == SDL_KEYUP:
            self.held.discard(event.key)
        if event.type != SDL_KEYDOWN or event.key not in self.DIRECTIONS:
            return
        if event.key in self.held or getattr(event, 'repeat', False):
            return
        self.held.add(event.key)
        now = self.framework.clock()
        if self.index == len(self.notes):
            # 마지막 박의 음악이 끝난 다음에 목록으로 돌아간다.
            if not self.embedded and event.key == SDLK_RIGHT and now >= self.started + self.song_duration:
                # 이스터에그와 디버그 연습은 각각 진입한 메뉴로 돌아간다.
                target = 'start_mode' if self.framework.previous_mode == 'start_mode' else 'instrument_mode'
                self.framework.change_mode(target)
            return
        self.update(now)
        if self.index == len(self.notes):
            return
        on_time = abs(now - self.arrival) <= self.window + 1e-9
        if event.key in self.notes[self.index][1] and on_time:
            # 지정된 키를 같은 판정 창 안에서 모두 눌러야 성공으로 센다.
            self.hit_keys.add(event.key)
            if len(self.hit_keys) < len(self.notes[self.index][1]):
                return
            play_go_sound(self.assets)  # 정확한 노트 입력에만 전구 파열음을 재생한다.
            self.hits += 1
            self.success_until = now + self.SUCCESS_SECONDS
            self.feedback = '성공'
            self.next_note()
        elif now >= self.arrival - self.TRAVEL:
            self.feedback = '화살표 방향과 타이밍을 맞추세요'

    def draw(self):
        x, y = self.CENTER
        draw_rectangle(100, 100, 500, 500, 255, 255, 255)
        # 가로·세로 이동선과 중앙 판정 영역을 표시한다.
        draw_line(120, y, 480, y, 80, 80, 80)
        draw_line(x, 120, x, 480, 80, 80, 80)
        # 원 둘레에 화살표의 중심이 닿는 순간을 판정한다.
        pulse = max(0.0, min(1.0, (self.success_until - self.now) / self.SUCCESS_SECONDS))
        shade = round(150 + 85 * pulse)
        draw_circle(x, y, self.HIT_RADIUS, shade, shade, shade)
        sheet = self.assets.character_sheet
        draw_frame(sheet, 4, 4, (0, int(pulse > 0)), x, y, 44, 44)
        info_text(self.assets.notice_font, 100, 550, self.title)
        info_text(self.font, 530, 400, f'성공 {self.hits}/{len(self.notes)}')
        info_text(self.font, 530, 360, '화살표가 원에 닿을 때 방향키')
        if self.index == len(self.notes):
            result = '클리어' if self.hits * 4 >= len(self.notes) * 3 else '종료'
            info_text(self.font, 530, 320, result if self.embedded else f'{result} · 오른쪽으로 복귀')
        else:
            info_text(self.font, 530, 320, self.feedback)
            # 먼저 도착하는 노트의 뒤에 다음 노트도 미리 보여 준다.
            for index in range(self.index, len(self.notes)):
                time, keys = self.notes[index]
                remaining = self.started + time - self.now
                if remaining > self.TRAVEL:
                    break
                for key in keys:
                    self.draw_note(key, remaining)

    def draw_note(self, key, remaining):
        dx, dy = self.DIRECTIONS[key]
        distance = self.HIT_RADIUS + (self.RADIUS - self.HIT_RADIUS) * remaining / self.TRAVEL
        x, y = self.CENTER
        x, y = round(x + dx * distance), round(y + dy * distance)
        column = (SDLK_LEFT, SDLK_RIGHT, SDLK_UP, SDLK_DOWN).index(key)
        for radius in range(20, 23):  # 화살표와 같은 빨강으로 원을 3픽셀 두께로 그린다.
            draw_circle(x, y, radius, 255, 0, 0)
        draw_frame(self.assets.effect_sheet, 2, 4, (1, column), x, y, 65, 65)
