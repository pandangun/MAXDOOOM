from __future__ import annotations

import math
import random
from array import array
from pathlib import Path

import pygame


class _NullSound:
    def play(self) -> None:
        return None

    def set_volume(self, _volume: float) -> None:
        return None


class SoundBank:
    def __init__(
        self,
        sounds: dict[str, list[pygame.mixer.Sound] | _NullSound],
        music_tracks: list[Path] | None = None,
    ) -> None:
        self.sounds = sounds
        self.music_tracks = music_tracks or []
        self.current_music: Path | None = None
        self.sfx_enabled = True
        self.music_enabled = True
        self.sfx_volume = 1.0
        self.music_volume = 0.25

    def play(self, name: str, volume: float = 1.0) -> None:
        if not self.sfx_enabled:
            return
        sound_list = self.sounds.get(name)
        if not sound_list:
            return
        if isinstance(sound_list, _NullSound):
            sound_list.play()
            return
        sound = random.choice(sound_list)
        try:
            sound.set_volume(max(0.0, min(1.0, volume * self.sfx_volume)))
        except pygame.error:
            pass
        sound.play()

    def play_music_random(self) -> None:
        if not self.music_enabled:
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
            return
        if not self.music_tracks:
            return
        choices = [t for t in self.music_tracks if t != self.current_music]
        track = random.choice(choices or self.music_tracks)
        self.current_music = track
        try:
            pygame.mixer.music.load(str(track))
            pygame.mixer.music.set_volume(self.music_volume)
            pygame.mixer.music.play(-1)
        except pygame.error:
            return

    def set_music_enabled(self, enabled: bool) -> None:
        self.music_enabled = enabled
        try:
            if not enabled:
                pygame.mixer.music.stop()
            elif self.music_tracks:
                if self.current_music is not None:
                    pygame.mixer.music.load(str(self.current_music))
                    pygame.mixer.music.set_volume(self.music_volume)
                    pygame.mixer.music.play(-1)
                else:
                    self.play_music_random()
        except pygame.error:
            return

    def set_sfx_enabled(self, enabled: bool) -> None:
        self.sfx_enabled = enabled

    def set_music_volume(self, volume: float) -> None:
        self.music_volume = max(0.0, min(1.0, volume))
        try:
            pygame.mixer.music.set_volume(self.music_volume)
        except pygame.error:
            return

    def set_sfx_volume(self, volume: float) -> None:
        self.sfx_volume = max(0.0, min(1.0, volume))


def init_sounds() -> SoundBank:
    sounds: dict[str, list[pygame.mixer.Sound] | _NullSound] = {
        "pistol": _NullSound(),
        "shotgun": _NullSound(),
        "machinegun": _NullSound(),
        "plasma": _NullSound(),
        "pickup": _NullSound(),
        "pickup_armor": _NullSound(),
        "pickup_medkit": _NullSound(),
        "hurt": _NullSound(),
        "hit_flesh": _NullSound(),
        "demon_die": _NullSound(),
        "fireball": _NullSound(),
        "imp_attack": _NullSound(),
        "trooper_attack": _NullSound(),
        "trooper_die": _NullSound(),
        "spider_attack": _NullSound(),
        "spider_die": _NullSound(),
        "octo_attack": _NullSound(),
        "octo_die": _NullSound(),
        "step": _NullSound(),
        "bullet_time_on": _NullSound(),
        "bullet_time_off": _NullSound(),
    }

    try:
        pygame.mixer.init(frequency=22050, size=-16, channels=1)
        pygame.mixer.set_num_channels(16)
    except pygame.error:
        return SoundBank(sounds)

    music_tracks = _find_music_tracks()

    sounds["pistol"] = [_pistol(), _pistol(0.96), _pistol(1.04)]
    sounds["shotgun"] = [_shotgun(), _shotgun(0.92), _shotgun(1.08)]
    sounds["machinegun"] = [_machinegun(), _machinegun(0.97), _machinegun(1.03)]
    sounds["plasma"] = [_plasma(), _plasma(0.95), _plasma(1.05)]
    sounds["pickup"] = [_pickup(880), _pickup(920)]
    sounds["pickup_armor"] = [_pickup(520), _pickup(560)]
    sounds["pickup_medkit"] = [_pickup(760), _pickup(820)]
    sounds["hurt"] = [_growl(160, 0.18, 0.5)]
    sounds["hit_flesh"] = [_flesh(0.09), _flesh(0.11)]
    sounds["demon_die"] = [_growl(110, 0.32, 0.6)]
    sounds["fireball"] = [_fireball(), _fireball(0.95)]
    sounds["imp_attack"] = [_growl(140, 0.12, 0.45), _growl(170, 0.1, 0.4)]
    sounds["trooper_attack"] = [_trooper_bark(0.12, 0.55), _trooper_bark(0.1, 0.5)]
    sounds["trooper_die"] = [_trooper_bark(0.24, 0.7)]
    sounds["spider_attack"] = [_spider_chitter(0.12, 0.5), _spider_chitter(0.1, 0.45)]
    sounds["spider_die"] = [_spider_chitter(0.22, 0.7)]
    sounds["octo_attack"] = [_octo_roar(0.28, 0.75), _octo_roar(0.24, 0.68)]
    sounds["octo_die"] = [_octo_roar(0.42, 0.85)]
    sounds["step"] = [_step(0.24), _step(0.28), _step(0.3)]
    sounds["bullet_time_on"] = [_bullet_time_on(), _bullet_time_on(0.94)]
    sounds["bullet_time_off"] = [_bullet_time_off(), _bullet_time_off(1.06)]

    bank = SoundBank(sounds, music_tracks)
    bank.play_music_random()
    return bank


