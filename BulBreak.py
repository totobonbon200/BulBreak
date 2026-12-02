"""게임 실행 진입점."""
# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
# 이곳에 메인루프를 만들되 최대한 game_framework를 활용하여 작성할 것
# 이걸로 상태머신 표현할 것: from transitions import *
from pico2d import * # pico2d는 이걸로 불러올 것
from codes.main import main
import sys
from pico2d import pico2d
from sdl2 import SDL_AudioInit, SDL_AudioQuit
from sdl2 import SDL_RenderSetLogicalSize
from sdl2.sdlmixer import Mix_OpenAudio, MIX_DEFAULT_FORMAT, MIX_DEFAULT_CHANNELS


if __name__ == '__main__':
    open_canvas(800, 600)
    try:
        # 전체화면에서도 캔버스 좌표와 화면 비율을 유지한다.
        SDL_RenderSetLogicalSize(pico2d.renderer, get_canvas_width(), get_canvas_height())
        if sys.platform == 'win32' and not pico2d.audio_on:
            # Windows 기본 장치를 열지 못하면 DirectSound로 음원 로드를 복구한다.
            SDL_AudioQuit()
            if SDL_AudioInit(b'directsound') == 0:
                pico2d.audio_on = Mix_OpenAudio(44100, MIX_DEFAULT_FORMAT, MIX_DEFAULT_CHANNELS, 1024) == 0
        hide_lattice()
        main()
    finally:
        close_canvas()
