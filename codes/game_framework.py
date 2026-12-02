# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md의 최신 기준을 확인한다.
    # 시작모드, 설명모드, 종료모드, 미로모드, 전투모드로 전환할 코드 만들어줘
    # 이것으로 코드를 넘나들며 사용하는 형태를 만들 것
    # 이전모드를 저장해 이것으로 처음으로 전환되는지, 전환되는지 확인
    # 이곳에서는 초기화, 모드전환을 관리할 것
"""모드 초기화와 전환을 관리한다."""
from copy import copy
from transitions import Machine
from codes.constraints import CAT_CONSTRAINT, ConstraintNotice
from codes.clap_sound import play_effect
from codes.hud import draw_hud, info_text
from codes.gameover_scene import GameOverScene, draw_crack
from codes.menu_modes import GameOverMenu, PauseMenu
from codes.rest_animation import RestAnimation
from codes.scene_rotation import SceneRotation
from pico2d import SDLK_SPACE
from pico2d import SDLK_ESCAPE
from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDLK_DOWN, SDLK_LEFT, SDLK_RIGHT, SDLK_UP, get_time


class GameFramework:
    REVERSED_KEYS = {SDLK_UP: SDLK_DOWN, SDLK_DOWN: SDLK_UP,
                     SDLK_LEFT: SDLK_RIGHT, SDLK_RIGHT: SDLK_LEFT}
    TIMED_MODES = ('maze_mode', 'battle_mode')
    MODES = ('start_mode', 'instrument_mode', 'guide_mode', 'maze_mode',
             'battle_mode', 'osm_mode', 'tutorial_mode', 'result_mode', 'quit_mode')

    def __init__(self, modes, clock=None, cat_effect=None):
        self.notice = ConstraintNotice()  # 전환 안내와 일반 진행을 분리한다.
        self.cat_effect = cat_effect
        self.modes = modes
        self.game_over_menu = GameOverMenu(modes['start_mode'], self)
        self.pause_menu = PauseMenu(modes['start_mode'], self)
        self.real_clock = clock or get_time
        self.paused_at = None
        self.paused_duration = 0
        self.previous_mode = None
        self.visited = set()
        self.running = True
        self.machine = Machine(model=self, states=self.MODES,
                               initial='start_mode', auto_transitions=False)
        for name in self.MODES:
            self.machine.add_transition('switch_to_' + name, '*', name,
                                        before='_leave', after='_enter')
        self._enter()

    @property
    def current_mode(self):
        return self.state

    def clock(self):
        # 일시정지 중에는 게임 시각을 고정하고 재개 후에는 멈춰 있던 시간을 뺀다.
        now = self.real_clock() if self.paused_at is None else self.paused_at
        return now - self.paused_duration

    def pause_play(self):
        # 메뉴를 열기 전에 누르고 있던 방향키는 재개 시 다시 입력할 수 있게 한다.
        self.paused_at = self.real_clock()
        self.pause_menu.enter(False)
        mode = self.modes[self.state]
        # 튜토리얼과 미로 OSM에 중첩된 플레이 입력도 함께 초기화한다.
        for active in (mode, getattr(mode, 'osm', None), getattr(mode, 'mode', None)):
            if active is not None:
                active.held.clear()

    def resume_play(self, return_to_start=False):
        self.paused_duration += self.real_clock() - self.paused_at
        self.paused_at = None
        if return_to_start:
            # 안내 도중 돌아가도 다음 새 게임에 체력과 점수가 넘어가지 않게 한다.
            if self.notice.pending is not None:
                self.modes[self.notice.pending[0]].pending_session = None
            self.notice.reset()
            self.change_mode('start_mode')

    @property
    def timer_paused(self):
        return self.state == 'tutorial_mode' or self.notice.pending is not None

    @property
    def game_over_active(self):
        return getattr(self.modes[self.state], 'is_game_over', False) is True

    def change_mode(self, name):
        if name not in self.MODES:
            raise ValueError(name)
        tutorial = self.modes.get('tutorial_mode')
        if name == 'maze_mode' and self.state == 'start_mode' and getattr(tutorial, 'completed', True) is False:
            name = 'tutorial_mode'
        if name == 'instrument_mode' or (name == 'maze_mode' and self.state not in self.TIMED_MODES):
            self.notice.reset()
        if self.notice.begin(self.state, name, self.clock()):
            if self.notice.start_health is not None:
                survived = self._constraint_health() >= self.notice.start_health
                self.notice.success_streak = self.notice.success_streak + 1 if survived else 0
            return
        self._change_mode(name)

    def _change_mode(self, name):
        if name != self.state:
            getattr(self, 'switch_to_' + name)()

    @property
    def practicing_constraint(self):
        return self.previous_mode == 'instrument_mode' and self.state in self.TIMED_MODES

    def play_constraint(self, target, key):
        self.notice.reset()  # 선택한 제약만 적용한 뒤 새 판을 초기화한다.
        self.notice.selected = key
        self.notice.active = {key}
        self._change_mode(target)

    def _leave(self):
        mode = self.modes.get(self.state)
        if mode is not None:
            mode.exit()
        self.previous_mode = self.state

    def _enter(self):
        self.game_over_menu.enter(False)
        self.game_over_scene = None
        self.damage_at = None
        self.rest_until = None
        self._start_rotation()
        if self.state == 'quit_mode':
            self.running = False
            return
        mode = self.modes[self.state]
        first_visit = self.state not in self.visited
        mode.enter(first_visit)
        self._start_rest()
        self._start_play_tracking()
        if self.state in self.TIMED_MODES and self.notice.enabled and self.notice.active:
            self.notice.start_health = self._constraint_health()
        if (self.rest_until is None and self.state in (*self.TIMED_MODES, 'osm_mode')
                and self.previous_mode not in self.TIMED_MODES):
            play_effect(getattr(mode, 'assets', None), 'arcade')
        self.visited.add(self.state)

    def _start_play_tracking(self):
        rules = self._current_rules() if self.state in self.TIMED_MODES else None
        damage_count = rules.damage_count if rules is not None else 0
        self.damage_snapshot = rules, damage_count
        self.constraint_damage = damage_count if rules is not None and self.notice.active else None

    def award_constraint_score(self, mode):
        # 기존 전환 결과의 무피해 기준을 사용하고 같은 제약은 한 번만 센다.
        if not self.game_over_active and self.constraint_damage == self._current_rules().damage_count:
            mode.score += 1
            if self.rest_until is None:
                play_effect(mode.assets, 'ready')  # 휴식 이외의 점수 획득만 알린다.
        self.constraint_damage = None

    def _constraint_health(self):
        return self._current_rules().health

    def _current_rules(self):
        mode = self.modes[self.state]
        return mode.player.rules if self.state == 'maze_mode' else mode.rules

    def _start_rest(self):
        # 휴식은 해당 미로 또는 전투를 제한시간 동안 대체한다.
        active = self.state in self.TIMED_MODES and 'rest' in self.notice.active
        self.rest_until = self.clock() + self._current_rules().max_idle_time if active else None
        self.rest_animation = RestAnimation() if active else None

    def _update_rest(self, now):
        mode = self.modes[self.state]
        mode.now = now
        if now < self.rest_until or self.rest_animation.busy(now):
            return
        # 미로 두 판을 묶어서 마지막 휴식이 끝날 때만 무입력 회복을 적용한다.
        last_rest = self.state != 'maze_mode' or self.practicing_constraint or mode.completed == 1
        if last_rest and self.rest_animation.broken_at is None:
            rules = self._current_rules()
            rules.health = min(3, rules.health + 1)
        if self.state == 'maze_mode':
            mode.complete_maze()
            if self.modes[self.state] is mode and self.notice.pending is None:
                # 같은 휴식 제약의 두 번째 미로에는 첫 피격 상태를 넘긴다.
                self.rest_until = now + self._current_rules().max_idle_time
        else:
            mode.successes = mode.CLEAR_ATTACKS
            mode.finish_if_cleared()

    def _damage_rest(self, now):
        self.constraint_damage = None  # 무적으로 피해가 없어도 휴식 중 입력은 실패다.
        rules = self._current_rules()
        rules.health -= 1
        rules.last_update = now
        if self.state == 'maze_mode':
            self.modes[self.state].player.update(now)
        self.note_game_over(now)

    def _draw_rest(self, now):
        mode = self.modes[self.state]
        rules = self._current_rules()
        draw_hud(mode.assets, rules, now, getattr(mode, 'completed', 0), timer_paused=True)
        if not self.game_over_active:
            self.rest_animation.draw(mode.assets, now)
            # 현재 휴식이 시작된 뒤 0.8초가 지나면 캐릭터 위에 표시한다.
            if now >= (self.rest_until - rules.max_idle_time) + .8:
                info_text(mode.assets.notice_font, 264, 385, 'ㅋㅋㅋ')

    def _start_rotation(self):
        # 일반 진입과 재시작마다 회전 기준을 새로 고른다.
        active = self.state in self.TIMED_MODES and 'scene_rotation' in self.notice.active
        self.rotation = SceneRotation(self.clock()) if active else None

    def resolve_game_over(self, restart):
        if not restart:
            self.change_mode('instrument_mode' if self.practicing_constraint else 'start_mode')
            return
        if not self.practicing_constraint:
            self.notice.reset()
        self._start_rotation()
        self.modes[self.state].enter(False)
        self._start_rest()
        self._start_play_tracking()
        self.game_over_menu.enter(False)
        self.game_over_scene = None
        self.damage_at = None

    def note_game_over(self, now=None):
        # 실제 피해가 들어온 프레임에만 페이드 시작 시각을 갱신한다.
        if self.state in self.TIMED_MODES:
            rules = self._current_rules()
            previous, count = self.damage_snapshot
            if rules is previous and rules.damage_count != count:
                self.damage_at = self.clock() if now is None else now
                if self.rest_until is None:
                    play_effect(self.modes[self.state].assets, 'glass')
            self.damage_snapshot = rules, rules.damage_count
        if self.running and self.game_over_scene is None and self.game_over_active:
            now = self.clock() if now is None else now
            mode = self.modes[self.state]
            pose = self._game_over_pose(mode, now)
            self.game_over_scene = GameOverScene(now, pose, mode.score)

    def _game_over_pose(self, mode, now):
        if self.rest_animation is not None:
            return self.rest_animation.game_over_pose(mode.assets)
        pose = mode.game_over_pose()
        return self.rotation.game_over_pose(now, pose) if self.rotation is not None else pose

    def handle_event(self, event):
        # 일시정지 메뉴는 제약과 플레이 방향키 처리보다 먼저 입력을 받는다.
        if event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE and not getattr(event, 'repeat', False):
            if self.paused_at is not None:
                self.resume_play()
            elif self.state in (*self.TIMED_MODES, 'osm_mode', 'tutorial_mode') and not self.game_over_active:
                self.pause_play()
            return
        if self.paused_at is not None:
            return self.pause_menu.handle_event(event)
        if self.notice.pending is not None:
            return  # 안내 중 방향키는 다음 플레이에 전달하지 않는다.
        if self.game_over_active:
            now = self.clock()
            self.note_game_over(now)
            if self.game_over_scene.phase(now) == 'ready':
                self.game_over_menu.handle_event(event)
            return
        if self.rest_until is not None:
            now = self.clock()
            if now >= self.rest_until:
                self.update(now)
            elif event.type == SDL_KEYDOWN and not getattr(event, 'repeat', False):
                # 방향키의 첫 입력만 피해를 주고 이후 입력은 펀치만 그린다.
                if event.key in self.REVERSED_KEYS:
                    if self.rest_animation.hit(now):
                        self._damage_rest(now)
            return
        if self.state in self.TIMED_MODES and event.type == SDL_KEYUP and event.key == SDLK_SPACE:
            # 키를 뗄 때 한 번만 전환하고, 현재 판의 공용 체력을 회복한다.
            mode = self.modes[self.state]
            rules = mode.player.rules if self.state == 'maze_mode' else mode.rules
            rules.invincible = not rules.invincible
            if rules.invincible:
                rules.health = 3
            return
        # 리버스 플레이에서는 누름과 뗌에 같은 반대 방향을 전달한다.
        if (self.state in self.TIMED_MODES and 'reverse' in self.notice.active
                and event.type in (SDL_KEYDOWN, SDL_KEYUP)):
            event = copy(event)
            event.key = self.REVERSED_KEYS.get(event.key, event.key)
        self.modes[self.state].handle_event(event)
        self.note_game_over()

    def update(self, now):
        # 메뉴 이동 연출만 실제 시각으로 진행하고 플레이 갱신은 멈춘다.
        if self.paused_at is not None:
            self.pause_menu.update(now)
            return
        now -= self.paused_duration
        if self.notice.pending is not None:
            target = self.notice.finish(now)
            if target is not None:
                if 'rest' not in self.notice.active:
                    play_effect(self.modes[self.state].assets, 'switch')
                self._change_mode(target)
            return  # 안내 중에는 일반 타이머와 적 큐를 진행하지 않는다.
        if self.game_over_active:
            self.note_game_over(now)
            if self.game_over_scene.phase(now) == 'ready':
                self.game_over_menu.update(now)
            return  # 게임오버 이후에는 플레이 타이머와 제약을 진행하지 않는다.
        if self.rest_until is not None:
            self._update_rest(now)
        else:
            self.modes[self.state].update(now)
        self.note_game_over(now)

    def _active_cat_effect(self, now):
        # 전환 안내와 메뉴에서는 효과를 지우고 새 적용을 기다린다.
        active = (self.state in self.TIMED_MODES and self.notice.pending is None
                  and CAT_CONSTRAINT in self.notice.active)
        if self.cat_effect is not None and self.cat_effect.sync(active, now):
            return self.cat_effect

    def draw(self):
        if self.state == 'tutorial_mode':
            self.modes[self.state].draw()
            return  # 튜토리얼이 강조 표시와 고양이 연출을 직접 그린다.
        now = self.clock()
        if self.game_over_active:
            self.note_game_over(now)
        scene_now = self.game_over_scene.started if self.game_over_scene is not None else now
        cats = self._active_cat_effect(scene_now)
        if cats is not None:
            cats.draw_background(scene_now)
        draw_mode = self.modes[self.state].draw
        if self.rest_until is not None:
            self._draw_rest(scene_now)
        elif self.rotation is not None and self.notice.pending is None and not self.game_over_active:
            self.rotation.draw(now, draw_mode)
        else:
            draw_mode()
        if cats is not None:
            cats.draw_cats(scene_now)
        if self.notice.pending is not None:
            assets = self.modes[self.state].assets
            self.notice.draw(assets.notice_font, assets)
            self.notice.draw_result(assets, now)
        if self.game_over_active:
            self.game_over_scene.draw(self.modes[self.state].assets, now)
            if self.game_over_scene.phase(now) == 'ready':
                self.game_over_menu.draw()
        elif self.state in self.TIMED_MODES:
            # 왼쪽 체력 표시와 오른쪽 패널 사이에 누적 돌파 수를 표시한다.
            mode = self.modes[self.state]
            info_text(mode.assets.notice_font, 326, 550, f'돌파 {mode.score}')
            if self.damage_at is not None and self.paused_at is None:
                elapsed = now - self.damage_at
                if 0 <= elapsed < .2:
                    draw_crack(mode.assets.maze_sheet, .2 - elapsed)