def _make_sound(
    duration: float,
    volume: float,
    fn,
    crush_bits: int = 10,
    rate_div: int = 1,
) -> pygame.mixer.Sound:
    sample_rate = pygame.mixer.get_init()[0]
    n_samples = int(sample_rate * duration)
    data = array("h")
    amp = int(32767 * max(0.0, min(1.0, volume)))
    crush_levels = max(2, 2 ** crush_bits - 1)
    last_value = 0.0

    for i in range(n_samples):
        t = i / sample_rate
        if i % max(1, rate_div) == 0:
            value = fn(t, i, n_samples)
            value = round(value * crush_levels) / crush_levels
            if value > 1.0:
                value = 1.0
            elif value < -1.0:
                value = -1.0
            last_value = value
        data.append(int(last_value * amp))

    return pygame.mixer.Sound(buffer=data.tobytes())


def _pistol(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        drop = max(0.0, 1.0 - t * 8.0)
        click = math.sin(2 * math.pi * (1800 * pitch) * t) * 0.5
        thump = math.sin(2 * math.pi * 120 * t) * 0.35 * drop
        noise = random.uniform(-1.0, 1.0) * 0.55
        return (click + thump + noise) * env

    return _make_sound(0.09, 0.65, fn, crush_bits=9, rate_div=2)


def _shotgun(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = (1.0 - i / n) ** 0.5
        boom = math.sin(2 * math.pi * 90 * pitch * t) * 0.7
        mid = math.sin(2 * math.pi * 220 * pitch * t) * 0.3
        noise = random.uniform(-1.0, 1.0) * 0.9
        return (boom + mid + noise * 0.8) * env

    return _make_sound(0.16, 0.8, fn, crush_bits=8, rate_div=2)


def _machinegun(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        snap = math.sin(2 * math.pi * 1650 * pitch * t) * 0.42
        bark = math.sin(2 * math.pi * 210 * pitch * t) * 0.28
        chatter = math.sin(2 * math.pi * (420 * pitch + 180 * t) * t) * 0.14
        noise = random.uniform(-1.0, 1.0) * 0.42
        return (snap + bark + chatter + noise) * env

    return _make_sound(0.07, 0.58, fn, crush_bits=9, rate_div=2)


def _pickup(freq: int) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        a = math.sin(2 * math.pi * (freq + 240 * t) * t)
        b = math.sin(2 * math.pi * (freq * 1.5 + 120 * t) * t) * 0.5
        return (a + b) * 0.7 * env

    return _make_sound(0.08, 0.5, fn, crush_bits=10, rate_div=1)


def _growl(freq: int, duration: float, volume: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        wobble = math.sin(2 * math.pi * 6 * t) * 0.2
        tone = math.sin(2 * math.pi * (freq * (1 + wobble)) * t)
        sub = math.sin(2 * math.pi * (freq * 0.5) * t) * 0.4
        noise = random.uniform(-0.5, 0.5)
        return (tone * 0.6 + sub * 0.4 + noise * 0.3) * env

    return _make_sound(duration, volume, fn, crush_bits=9, rate_div=2)


def _flesh(duration: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        noise = random.uniform(-1.0, 1.0) * 0.5
        thud = math.sin(2 * math.pi * 180 * t) * 0.6
        pop = math.sin(2 * math.pi * 420 * t) * 0.2
        return (noise * 0.35 + thud + pop) * env

    return _make_sound(duration, 0.6, fn, crush_bits=9, rate_div=2)


def _fireball(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        vibrato = math.sin(2 * math.pi * 8 * t) * 0.1
        whoosh = math.sin(2 * math.pi * (200 * pitch * (1 + vibrato) + 360 * t) * t) * 0.6
        noise = random.uniform(-0.8, 0.8) * 0.35
        return (whoosh + noise) * env

    return _make_sound(0.2, 0.6, fn, crush_bits=9, rate_div=2)


def _plasma(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        wobble = math.sin(2 * math.pi * 12 * t) * 0.15
        tone = math.sin(2 * math.pi * (260 * pitch * (1 + wobble)) * t)
        shimmer = math.sin(2 * math.pi * (520 * pitch * t)) * 0.4
        noise = random.uniform(-0.6, 0.6) * 0.2
        return (tone * 0.6 + shimmer * 0.4 + noise) * env

    return _make_sound(0.18, 0.7, fn, crush_bits=8, rate_div=2)


def _step(duration: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        thud = math.sin(2 * math.pi * 85 * t) * 0.7
        grit = random.uniform(-0.4, 0.4) * 0.3
        return (thud + grit) * env

    return _make_sound(duration, 0.35, fn, crush_bits=9, rate_div=3)


def _trooper_bark(duration: float, volume: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        formant = math.sin(2 * math.pi * 280 * t) * 0.6
        throat = math.sin(2 * math.pi * 120 * t) * 0.4
        noise = random.uniform(-0.4, 0.4) * 0.3
        return (formant + throat + noise) * env

    return _make_sound(duration, volume, fn, crush_bits=9, rate_div=2)


def _spider_chitter(duration: float, volume: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        click = math.sin(2 * math.pi * 900 * t) * 0.5
        rasp = math.sin(2 * math.pi * 240 * t) * 0.3
        noise = random.uniform(-0.6, 0.6) * 0.4
        return (click + rasp + noise) * env

    return _make_sound(duration, volume, fn, crush_bits=8, rate_div=2)


def _octo_roar(duration: float, volume: float) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = 1.0 - i / n
        throat = math.sin(2 * math.pi * (88 + 20 * math.sin(t * 11.0)) * t) * 0.55
        shriek = math.sin(2 * math.pi * (310 + 90 * t) * t) * 0.28
        bubble = math.sin(2 * math.pi * 42 * t) * 0.22
        noise = random.uniform(-0.7, 0.7) * 0.35
        return (throat + shriek + bubble + noise) * env

    return _make_sound(duration, volume, fn, crush_bits=8, rate_div=2)


def _bullet_time_on(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = (1.0 - i / n) ** 0.7
        rise = 180 + 820 * t * pitch
        sweep = math.sin(2 * math.pi * rise * t) * 0.45
        under = math.sin(2 * math.pi * 90 * pitch * t) * 0.18
        shimmer = math.sin(2 * math.pi * 1220 * pitch * t) * 0.08
        noise = random.uniform(-0.25, 0.25) * 0.12
        return (sweep + under + shimmer + noise) * env

    return _make_sound(0.22, 0.42, fn, crush_bits=9, rate_div=2)


def _bullet_time_off(pitch: float = 1.0) -> pygame.mixer.Sound:
    def fn(t: float, i: int, n: int) -> float:
        env = (1.0 - i / n) ** 1.2
        fall = 780 - 620 * t * pitch
        sweep = math.sin(2 * math.pi * max(80.0, fall) * t) * 0.4
        thump = math.sin(2 * math.pi * 105 * pitch * t) * 0.22
        noise = random.uniform(-0.2, 0.2) * 0.08
        return (sweep + thump + noise) * env

    return _make_sound(0.18, 0.34, fn, crush_bits=9, rate_div=2)


def _try_play_music() -> None:
    return


def _find_music_tracks() -> list[Path]:
    music_dir = Path(__file__).resolve().parent.parent / "assets" / "music"
    if not music_dir.exists():
        return []
    dark_tracks = sorted(music_dir.glob("chip_dark*.wav"))
    if dark_tracks:
        return dark_tracks
    return sorted(music_dir.glob("chip_*.wav"))
