from __future__ import annotations

import math
import random
from dataclasses import dataclass


@dataclass
class Particle:
    x: float
    y: float
    z: float
    vx: float
    vy: float
    vz: float
    size: float
    r: float
    g: float
    b: float
    a: float
    life: float
    gravity: float
    fade: float

    def update(self, dt: float) -> None:
        self.life -= dt
        if self.life <= 0.0:
            self.a = 0.0
            return
        self.vy -= self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.z += self.vz * dt
        self.a = max(0.0, self.a - self.fade * dt)


class ParticleManager:
    def __init__(self, max_particles: int = 200) -> None:
        self.max_particles = max_particles
        self.particles: list[Particle] = []

    def update(self, dt: float) -> None:
        if not self.particles:
            return
        alive: list[Particle] = []
        for p in self.particles:
            p.update(dt)
            if p.a > 0.01 and p.life > 0.0:
                alive.append(p)
        self.particles = alive

    def _emit(self, p: Particle) -> None:
        if len(self.particles) >= self.max_particles:
            return
        self.particles.append(p)

    def emit_muzzle(self, x: float, z: float, angle: float) -> None:
        spread = 0.08
        for _ in range(4):
            a = angle + random.uniform(-spread, spread)
            speed = random.uniform(2.2, 3.2)
            vx = math.cos(a) * speed
            vz = math.sin(a) * speed
            self._emit(
                Particle(
                    x=x,
                    y=0.6,
                    z=z,
                    vx=vx,
                    vy=random.uniform(0.8, 1.6),
                    vz=vz,
                    size=random.uniform(0.06, 0.1),
                    r=1.0,
                    g=0.6,
                    b=0.2,
                    a=0.85,
                    life=0.18,
                    gravity=4.0,
                    fade=2.6,
                )
            )

    def emit_hit(self, x: float, z: float) -> None:
        self._emit(
            Particle(
                x=x,
                y=0.7,
                z=z,
                vx=0.0,
                vy=0.0,
                vz=0.0,
                size=0.14,
                r=1.0,
                g=0.2,
                b=0.2,
                a=0.7,
                life=0.12,
                gravity=0.0,
                fade=4.0,
            )
        )

    def emit_blood(self, x: float, z: float, dir_x: float, dir_z: float) -> None:
        for _ in range(8):
            speed = random.uniform(1.0, 2.2)
            vx = dir_x * speed + random.uniform(-0.6, 0.6)
            vz = dir_z * speed + random.uniform(-0.6, 0.6)
            self._emit(
                Particle(
                    x=x,
                    y=0.5,
                    z=z,
                    vx=vx,
                    vy=random.uniform(0.6, 1.4),
                    vz=vz,
                    size=random.uniform(0.05, 0.08),
                    r=0.7,
                    g=0.05,
                    b=0.05,
                    a=0.8,
                    life=0.6,
                    gravity=3.0,
                    fade=0.9,
                )
            )

    def emit_sparks(self, x: float, z: float, dir_x: float, dir_z: float) -> None:
        for _ in range(6):
            speed = random.uniform(1.8, 3.2)
            vx = dir_x * speed + random.uniform(-1.0, 1.0)
            vz = dir_z * speed + random.uniform(-1.0, 1.0)
            self._emit(
                Particle(
                    x=x,
                    y=0.6,
                    z=z,
                    vx=vx,
                    vy=random.uniform(0.8, 2.0),
                    vz=vz,
                    size=random.uniform(0.03, 0.06),
                    r=1.0,
                    g=0.8,
                    b=0.3,
                    a=0.9,
                    life=0.35,
                    gravity=6.0,
                    fade=2.4,
                )
            )

    def emit_impact(self, x: float, z: float) -> None:
        for _ in range(5):
            self._emit(
                Particle(
                    x=x,
                    y=0.2,
                    z=z,
                    vx=random.uniform(-0.6, 0.6),
                    vy=random.uniform(0.4, 1.0),
                    vz=random.uniform(-0.6, 0.6),
                    size=random.uniform(0.05, 0.08),
                    r=0.3,
                    g=0.3,
                    b=0.32,
                    a=0.5,
                    life=0.4,
                    gravity=2.0,
                    fade=1.4,
                )
            )

    def emit_pickup(self, x: float, z: float, color: tuple[float, float, float]) -> None:
        r, g, b = color
        for i in range(8):
            angle = i / 8.0 * math.tau
            vx = math.cos(angle) * 0.8
            vz = math.sin(angle) * 0.8
            self._emit(
                Particle(
                    x=x,
                    y=0.2,
                    z=z,
                    vx=vx,
                    vy=random.uniform(0.6, 1.2),
                    vz=vz,
                    size=0.06,
                    r=r,
                    g=g,
                    b=b,
                    a=0.7,
                    life=0.5,
                    gravity=2.0,
                    fade=1.2,
                )
            )
