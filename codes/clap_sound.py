# 작업 전 ppt/AI_Planner.md와 ppt/Code_Plans.md를 확인한다.
"""외부 음원 없이 리듬 전투의 짧은 효과음을 만든다."""
from array import array
import math
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import wave
from pico2d import load_wav

EXPLOSION_SECONDS = .23  # 폭발음 합성과 결과 전환에 같은 길이를 사용한다.

def play_effect(assets, name):
    sound = getattr(assets, 'audio_effects', {}).get(name)
    if sound is not None:
        sound.play()


def play_go_sound(assets):
    # 오디오를 사용할 수 없을 때는 게임 진행만 유지한다.
    sound = getattr(assets, 'go_sound', None)
    if sound is not None:
        sound.play()


def load_optional_audio(path, volume, loader=load_wav):
    # 추가 음원이 없거나 오디오를 열 수 없어도 게임은 계속 진행한다.
    try:
        sound = loader(str(path)) if path.is_file() else None
    except IOError:
        return None
    if sound is not None:
        sound.set_volume(volume)
    return sound

def load_clap():
    # rhythm_hell의 세 번 겹친 잡음과 짧은 감쇠를 PCM으로 만든다.
    rate = 44100
    samples = array('h')
    noise = random.Random(0)
    previous = 0.0
    for index in range(round(rate * .115)):
        elapsed = index / rate
        envelope = .17 * math.exp(-elapsed * 45)
        for offset, strength in ((0, .53), (.009, .36), (.018, .4)):
            if elapsed >= offset:
                envelope += strength * math.exp(-(elapsed - offset) * 230)
        white = noise.uniform(-1, 1)
        value = (white - previous * .7) * envelope * .65
        samples.append(round(max(-1, min(1, value)) * 32767))
        previous = white
    return load_pcm(samples, rate)


def load_glass_break():
    rate = 44100
    noise = random.Random(47)
    samples = array('h', (round(32767 * glass_sample(index / rate, noise.uniform(-1, 1)))
                          for index in range(round(rate * .15))))
    return load_pcm(samples, rate)


def glass_sample(elapsed, noise):
    # 짧은 파열 뒤에 서로 다른 높은 음이 빠르게 감쇠한다.
    strike = noise * .26 * math.exp(-elapsed * 92)
    partials = ((1730, .14, 28), (2860, .09, 38), (4370, .06, 53))
    ringing = sum(gain * math.sin(math.tau * freq * elapsed) * math.exp(-decay * elapsed)
                  for freq, gain, decay in partials)
    return strike + ringing


def load_explosion():
    # 저음과 짧은 잡음을 섞어 결과 판정용 폭발음을 만든다.
    rate, noise = 44100, random.Random(23)
    samples = array('h')
    for index in range(round(rate * EXPLOSION_SECONDS)):
        t = index / rate
        signal = .55 * math.sin(math.tau * (105 - 135 * t) * t) + .35 * noise.uniform(-1, 1)
        samples.append(round(32767 * signal * math.exp(-24 * t)))
    return load_pcm(samples, rate)


def load_page_turn():
    # 90ms 동안 부풀었다 잦아드는 작은 잡음으로 종이의 바스락거림을 낸다.
    rate, noise = 44100, random.Random(113)
    length = round(rate * .09)
    samples = array('h', (round(4800 * noise.uniform(-1, 1) * math.sin(math.pi * index / length) ** 2)
                          for index in range(length)))
    return load_pcm(samples, rate)


def load_osm_music(tick, note_ticks):
    rate, melody = 24000, (220, 262, 330, 294, 349, 330, 262, 196)
    samples, count = array('h'), round(rate * tick)
    for step in range(note_ticks[-1] + 1):
        frequency, gain = melody[step % len(melody)], 5600 if step in note_ticks else 2900  # 노트 박에 강세
        samples.extend(round(gain * math.sin(math.tau * frequency * i / rate) * (1 - i / count) ** 2)
                       for i in range(count))
    return load_pcm(samples, rate)


def load_pcm(samples, rate):
    # 로드 후 PCM은 믹서가 보관하므로 임시 파일은 바로 정리한다.
    with TemporaryDirectory(prefix='bulbreak-sound-') as directory:
        path = Path(directory) / 'effect.wav'
        with wave.open(str(path), 'wb') as output:
            output.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            output.writeframes(samples.tobytes())
        try:
            return load_wav(str(path))
        except IOError:
            return None
