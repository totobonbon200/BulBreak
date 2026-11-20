# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""우편마차 음원 구간과 사용자 채보를 읽는다."""
from pico2d import SDLK_LEFT, SDLK_DOWN, SDLK_UP, SDLK_RIGHT, load_music
from sdl2.sdlmixer import Mix_FadeInMusicPos

START = 4.0
DURATION = 103.0
KEYS = dict(zip('LDUR', (SDLK_LEFT, SDLK_DOWN, SDLK_UP, SDLK_RIGHT)))
