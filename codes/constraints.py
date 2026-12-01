# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md의 최신 기준을 확인한다.
"""무작위 단일 제약과 전환 안내를 관리한다."""
from codes.animation import draw_frame
from codes.hud import panel, info_text
from pico2d import draw_rectangle
from codes.maze_bomber import BomberRound
from ctypes import byref, c_int
from math import radians
from sdl2.sdlttf import TTF_SizeUTF8
import random

CAT_CONSTRAINT = 'cat'

def draw_notice_title(font, title):
    # 실제 글자 폭으로 400×400 플레이 영역의 가운데를 맞춘다.
    width = c_int()
    TTF_SizeUTF8(font.font, title.encode('utf-8'), byref(width), None)
    info_text(font, 300 - width.value / 2, 300, title)


class ConstraintNotice:
    DURATION = 1.0
    # OSM은 디버그 메뉴에서만 선택하도록 일반 추첨에서 제외한다.
    OPTIONS = {'maze_mode': ('maze_cross', CAT_CONSTRAINT, 'maze_darkness', 'maze_bomber',
                             'scene_rotation', 'reverse', 'maze_shy_exit',
                             'maze_demanding_exit', 'maze_tetris', 'rest'),
               'battle_mode': ('battle_placeholder', 'battle_rhythm', CAT_CONSTRAINT,
                               'battle_building', 'battle_hidden_enemy', 'scene_rotation',
                               'battle_explosion', 'reverse', 'rest')}

    def __init__(self):
        # 첫 전투를 마친 뒤부터 안내하며 새 게임에서는 초기화한다.
        self.enabled = False
        self.pending = None
        self.active = set()  # 현재 선택한 제약 하나만 보관한다.
        self.selected = None
        self.start_health, self.success_streak = None, 0  # 직전 제약의 시작 체력과 연속 성공을 기록한다.

    def reset(self):
        self.__init__()

    def begin(self, source, target, now):
        # 최초 미로에서 전투로 갈 때는 제약을 발동하지 않는다.
        if source == "battle_mode" and target == "maze_mode":
            self.enabled = True
        if self.enabled and source != target and {source, target} == set(self.OPTIONS):
            # 안내를 시작할 때 진입 모드의 제약 하나만 미리 선택한다.
            self.selected = random.choice(self.OPTIONS[target])
            self.pending = (target, now)
            return True
        return False

    def finish(self, now):
        # 안내 완료 시 미리 선택한 단일 제약으로 교체한다.
        if self.pending is None or now - self.pending[1] < self.DURATION:
            return None
        target = self.pending[0]
        self.active = {self.selected}  # 이전 제약을 교체하여 한 개만 적용한다.
        self.pending = None
        return target

    def description(self, mode):
        # 안내 시작 때 선택한 제약과 실제 적용 설명을 일치시킨다.
        return {'maze_cross': '중앙에서 열린 출구를 6회 선택',
                'maze_placeholder': '추가 효과 없이 출구에 도착',
                'maze_darkness': '주인공 주변만 보이는 미로',
                'maze_bomber': f'{BomberRound.FUSE_SECONDS:g}초 뒤 십자 폭탄 {BomberRound.BOMB_COUNT}개의 범위를 피하세요',
                'maze_osm': '박자에 맞춰 방향키 · 24노트 중 18개 성공 시 클리어',
                'maze_shy_exit': '가까이 가면 출구가 다른 통로로 한 번 이동',
                'maze_demanding_exit': '중앙에서 방향키 판정 6회',
                'maze_tetris': '제한시간의 절반 동안 블록 네 개 배치',
                'rest': '방향키 없이 휴식 완료 시 체력 1 회복 · 첫 방향키 입력 시 1 감소',
                'battle_placeholder': '추가 효과 없음',
                'battle_building': '접촉 중 좌우 타격 · 위로 점프 또는 띄우기',
                'battle_explosion': '3초 안에 오른쪽 15회 · 실패 시 체력 1 감소',
                'battle_hidden_enemy': '적 준비 표시는 X · 내 공격 화살표는 첫 입력 전까지 표시',
                'scene_rotation': '배경 위의 플레이 요소가 계속 회전합니다',
                'reverse': '위·아래와 왼쪽·오른쪽 방향키가 서로 바뀝니다',
                CAT_CONSTRAINT: f'{"미로" if mode == "maze_mode" else "전투"} 시야를 가리는 고양이',
                'battle_rhythm': '두 패턴 따라 입력 · 실패한 패턴마다 체력 1 감소'}.get(self.selected, '')

    def draw(self, font, assets=None):
        if self.pending is not None:
            panel(100, 100, 500, 500, dark=True, outline=False)
            draw_notice_title(font, self.title())
            if assets is not None:
                self.draw_new_constraint(assets)

    def draw_new_constraint(self, assets):
        # 새 제약은 왼쪽 그림과 오른쪽 한 줄 설명으로 안내한다.
        if self.selected == 'maze_tetris':
            for x, y in ((147, 231), (161, 231), (175, 231), (161, 245)):
                draw_rectangle(x, y, x + 12, y + 12, 255, 215, 65, filled=True)
        elif self.selected == 'rest':
            # 휴식 안내는 제목과 그림만 보여 준다.
            draw_frame(assets.character_sheet, 4, 4, (3, 0), 300, 248, 55, 55)
            return
        elif self.selected in ('maze_shy_exit', 'maze_demanding_exit'):
            draw_frame(assets.maze_sheet, 2, 4, (0, 0), 166, 248, 44, 44)
        else:
            return
        hints = {'maze_shy_exit': '가까이 가면 출구가 한 번 이동',
                 'maze_demanding_exit': '중앙에서 표시된 방향키 6회',
                 'maze_tetris': '제한시간 절반 동안 블록 네 개 배치'}
        info_text(assets.font, 205, 248, hints[self.selected])

    def draw_result(self, assets, now):
        if self.start_health is not None:
            elapsed = now - self.pending[1]  # 안내 시간을 기준으로 왼쪽으로 이동한다.
            angle = (-5, 5)[int(elapsed / .3) % 2]
            draw_frame(assets.result_sheet, 2, 4, (1, min(self.success_streak + 1, 3)),
                       420 - 240 * elapsed / self.DURATION, 220, 112, 112, radians(angle))

    def title(self):
        # 전환 안내와 디버그 메뉴가 같은 제약 이름을 표시한다.
        return {'maze_cross': '[미로] 출구가 코앞에!',
                'maze_placeholder': '[미로] 기본',
                'maze_darkness': '[미로] 어두ComCom',
                'maze_bomber': '[미로] 봄버맨',
                'maze_osm': '[미로] OSM',
                'maze_shy_exit': '[미로] 부끄러운 출구',
                'maze_demanding_exit': '[미로] 금쪽이 출구',
                'maze_tetris': '[미로] 테트리스',
                'rest': '[미로/전투] 휴식(강제)',
                'battle_building': '[전투] 건물부수기',
                'battle_explosion': '[전투] 터질듯한 과제???',
                'battle_hidden_enemy': '[전투] 눈치백단',
                'scene_rotation': '[미로/전투] 세상이 미쳐 돌아가는구나',
                'reverse': '[미로/전투] 리버스',
                CAT_CONSTRAINT: '고양이다아아아아',
                'battle_placeholder': '[전투] 기본', 'battle_rhythm': '[전투] 리듬 지옥'}.get(self.selected, '')
