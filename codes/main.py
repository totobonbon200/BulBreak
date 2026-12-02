# 여기에다 게임 메인루프 만들고 BulBreak.py에는 canvas.open, close의 기능만을 사용하고 나머지는 클래스, 함수의 구성으로만 작성
"""게임 자원과 메인 루프."""
# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
from pathlib import Path
# 이걸로 상태머신 표현할 것: from transitions import *
from pico2d import * # pico2d는 이걸로 불러올 것
from pico2d import pico2d
from sdl2 import SDL_GetWindowFlags, SDL_SetWindowFullscreen, SDL_WINDOW_FULLSCREEN, SDL_WINDOW_FULLSCREEN_DESKTOP
from sdl2 import (SDL_SetHint, SDL_HINT_RENDER_SCALE_QUALITY,
                  SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND)
from sdl2.sdlmixer import Mix_HaltChannel
from sdl2.sdlmixer import Mix_Pause, Mix_PauseMusic, Mix_Resume, Mix_ResumeMusic

from codes.maze_gamemode import MazeMode
from codes.battle import BattleMode
from codes.cat_constraint import CatEffect
from codes.cat_video import LoopingVideo
from codes.clap_sound import load_clap, load_explosion, load_glass_break, load_page_turn
from codes.clap_sound import load_optional_audio, load_osm_music
from codes.game_framework import GameFramework
from codes.menu_modes import create_menus
from codes.osm_mode import OsmMode
from codes.tutorial_mode import TutorialMode


class Assets:
    def __init__(self):
        SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, b'linear')
        SDL_SetRenderDrawBlendMode(draw_rectangle.__globals__['renderer'], SDL_BLENDMODE_BLEND)
        # 시범과 정확한 입력이 같은 박수 효과음을 공유한다.
        self.clap_sound = load_clap()
        self.go_sound = load_glass_break()
        if self.go_sound is not None:
            clap_volume = self.clap_sound.get_volume() if self.clap_sound is not None else 128
            self.go_sound.set_volume(round(clap_volume * .85))
        root = Path(__file__).resolve().parents[1]
        # 새 효과음은 플레이 이벤트에 맞춰 필요한 클립만 재생한다.
        audio = root / 'resources/audio'
        self.audio_effects = {
            'glass': load_optional_audio(audio / 'Smash/glass_shatter.wav', 48) or self.go_sound,
            'concrete': load_optional_audio(audio / 'Smash/concrete_break.wav', 55),
            'ready': load_optional_audio(audio / 'EDM/ready.wav', 60),
            'switch': load_optional_audio(audio / 'Transition/transition_switch.wav', 40),
            'arcade': load_optional_audio(audio / 'Transition/transition_arcade_B.wav', 42),
        }
        # 새 버전을 우선 사용하고 없으면 기존 루프를 사용한다.
        self.play_music = (load_optional_audio(audio / 'EDM/BulBreak_loop_v2.wav', 27, load_music)
                           or load_optional_audio(audio / 'EDM/bulbreak_loop.wav', 27, load_music))
        self.menu_music = load_optional_audio(audio / 'peaceful_moment.wav', 27, load_music)
        # 휴식 그림은 제공된 PNG가 있을 때 불러온다.
        self.rest_images = {}
        for name in ('character_rest', 'character_broken', 'punch'):
            path = root / 'resources' / f'{name}.png'
            if path.is_file():
                self.rest_images[name] = load_image(str(path))
        # 금쪽이 출구에서 몸체와 손을 같은 시트에서 읽는다.
        gumjjok = root / 'resources/maze_gumjjok.png'
        self.maze_gumjjok = load_image(str(gumjjok)) if gumjjok.is_file() else None
        self.explosion_sound = load_explosion()
        # 디버그에서 사용할 기본 OSM 음악을 준비한다.
        self.osm_music = load_osm_music(OsmMode.TICK, OsmMode.TICKS)
        self.page_turn_sound = load_page_turn()  # 폭발 제약의 타격음은 한 번만 로드한다.
        # 사용자 제공 PNG가 있는 경우에만 읽고, 없는 경우 효과 시트를 사용한다.
        self.explosion_images = {}
        for name in ('explode', 'exploded', 'notexploded'):
            path = root / 'resources' / f'{name}.png'
            if path.is_file():
                self.explosion_images[name] = load_image(str(path))
        self.main_image = load_image(str(root / 'resources/Main.png'))  # 시작 화면 로고
        self.menu_image = load_image(str(root / 'resources/Menu.png'))  # 시작·게임 공용 패널
        self.maze_sheet = load_image(str(root / 'resources/maze_800x400.png'))
        self.character_sheet = load_image(str(root / 'resources/character_600x600.png'))
        self.character_attack_sheet = load_image(str(root / 'resources/character_attacks_800x400.png'))
        self.effect_sheet = load_image(str(root / 'resources/effect_800x400.png'))
        self.yellow_arrow_sheet = load_image(str(root / 'resources/effect_arrows_yellow.png'))
        self.yellow_arrow_sheet.opacify(0.85)  # 전투의 플레이어 안내 화살표만 반투명하게 그린다.
        self.effect_attack_sheet = load_image(str(root / 'resources/effect_attack_800x200.png'))
        self.enemy_sheet = load_image(str(root / 'resources/enemy_animation_600x600.png'))
        self.result_sheet = load_image(str(root / 'resources/result_800x400.png'))
        font_path = root / 'resources/esamanru-Medium.ttf'
        if not font_path.is_file():
            raise FileNotFoundError('README.md의 실행 글꼴 안내에 따라 이사만루체를 설치하세요.')
        self.font = load_font(str(font_path), 15)
        self.notice_font = load_font(str(font_path), 24)
        self.timeout_font = load_font(str(font_path), 38)
        # 미로와 전투가 같은 고양이 자원과 캔버스 경계를 사용한다.
        video_path = root / 'resources/shadow_boxing_cat'
        backdrop = (LoopingVideo(video_path) if video_path.is_file()
                    else load_image(str(root / 'resources/manja-vitolic-gKXKBY-C-Dk-unsplash.jpg')))
        self.cat_effect = CatEffect(
            backdrop,
            load_image(str(root / 'resources/cat_yawn.png')),
            get_canvas_width(), get_canvas_height())


