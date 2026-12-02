# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md의 최신 기준을 확인한다.
"""미로 모드의 입력, 진행, 표시를 연결한다."""
from math import pi
from pico2d import *

from codes.maze import Maze
from codes.maze_bomber import BomberRound, choose_spawn
from codes.maze_darkness import draw_darkness, draw_exit_hint
from codes.maze_exits import DemandingExit, ShyExit
from codes.tetris_maze import TetrisMaze
from codes.clap_sound import play_effect, play_go_sound
from codes.cross_maze import CrossMaze
from codes.gameover import GameOverRules
from codes.hud import draw_hud
from codes.osm_mode import OsmMode
from codes.character import Character


class MazeMode:
    # 실행 시에는 일시정지 시간을 제외한 공용 시각을 사용한다.
    clock = None

    def __init__(self, assets):
        self.assets = assets
        self.pending_session = None
        self.held = set()
        self.reset(get_time())

    def reset(self, now):
        self.osm = None
        self.size = 6
        self.completed = 0
        self.score = 0
        self.cross_count = 0  # 한 미로에서 출구 방향 선택 여섯 번을 센다.
        notice = getattr(getattr(self, 'framework', None), 'notice', None)
        self.cross_enabled = notice is not None and isinstance(notice.active, set) and 'maze_cross' in notice.active
        self.rest_enabled = isinstance(getattr(notice, 'active', None), set) and 'rest' in notice.active
        self.darkness = notice is not None and isinstance(notice.active, set) and 'maze_darkness' in notice.active
        self.maze = self.build_maze(now)
        active = getattr(notice, 'active', None)
        # 리버스에서는 주인공만 뒤집힌 모습으로 표시한다.
        rotation = pi if isinstance(active, set) and 'reverse' in active else 0.0
        self.player = Character(self.maze.entrance, now, rotation=rotation)
        self.player.rules.enter_maze(now, idle_limit=self.maze_idle_limit)
        self.now = now
        self.message = '방향키: 이동 / 벽은 두 번 공격'
        self.transitioned = False
        self.bomber = None
        if notice is not None and isinstance(notice.active, set) and 'maze_bomber' in notice.active:
            self.start_bomber_round()

    @property
    def maze_idle_limit(self):
        if self.darkness:
            return 4.0
        base = GameOverRules.MAZE_LIMIT
        if self.rest_enabled:
            return base  # 휴식 제약은 기존의 고정 진행 시간을 사용한다.
        # 점수와 관계없이 기본 시간을 쓰고, 이동하는 출구에는 탐색 시간을 더 준다.
        return base * 1.5 if self.shy_exit is not None else base

    def build_maze(self, now, entrance=(0, 0)):
        # 새 미로가 시작될 때 출구 제약과 블록 배치를 초기화한다.
        active = getattr(getattr(getattr(self, 'framework', None), 'notice', None), 'active', None)
        active = active if isinstance(active, set) else set()
        self.shy_exit = ShyExit() if 'maze_shy_exit' in active else None
        self.demanding_exit = None
        if 'maze_demanding_exit' in active:
            maze = CrossMaze()  # 출구가 코앞에!와 같은 중앙 배치에서 첫 방향을 고른다.
            self.demanding_exit = DemandingExit()
            self.demanding_exit.set_direction(maze)
            return maze
        if 'maze_tetris' in active:
            return TetrisMaze(now, GameOverRules.MAZE_LIMIT)
        return CrossMaze() if self.cross_enabled else Maze(self.size, entrance)

    def start_bomber_round(self):
        # 현재 주인공 위치를 기준으로 새 폭탄과 판정 시간을 정한다.
        self.player.position = choose_spawn(self.maze)
        self.bomber = BomberRound(self.maze, self.player.position, self.now)

    @property
    def is_game_over(self):
        return self.player.rules.is_over

    def enter(self, first_visit):
        self.held.clear()
        self.reset((self.clock or get_time)())
        if self.pending_session is not None:
            self.player.rules, self.score = self.pending_session
            self.pending_session = None
            self.player.rules.enter_maze(self.now, idle_limit=self.maze_idle_limit)
        active = getattr(getattr(getattr(self, 'framework', None), 'notice', None), 'active', None)
        if isinstance(active, set) and 'maze_osm' in active:
            # OSM을 해당 미로 구간의 첫 판으로 시작한다.
            self.osm = OsmMode(self.assets, embedded=True)
            self.osm.framework = self.framework
            self.osm.enter(first_visit)

    def exit(self):
        self.held.clear()

    def handle_event(self, event):
        if self.osm is not None:
            self.osm.handle_event(event)
            return
        directions = {SDLK_UP: (-1, 0), SDLK_DOWN: (1, 0),
                      SDLK_LEFT: (0, -1), SDLK_RIGHT: (0, 1)}
        if event.type == SDL_KEYUP:
            self.held.discard(event.key)
        elif event.type == SDL_KEYDOWN and event.key in directions:
            if getattr(event, 'repeat', False):
                return
            if event.key in self.held:
                return
            self.held.add(event.key)
            if not self.player.is_playing:
                if event.key == SDLK_DOWN:
                    self.reset((self.clock or get_time)())
                    self.transitioned = True
                elif event.key == SDLK_UP:
                    self.framework.change_mode('start_mode')
                return
            if self.transitioned:
                return
            if self.demanding_exit is not None:
                self.demanding_exit.handle_direction(self, directions[event.key])
                return
            self.player.position, result = self.maze.step(
                self.player.position, directions[event.key])
            if self.shy_exit is not None:
                result = self.shy_exit.after_step(self.maze, self.player.position, result)
            if self.bomber is not None and result == 'exit':
                result = 'moved'  # 봄버맨의 출구 성공은 폭탄 판정으로만 결정한다.
            # 봄버맨은 방향 입력에도 별도 폭탄 타이머만 사용한다.
            self.player.react(self.now, result, directions[event.key],
                              use_idle_timer=self.bomber is None, recover=self.cross_enabled)
            self.message = {'hit': '벽: 한 번 더 공격',
                            'broken': '벽 파괴 완료! 다시 누르면 이동',
                            'blocked': '미로의 경계입니다',
                            'moved': '방향키: 이동 / 벽은 두 번 공격',
                            'exit': '다음 미로'}[result]
            if result == 'broken':
                play_effect(self.assets, 'glass')
            if result == 'exit':
                play_go_sound(self.assets)
                if self.cross_enabled:
                    self.cross_count += 1
                    if self.cross_count < 6:
                        self.maze.choose_exit()
                        self.player.position = self.maze.entrance
                        self.message = f'출구 방향 선택: {self.cross_count}/6'
                        return
                self.complete_maze()

    def complete_maze(self):
        # 실제 출구와 폭탄 판정이 같은 미로 완료 흐름을 사용한다.
        if self.is_game_over:
            return  # 마지막 입력으로 체력을 모두 잃으면 완료보다 게임오버가 우선이다.
        self.completed += 1
        if self.completed == 2 or getattr(self.framework, 'practicing_constraint', False) is True:
            self.framework.award_constraint_score(self)
        if self.completed == 2:
            battle = self.framework.modes['battle_mode']
            battle.pending_session = (self.player.rules, self.score)
            self.framework.change_mode('battle_mode')
            return
        self.advance_maze()

    def advance_maze(self):
        # 디버그 한 판은 출구에 도착하면 선택 목록으로 돌아간다.
        if getattr(self.framework, 'practicing_constraint', False) is True:
            self.framework.change_mode('instrument_mode')
            return
        # 일반 진행에서는 직전 출구에서 다음 미로를 시작한다.
        self.now = (self.clock or get_time)()
        self.cross_count = 0
        self.maze = self.build_maze(self.now, self.maze.exit)
        self.player.enter_maze(self.maze.entrance, self.now, idle_limit=self.maze_idle_limit)
        if self.bomber is not None:
            self.start_bomber_round()
        self.message = '방향키: 이동 / 벽은 두 번 공격'
        self.transitioned = True

    def update(self, now):
        self.now = now
        self.transitioned = False
        if self.osm is not None:
            # 미로 타이머를 멈추고, 곡이 끝난 뒤 결과를 잠깐 보여 준다.
            self.osm.update(now)
            if now >= self.osm.started + self.osm.DURATION + .4:
                # OSM은 뒤따르는 기본 미로와 별도로 곡 결과가 확정될 때 집계한다.
                if self.osm.hits * 4 >= len(self.osm.notes) * 3:
                    self.framework.award_constraint_score(self)
                else:
                    self.framework.constraint_damage = None
                self.osm = None
                self.complete_maze()
            return
        if isinstance(self.maze, TetrisMaze):
            was_building = bool(self.maze.locked)
            self.maze.update(now)
            if was_building and not self.maze.locked and self.player.position == self.maze.exit:
                play_go_sound(self.assets)
                self.complete_maze()
                return
        if self.demanding_exit is not None and self.demanding_exit.pressed is not None:
            rules = self.player.rules
            elapsed = self.demanding_exit.countdown_elapsed(rules, now)
            rules.update(now, countdown_seconds=elapsed)
            if not rules.is_over:
                self.demanding_exit.finish_if_ready(self, now)
            return
        if self.bomber is not None:
            self.player.rules.last_update = now  # 폭탄 판정 중에는 타이머를 멈춘다.
        self.player.update(now)
        if self.bomber is not None and self.player.is_playing and now >= self.bomber.deadline:
            self.resolve_bomber(now)

    def resolve_bomber(self, now):
        if self.bomber.in_blast(self.player.position):
            self.framework.constraint_damage = None  # 무적으로 피해를 막아도 폭탄 회피에는 실패했다.
            self.player.rules.health -= 1
            self.player.update(now)
            if not self.player.is_playing:
                return
        else:
            play_go_sound(self.assets)
        self.complete_maze()

    def game_over_pose(self):
        frame, x, y, size, flip = self.player.sprite_pose(self.maze, self.now)
        return self.assets.character_sheet, 4, 4, (0, frame), x, y, size, self.player.rotation, flip

    def draw(self):
        if self.osm is not None:
            self.osm.draw()
            return
        sheet, font = self.assets.maze_sheet, self.assets.font
        # 봄버맨은 폭발 판정으로 완료하므로 도착점도 일반 통로로 그린다.
        self.maze.draw(sheet, font, self.now, show_exit=self.bomber is None and not self.darkness)
        if self.bomber is not None and self.player.is_playing:
            self.bomber.draw(self.maze, self.assets, self.now)
        # 게임오버 캐릭터는 공용 결과 연출에서 한 번만 그린다.
        if not self.is_game_over:
            self.player.draw(self.assets.character_sheet, self.maze, self.now)
        if self.darkness:
            draw_darkness(*self.maze.center(self.player.position), self.maze.cell_size * 1.5)
            draw_exit_hint(sheet, self.maze, self.player.position)
        framework = getattr(self, 'framework', None)
        paused = (self.bomber is not None or self.is_game_over
                  or getattr(framework, 'timer_paused', False) is True)
        draw_hud(self.assets, self.player.rules, self.now, self.completed, timer_paused=paused)
        if not self.is_game_over and self.demanding_exit is not None:
            self.demanding_exit.draw(self)
