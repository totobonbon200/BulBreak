# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""출구 이동, 방향 확인, 오입력 피격 연출을 처리한다."""
from random import choice

from codes.animation import Animation, draw_frame
from codes.clap_sound import play_go_sound
from codes.hud import info_text