def main():
    assets = Assets()
    modes = create_menus(assets.font, assets.main_image, assets.menu_image,
                         start_font=assets.notice_font)
    modes['maze_mode'] = MazeMode(assets)
    modes['osm_mode'] = OsmMode(assets)  # 디버그 메뉴에서 진입한다.
    modes['battle_mode'] = BattleMode(assets)
    modes['tutorial_mode'] = TutorialMode(assets, Path(__file__).resolve().parents[1] / '.tutorial-complete')
    framework = GameFramework(modes, cat_effect=assets.cat_effect)
    # 입력 시각과 프레임 갱신 시각에서 같은 일시정지 시간을 제외한다.
    modes['maze_mode'].clock = modes['battle_mode'].clock = framework.clock
    for mode in modes.values():
        mode.framework = framework
    music = getattr(assets, 'play_music', None)
    playing_music = None
    was_rest_silent = False
    while framework.running:
        framework.update(get_time())
        events = get_events()
        # 메뉴 이동으로 모드 입력이 중단되기 전에 Enter를 공통 처리한다.
        for event in events:
            if event.type == SDL_KEYDOWN and event.key in (SDLK_RETURN, SDLK_KP_ENTER):
                fullscreen = SDL_GetWindowFlags(pico2d.window) & SDL_WINDOW_FULLSCREEN
                SDL_SetWindowFullscreen(pico2d.window, 0 if fullscreen else SDL_WINDOW_FULLSCREEN_DESKTOP)
        for event in events:
            if event.type == SDL_QUIT:
                framework.change_mode('quit_mode')
                break
            previous = framework.current_mode
            was_paused = framework.paused_at is not None
            framework.handle_event(event)
            # 일시정지 메뉴를 열거나 닫은 입력 묶음은 플레이에 넘기지 않는다.
            if (framework.paused_at is not None) != was_paused:
                (Mix_ResumeMusic if was_paused else Mix_PauseMusic)()
                channel_action = Mix_Resume if framework.current_mode == previous else Mix_HaltChannel
                (channel_action if was_paused else Mix_Pause)(-1)
                break
            if framework.current_mode != previous:
                break
        # 리듬 전투와 OSM에는 각자의 박자 소리만 들리게 한다.
        mode = modes.get(framework.current_mode)
        # 휴식에 들어갈 때는 제약 안내가 뜨는 순간부터 무음으로 전환한다.
        rest_silent = (framework.rest_until is not None or
                       (framework.notice.pending is not None and framework.notice.selected == 'rest'))
        if rest_silent and not was_rest_silent:
            Mix_HaltChannel(-1)  # 이전 제약에서 시작한 효과음도 정지한다.
        was_rest_silent = rest_silent
        play_music = (not rest_silent and framework.running and framework.current_mode in framework.TIMED_MODES
                      and not framework.game_over_active and getattr(mode, 'rhythm', None) is None)
        # 메뉴와 게임오버에서 같은 곡을 이어서 재생한다.
        menu_music = framework.current_mode in ('start_mode', 'guide_mode', 'instrument_mode', 'result_mode')
        if framework.running and not rest_silent and (menu_music or framework.game_over_active):
            next_music = getattr(assets, 'menu_music', None)
        else:
            next_music = music if play_music else None
        if next_music is not playing_music:
            (next_music.repeat_play if next_music is not None else playing_music.stop)()
            playing_music = next_music
        if not framework.running:
            break
        clear_canvas()
        draw_rectangle(0, 0, 799, 599, 0, 0, 0, 255, filled=True)
        framework.draw()
        # 플레이 프레임 위에 살짝 어두운 배경과 선택지를 올린다.
        if framework.paused_at is not None:
            draw_rectangle(0, 0, 799, 599, 0, 0, 0, 105, filled=True)
            framework.pause_menu.draw()
        update_canvas()
        delay(0.01)
