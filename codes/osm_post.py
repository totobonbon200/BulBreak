# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""우편마차 음원 구간과 사용자 채보를 읽는다."""
from pico2d import SDLK_LEFT, SDLK_DOWN, SDLK_UP, SDLK_RIGHT, load_music
from sdl2.sdlmixer import Mix_FadeInMusicPos

START = 4.0
DURATION = 103.0
KEYS = dict(zip('LDUR', (SDLK_LEFT, SDLK_DOWN, SDLK_UP, SDLK_RIGHT)))


def read_chart(path):
    lines = path.read_text(encoding='utf-8-sig').splitlines()
    rows = (line.split() for line in lines if line.strip() and not line.lstrip().startswith('#'))
    notes = tuple((int(ms) / 1000 - START, tuple(KEYS[key] for key in keys.split('+')))
                  for ms, keys in rows)
    if not notes or not 0 <= notes[0][0] <= notes[-1][0] < DURATION:
        raise ValueError('우편마차 채보 시각이 재생 구간을 벗어났습니다.')
    return notes  # 영상 시각을 재생 구간 시작 기준으로 돌려준다.


def load_post(directory):
    chart, audio = directory / '우편마차 4방향키 채보.txt', directory / '우편마차.mp3'
    if chart.is_file() and audio.is_file():
        try:
            return read_chart(chart), load_music(str(audio))
        except (OSError, ValueError, KeyError):
            return None  # 제공 파일이나 오디오가 없으면 기본 OSM을 사용한다.


def play_post(music, elapsed):
    # 프레임이 늦게 도착해도 음악과 채보를 같은 시각에서 시작한다.
    return Mix_FadeInMusicPos(music.music, 0, 0, START + elapsed) == 0
