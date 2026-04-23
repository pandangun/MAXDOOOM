"""OpenGL 3.3 Core Profile renderer with GLSL shaders."""
from __future__ import annotations

import ctypes
import math
import time
from pathlib import Path
from typing import Iterable

import numpy as np
import pygame
from OpenGL.GL import (
    GL_ARRAY_BUFFER,
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_COMPILE_STATUS,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_DYNAMIC_DRAW,
    GL_FALSE,
    GL_FLOAT,
    GL_FRAGMENT_SHADER,
    GL_LINK_STATUS,
    GL_LINEAR,
    GL_LINEAR_MIPMAP_LINEAR,
    GL_NEAREST,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_RGBA,
    GL_REPEAT,
    GL_CLAMP_TO_EDGE,
    GL_SRC_ALPHA,
    GL_STATIC_DRAW,
    GL_COLOR_ATTACHMENT0,
    GL_DEPTH_ATTACHMENT,
    GL_DEPTH_COMPONENT24,
    GL_FRAMEBUFFER_COMPLETE,
    GL_FRAMEBUFFER,
    GL_RENDERBUFFER,
    GL_TEXTURE0,
    GL_TEXTURE1,
    GL_TEXTURE2,
    GL_TEXTURE_2D,
    GL_TEXTURE_MAG_FILTER,
    GL_TEXTURE_MIN_FILTER,
    GL_TEXTURE_WRAP_S,
    GL_TEXTURE_WRAP_T,
    GL_TRIANGLES,
    GL_TRUE,
    GL_UNSIGNED_BYTE,
    GL_VERTEX_SHADER,
    glActiveTexture,
    glAttachShader,
    glBindBuffer,
    glBindTexture,
    glBindVertexArray,
    glBlendFunc,
    glBufferData,
    glClear,
    glClearColor,
    glCompileShader,
    glCreateProgram,
    glCreateShader,
    glDeleteBuffers,
    glDeleteProgram,
    glDeleteShader,
    glDeleteTextures,
    glDeleteVertexArrays,
    glDisable,
    glDrawArrays,
    glEnable,
    glEnableVertexAttribArray,
    glGenBuffers,
    glGenTextures,
    glGenVertexArrays,
    glGetProgramInfoLog,
    glGetProgramiv,
    glGetShaderInfoLog,
    glGetShaderiv,
    glGetUniformLocation,
    glLinkProgram,
    glShaderSource,
    glBindFramebuffer,
    glBindRenderbuffer,
    glDeleteFramebuffers,
    glDeleteRenderbuffers,
    glFramebufferRenderbuffer,
    glFramebufferTexture2D,
    glGenFramebuffers,
    glGenRenderbuffers,
    glCheckFramebufferStatus,
    glGenerateMipmap,
    glRenderbufferStorage,
    glTexImage2D,
    glTexParameteri,
    glTexSubImage2D,
    glUniform1f,
    glUniform1fv,
    glUniform1i,
    glUniform2f,
    glUniform3f,
    glUniform3fv,
    glUniformMatrix4fv,
    glUseProgram,
    glVertexAttribPointer,
    glViewport,
)

from .settings import (
    AMBIENT_COLOR,
    AMBIENT_STRENGTH,
    BLOOM_ENABLED,
    BLOOM_STRENGTH,
    COLOR_GRADING,
    CONTRAST_BOOST,
    DAMAGE_FLASH_STRENGTH,
    EMISSIVE_STRENGTH,
    FLOOR_LIGHT_MULTIPLIER,
    FOG_COLOR,
    FOG_ENABLED,
    FOG_FAR,
    FOG_NEAR,
    FOV,
    LIGHT_INTENSITY,
    LIGHT_RADIUS,
    LIGHT_SOURCES_ENABLED,
    SHADOW_BLOB_ENABLED,
    SHADOW_MAPS_ENABLED,
    USE_SPIDER_MESH,
    VIGNETTE_ENABLED,
    VIGNETTE_STRENGTH,
    WALL_LIGHT_MULTIPLIER,
)
from .sprites import Sprite

# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

_MAX_LIGHTS = 48
_NUM_SHADOW_RAYS = 256       # angular resolution of each per-light shadow disc
_SHADOW_MAX_DIST = 20.0      # must match MAX_DEPTH / light radius upper bound

_THEME_PRESETS: dict[str, dict[str, float | tuple[float, float, float]]] = {
    "techbase": {
        "ambient": 0.34,
        "ambient_color": (0.18, 0.20, 0.22),
        "color_grade": (0.90, 0.96, 1.00),
        "contrast": 1.03,
        "wall_mult": 0.98,
        "floor_mult": 0.86,
        "fog_color": (0.08, 0.10, 0.12),
        "fog_near": 9.0,
        "fog_far": 43.0,
        "fog_height_start": 0.08,
        "fog_height_end": 1.35,
    },
    "hell": {
        "ambient": 0.36,
        "ambient_color": (0.23, 0.11, 0.10),
        "color_grade": (1.00, 0.82, 0.78),
        "contrast": 1.06,
        "wall_mult": 1.00,
        "floor_mult": 0.82,
        "fog_color": (0.12, 0.05, 0.04),
        "fog_near": 7.0,
        "fog_far": 34.0,
        "fog_height_start": 0.02,
        "fog_height_end": 1.10,
    },
    "sewer": {
        "ambient": 0.32,
        "ambient_color": (0.12, 0.18, 0.14),
        "color_grade": (0.86, 0.98, 0.88),
        "contrast": 1.02,
        "wall_mult": 0.96,
        "floor_mult": 0.88,
        "fog_color": (0.06, 0.10, 0.08),
        "fog_near": 6.0,
        "fog_far": 28.0,
        "fog_height_start": 0.00,
        "fog_height_end": 0.95,
    },
    "industrial": {
        "ambient": 0.33,
        "ambient_color": (0.20, 0.18, 0.15),
        "color_grade": (0.94, 0.92, 0.84),
        "contrast": 1.04,
        "wall_mult": 0.98,
        "floor_mult": 0.86,
        "fog_color": (0.11, 0.09, 0.07),
        "fog_near": 8.0,
        "fog_far": 37.0,
        "fog_height_start": 0.05,
        "fog_height_end": 1.22,
    },
    "lab": {
        "ambient": 0.35,
        "ambient_color": (0.17, 0.20, 0.21),
        "color_grade": (0.90, 0.98, 0.97),
        "contrast": 1.03,
        "wall_mult": 0.98,
        "floor_mult": 0.88,
        "fog_color": (0.09, 0.11, 0.12),
        "fog_near": 9.5,
        "fog_far": 45.0,
        "fog_height_start": 0.08,
        "fog_height_end": 1.30,
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# GLSL shader sources
# ─────────────────────────────────────────────────────────────────────────────

_WORLD_VERT = """
#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec2 a_uv;
layout(location = 2) in float a_surface;
layout(location = 3) in float a_side;

uniform mat4 u_proj;
uniform mat4 u_view;

out vec3  v_pos;
out vec2  v_uv;
out float v_surface;
out float v_side;

void main() {
    gl_Position = u_proj * u_view * vec4(a_pos, 1.0);
    v_pos     = a_pos;
    v_uv      = a_uv;
    v_surface = a_surface;
    v_side    = a_side;
}
"""

_WORLD_FRAG = """
#version 330 core

in vec3  v_pos;
in vec2  v_uv;
in float v_surface;
in float v_side;

uniform sampler2D u_tex;
uniform vec3  u_ambient_color;
uniform float u_ambient;
uniform vec3  u_color_grade;
uniform float u_contrast;
uniform float u_wall_mult;
uniform float u_floor_mult;

uniform int   u_num_lights;
uniform vec3  u_light_pos[48];
uniform vec3  u_light_color[48];
uniform float u_light_radius[48];
uniform float u_light_strength[48];
uniform float u_light_intensity;
uniform float u_emissive_strength;

uniform bool  u_fog_enabled;
uniform vec3  u_fog_color;
uniform float u_fog_near;
uniform float u_fog_far;
uniform float u_fog_height_start;
uniform float u_fog_height_end;
uniform vec3  u_cam_pos;

// 2D shadow maps: one row per light, _NUM_SHADOW_RAYS columns.
// R channel stores normalized distance (dist / 20.0) to first wall hit.
uniform sampler2D u_shadow_tex;
uniform bool      u_shadow_maps_enabled;

out vec4 frag_color;

vec3 aces_tonemap(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

void main() {
    vec4 tex = texture(u_tex, v_uv);
    if (tex.a < 0.01) discard;

    // Reconstruct a pseudo-normal from surface class and encoded wall side.
    // v_side encoding for walls: 0=north(-Z), 1=south(+Z), 2=west(-X), 3=east(+X)
    vec3 normal;
    if (v_surface < 0.5) {
        if      (v_side < 0.5) normal = vec3( 0.0, 0.0, -1.0);
        else if (v_side < 1.5) normal = vec3( 0.0, 0.0,  1.0);
        else if (v_side < 2.5) normal = vec3(-1.0, 0.0,  0.0);
        else                   normal = vec3( 1.0, 0.0,  0.0);
    } else if (v_surface < 1.5) {
        normal = vec3(0.0, 1.0, 0.0);
    } else {
        normal = vec3(0.0, -1.0, 0.0);
    }

    vec3 view_dir = normalize(u_cam_pos - v_pos);
    vec3 light_rgb = vec3(0.0);

    for (int i = 0; i < u_num_lights; i++) {
        vec3  Lvec   = u_light_pos[i] - v_pos;
        float dist   = length(Lvec);
        float radius = u_light_radius[i];
        if (dist >= radius) continue;

        vec3  L = Lvec / max(0.0001, dist);
        float ndotl = max(dot(normal, L), 0.0);

        // Shadow map test (2D top-down disc per light).
        // We compare the 2D (XZ-plane) distance from fragment to light against
        // the pre-cast occlusion distance stored in u_shadow_tex.
        if (u_shadow_maps_enabled) {
            float dist_2d = length(vec2(v_pos.x, v_pos.z)
                                  - vec2(u_light_pos[i].x, u_light_pos[i].z));
            float ang = atan(v_pos.z - u_light_pos[i].z,
                             v_pos.x - u_light_pos[i].x);
            // Map [-pi, pi] → [0, 1]
            float ang_uv  = ang / 6.28318530718 + 0.5;
            // Each light occupies one texel row
            float row_uv  = (float(i) + 0.5) / 48.0;
            float occ_dist = texture(u_shadow_tex, vec2(ang_uv, row_uv)).r * 20.0;
            // Small bias prevents self-shadowing on the lit side of a wall
            if (dist_2d > occ_dist + 0.13) continue;
        }

        // Smooth near-center falloff with faster edge fade.
        float r = dist / max(0.0001, radius);
        float atten = pow(max(0.0, 1.0 - r * r), 1.6);

        // Subtle glossy response so highlights read less muddy.
        vec3 H = normalize(L + view_dir);
        float spec = pow(max(dot(normal, H), 0.0), 24.0) * 0.08;

        float intensity = (ndotl + spec) * atten * u_light_strength[i] * u_light_intensity;
        light_rgb += u_light_color[i] * intensity;
    }

    // Many cheap point lights are allowed, but without shadow maps they must not
    // stack into a white wash through nearby walls. Compress accumulated light
    // before material multiplication; emissive accents still remain punchy.
    light_rgb *= u_emissive_strength;
    light_rgb = light_rgb / (vec3(1.0) + light_rgb * 0.72);
    light_rgb = min(light_rgb, vec3(1.05));
    vec3 ambient_rgb = u_ambient_color * u_ambient;

    float surf_mult;
    if      (v_surface < 0.5) surf_mult = u_wall_mult;
    else if (v_surface < 1.5) surf_mult = u_floor_mult;
    else                      surf_mult = 0.72;

    float side_factor = 1.0;
    if (v_surface < 0.5) {
        side_factor = (v_side < 1.5) ? 0.97 : 1.0;
    }
    vec3 lit = tex.rgb * (ambient_rgb + light_rgb) * surf_mult * side_factor;
    lit *= u_color_grade * u_contrast;

    // ACES fit keeps highlights punchy while preventing harsh clipping.
    // Do not apply extra gamma here: pygame/OpenGL default framebuffer is already display-space.
    lit = aces_tonemap(max(lit, vec3(0.0))) * 0.88;

    if (u_fog_enabled) {
        float d     = length(v_pos - u_cam_pos);
        float dist_fog = clamp((d - u_fog_near) / max(0.01, u_fog_far - u_fog_near), 0.0, 1.0);
        float h = u_cam_pos.y - v_pos.y;
        float height_fog = clamp((h - u_fog_height_start) / max(0.01, u_fog_height_end - u_fog_height_start), 0.0, 1.0);
        float fog_t = max(dist_fog, height_fog * 0.65);
        lit = mix(lit, u_fog_color, fog_t);
    }

    frag_color = vec4(lit, tex.a);
}
"""

_SPRITE_VERT = """
#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec2 a_uv;
layout(location = 2) in vec4 a_shade;

uniform mat4 u_proj;
uniform mat4 u_view;

out vec2 v_uv;
out vec4 v_shade;

void main() {
    gl_Position = u_proj * u_view * vec4(a_pos, 1.0);
    v_uv    = a_uv;
    v_shade = a_shade;
}
"""

_SPRITE_FRAG = """
#version 330 core
in vec2 v_uv;
in vec4 v_shade;

uniform sampler2D u_tex;
out vec4 frag_color;

void main() {
    vec4 c = texture(u_tex, v_uv);
    if (c.a < 0.05) discard;
    // Soft centre-edge brightening makes sprite subjects read with more presence.
    float edge = 1.0 - pow(clamp(max(abs(v_uv.x - 0.5), abs(v_uv.y - 0.5)) * 2.0, 0.0, 1.0), 1.6);
    vec3 lit = c.rgb * v_shade.rgb * (0.88 + 0.12 * edge);
    frag_color = vec4(lit, c.a * v_shade.a);
}
"""

_COLOR_VERT = """
#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec4 a_color;

uniform mat4 u_proj;
uniform mat4 u_view;

out vec4 v_color;

void main() {
    gl_Position = u_proj * u_view * vec4(a_pos, 1.0);
    v_color = a_color;
}
"""

_COLOR_FRAG = """
#version 330 core
in vec4 v_color;
out vec4 frag_color;

void main() {
    frag_color = v_color;
}
"""

_POSTFX_VERT = """
#version 330 core
layout(location = 0) in vec2 a_pos;
out vec2 v_uv;

void main() {
    gl_Position = vec4(a_pos, 0.0, 1.0);
    v_uv = a_pos * 0.5 + 0.5;
}
"""

_POSTFX_FRAG = """
#version 330 core
in vec2 v_uv;

uniform float u_vignette_strength;
uniform float u_damage_flash;
uniform float u_bullet_time;
uniform float u_bloom_strength;
uniform float u_time;

out vec4 frag_color;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec4 color = vec4(0.0);

    if (u_vignette_strength > 0.0) {
        vec2  uv = v_uv * 2.0 - 1.0;
        float d  = dot(uv, uv);
        float v  = smoothstep(0.45, 1.0, d) * u_vignette_strength * 0.75;
        color    = max(color, vec4(0.0, 0.0, 0.0, v));
    }

    if (u_damage_flash > 0.0) {
        color = max(color, vec4(0.4, 0.05, 0.05, u_damage_flash));
    }

    if (u_bullet_time > 0.0) {
        float bt = u_bullet_time;
        color = max(color, vec4(0.10, 0.16, 0.24, 0.10 * bt));
        float band = 0.18;
        if (v_uv.y > 1.0 - band || v_uv.y < band) {
            color = max(color, vec4(0.04, 0.07, 0.12, 0.18 * bt));
        }
    }

    if (u_bloom_strength > 0.0) {
        color = max(color, vec4(0.25, 0.08, 0.04, 0.25 * u_bloom_strength));
    }

    float noise = hash12(v_uv * vec2(1920.0, 1080.0) + vec2(u_time * 60.0, u_time * 43.0));
    float grain = (noise - 0.5) * 0.06;
    float grain_amt = 0.20 + 0.30 * u_bullet_time + 0.20 * u_bloom_strength;
    color.rgb += vec3(grain * grain_amt);
    color.a = clamp(color.a + abs(grain) * 0.12, 0.0, 1.0);

    frag_color = vec4(clamp(color.rgb, 0.0, 1.0), clamp(color.a, 0.0, 1.0));
}
"""

_OVERLAY_VERT = """
#version 330 core
layout(location = 0) in vec2 a_pos;
layout(location = 1) in vec2 a_uv;
out vec2 v_uv;

void main() {
    gl_Position = vec4(a_pos, 0.0, 1.0);
    v_uv = a_uv;
}
"""

_OVERLAY_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
out vec4 frag_color;

void main() {
    frag_color = texture(u_tex, v_uv);
}
"""

_BRIGHT_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
uniform float u_threshold;
out vec4 frag_color;

void main() {
    vec3 c = texture(u_scene, v_uv).rgb;
    float luma = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float knee = max(0.001, 1.0 - u_threshold);
    float factor = clamp((luma - u_threshold) / knee, 0.0, 1.0);
    frag_color = vec4(c * factor * factor, 1.0);
}
"""

_BLUR_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_tex;
uniform vec2 u_dir;
out vec4 frag_color;

void main() {
    float w[5] = float[](0.227027, 0.194595, 0.121622, 0.054054, 0.016216);
    vec3 result = texture(u_tex, v_uv).rgb * w[0];
    for (int i = 1; i < 5; i++) {
        result += texture(u_tex, v_uv + u_dir * float(i)).rgb * w[i];
        result += texture(u_tex, v_uv - u_dir * float(i)).rgb * w[i];
    }
    frag_color = vec4(result, 1.0);
}
"""

_COMPOSITE_FRAG = """
#version 330 core
in vec2 v_uv;
uniform sampler2D u_scene;
uniform sampler2D u_bloom;
uniform float u_bloom_strength;
uniform float u_vignette_strength;
uniform float u_damage_flash;
uniform float u_bullet_time;
uniform float u_time;
uniform float u_chroma;
out vec4 frag_color;

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec2 center = v_uv - 0.5;
    float edge  = length(center);

    // Chromatic aberration
    vec2 ca = normalize(center + vec2(0.00001)) * edge * u_chroma;
    float r = texture(u_scene, v_uv + ca).r;
    float g = texture(u_scene, v_uv).g;
    float b = texture(u_scene, v_uv - ca).b;
    vec3 scene = vec3(r, g, b);

    // Bloom
    scene += texture(u_bloom, v_uv).rgb * u_bloom_strength;

    // Power-curve vignette - more natural than linear
    float vign = 1.0 - pow(edge * 1.55, 2.2) * u_vignette_strength;
    scene *= clamp(vign, 0.0, 1.0);

    // Film grain
    float noise = hash12(v_uv * vec2(1920.0, 1080.0) + vec2(u_time * 60.0, u_time * 43.0));
    scene += (noise - 0.5) * (0.018 + 0.04 * u_bullet_time);

    // Damage flash
    scene.r = mix(scene.r, scene.r * 1.4 + 0.25, u_damage_flash * 0.7);
    scene.gb = mix(scene.gb, scene.gb * 0.55, u_damage_flash * 0.55);

    // Bullet time: desaturate + blue shift + letterbox
    if (u_bullet_time > 0.0) {
        float luma = dot(scene, vec3(0.2126, 0.7152, 0.0722));
        scene = mix(scene, vec3(luma) * vec3(0.80, 0.88, 1.14), u_bullet_time * 0.42);
        float bar = 0.07;
        if (v_uv.y < bar || v_uv.y > 1.0 - bar)
            scene *= max(0.0, 1.0 - u_bullet_time * 2.2);
    }

    frag_color = vec4(clamp(scene, 0.0, 1.0), 1.0);
}
"""

# ─────────────────────────────────────────────────────────────────────────────
# Matrix helpers  (row-major; passed to GL with transpose=True)
# ─────────────────────────────────────────────────────────────────────────────

def _perspective(fov_y: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(fov_y * 0.5)
    return np.array([
        [f / aspect, 0.0, 0.0,                             0.0],
        [0.0,         f,  0.0,                             0.0],
        [0.0,        0.0, (far + near) / (near - far), (2 * far * near) / (near - far)],
        [0.0,        0.0, -1.0,                            0.0],
    ], dtype=np.float32)


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = r
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -float(np.dot(r, eye))
    m[1, 3] = -float(np.dot(u, eye))
    m[2, 3] =  float(np.dot(f, eye))
    return m


def _rotation_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([
        [ c, 0.0,  s, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [-s, 0.0,  c, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ], dtype=np.float32)


def _translation(x: float, y: float, z: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 3] = x; m[1, 3] = y; m[2, 3] = z
    return m


def _scale_uniform(s: float) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 0] = m[1, 1] = m[2, 2] = s
    return m

def _is_floor_decal(sprite: object) -> bool:
    texture_id = str(getattr(sprite, "texture_id", ""))
    return getattr(sprite, "render_mode", "") == "floor_decal" or texture_id in {
        "blood_pool",
        "poison_pool",
    }

# ─────────────────────────────────────────────────────────────────────────────
# Shader helpers
# ─────────────────────────────────────────────────────────────────────────────

def _compile_shader(src: str, stage: int) -> int:
    sh = glCreateShader(stage)
    glShaderSource(sh, src)
    glCompileShader(sh)
    if not glGetShaderiv(sh, GL_COMPILE_STATUS):
        info = glGetShaderInfoLog(sh).decode()
        glDeleteShader(sh)
        raise RuntimeError(f"Shader compile error:\n{info}")
    return sh


def _link_program(vert_src: str, frag_src: str) -> int:
    vs = _compile_shader(vert_src, GL_VERTEX_SHADER)
    fs = _compile_shader(frag_src, GL_FRAGMENT_SHADER)
    prog = glCreateProgram()
    glAttachShader(prog, vs)
    glAttachShader(prog, fs)
    glLinkProgram(prog)
    glDeleteShader(vs)
    glDeleteShader(fs)
    if not glGetProgramiv(prog, GL_LINK_STATUS):
        info = glGetProgramInfoLog(prog).decode()
        glDeleteProgram(prog)
        raise RuntimeError(f"Shader link error:\n{info}")
    return prog

# ─────────────────────────────────────────────────────────────────────────────
# VAO/VBO helpers
# ─────────────────────────────────────────────────────────────────────────────

def _make_vao_vbo() -> tuple[int, int]:
    return int(glGenVertexArrays(1)), int(glGenBuffers(1))


def _upload_vbo(vbo: int, data: np.ndarray, dynamic: bool = False) -> None:
    glBindBuffer(GL_ARRAY_BUFFER, vbo)
    glBufferData(GL_ARRAY_BUFFER, data.nbytes, data,
                 GL_DYNAMIC_DRAW if dynamic else GL_STATIC_DRAW)


def _bind_attribs(stride_bytes: int, attribs: list[tuple[int, int, int]]) -> None:
    """attribs: (location, num_floats, byte_offset)."""
    for loc, size, offset in attribs:
        glVertexAttribPointer(loc, size, GL_FLOAT, GL_FALSE, stride_bytes, ctypes.c_void_p(offset))
        glEnableVertexAttribArray(loc)

# ─────────────────────────────────────────────────────────────────────────────
# World vertex format helpers
# ─────────────────────────────────────────────────────────────────────────────
# World  : pos(3) uv(2) surface(1) side(1)  = 7 floats / 28 bytes
# Sprite : pos(3) uv(2) shade(4)            = 9 floats / 36 bytes
# Color  : pos(3) color(4)                  = 7 floats / 28 bytes
# Quad   : pos(2) uv(2)                     = 4 floats / 16 bytes

_WORLD_STRIDE  = 7 * 4
_SPRITE_STRIDE = 9 * 4
_COLOR_STRIDE  = 7 * 4
_QUAD_STRIDE   = 4 * 4

_WORLD_ATTRIBS  = [(0, 3, 0), (1, 2, 12), (2, 1, 20), (3, 1, 24)]
_SPRITE_ATTRIBS = [(0, 3, 0), (1, 2, 12), (2, 4, 20)]
_COLOR_ATTRIBS  = [(0, 3, 0), (1, 4, 12)]
_QUAD_ATTRIBS   = [(0, 2, 0), (1, 2,  8)]


# ─────────────────────────────────────────────────────────────────────────────
# RendererGL
# ─────────────────────────────────────────────────────────────────────────────

class RendererGL:
    def __init__(
        self,
        width: int,
        height: int,
        wall_textures: dict[int, pygame.Surface],
        floor_texture: pygame.Surface,
        ceiling_texture: pygame.Surface,
        sprite_textures: dict[str, pygame.Surface],
        theme: str = "techbase",
    ) -> None:
        self.width  = width
        self.height = height
        self._wall_surfaces    = dict(wall_textures)
        self._floor_surface    = floor_texture
        self._ceiling_surface  = ceiling_texture
        self._sprite_surfaces  = dict(sprite_textures)

        # GL texture IDs
        self.wall_tex: dict[int, int]  = {}
        self.sprite_tex: dict[str, int] = {}
        self.floor_tex = self.ceil_tex = self.overlay_tex = 0

        # World geometry state
        self.map_cols = 1
        self.map_rows = 1
        self.ceiling_height = 1.6
        self._world_vaos:   dict[int, int] = {}
        self._world_vbos:   dict[int, int] = {}
        self._world_counts: dict[int, int] = {}
        self._floor_vao = self._floor_vbo = self._floor_count = 0
        self._ceil_vao  = self._ceil_vbo  = self._ceil_count  = 0

        # Dynamic geometry VAOs
        self._sprite_vao = self._sprite_vbo = 0
        self._color_vao  = self._color_vbo  = 0
        self._quad_vao   = self._quad_vbo   = 0

        # Lighting
        self.light_radius = LIGHT_RADIUS
        self.ambient      = AMBIENT_STRENGTH
        self.ambient_color = AMBIENT_COLOR
        self.visual_theme = "techbase"
        self.color_grade = COLOR_GRADING
        self.contrast_boost = CONTRAST_BOOST
        self.wall_light_mult = WALL_LIGHT_MULTIPLIER
        self.floor_light_mult = FLOOR_LIGHT_MULTIPLIER
        self.fog_color = FOG_COLOR
        self.fog_near = FOG_NEAR
        self.fog_far = FOG_FAR
        self.fog_height_start = 0.05
        self.fog_height_end = 1.25
        self.lights: list[tuple] = []
        self._u_lpos    = np.zeros(_MAX_LIGHTS * 3, dtype=np.float32)
        self._u_lcolor  = np.zeros(_MAX_LIGHTS * 3, dtype=np.float32)
        self._u_lradius = np.zeros(_MAX_LIGHTS,     dtype=np.float32)
        self._u_lstr    = np.zeros(_MAX_LIGHTS,     dtype=np.float32)

        # Spider mesh
        self._spider_mesh_deformed: np.ndarray | None = None

        # FBO state (set up in resize)
        self._fbo_scene: int = 0
        self._tex_scene: int = 0
        self._rbo_scene: int = 0
        self._fbo_bloom: list[int] = [0, 0]
        self._tex_bloom: list[int] = [0, 0]

        # Shadow map texture (width=_NUM_SHADOW_RAYS, height=_MAX_LIGHTS)
        self._shadow_tex: int = 0

        # Projection (updated in resize)
        self._proj = _perspective(FOV, width / max(height, 1), 0.018, 50.0)

        # Bootstrap
        self._init_gl()
        self._compile_shaders()
        self._create_vaos()
        self._build_textures(self._wall_surfaces, self._floor_surface,
                             self._ceiling_surface, self._sprite_surfaces)
        self.resize(width, height)

        if USE_SPIDER_MESH:
            raw = self._load_mesh("spider.obj")
            if raw:
                self._spider_mesh_deformed = self._predeform_spider(raw)

        self.set_visual_theme(theme)

    # ── GL init ───────────────────────────────────────────────────────────────

    def _init_gl(self) -> None:
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        cr, cg, cb = FOG_COLOR
        glClearColor(cr * 0.9, cg * 0.9, cb * 0.9, 1.0)

    def _compile_shaders(self) -> None:
        self._prog_world     = _link_program(_WORLD_VERT,   _WORLD_FRAG)
        self._prog_sprite    = _link_program(_SPRITE_VERT,  _SPRITE_FRAG)
        self._prog_color     = _link_program(_COLOR_VERT,   _COLOR_FRAG)
        self._prog_postfx    = _link_program(_POSTFX_VERT,  _POSTFX_FRAG)
        self._prog_overlay   = _link_program(_OVERLAY_VERT, _OVERLAY_FRAG)
        self._prog_bright    = _link_program(_POSTFX_VERT,  _BRIGHT_FRAG)
        self._prog_blur      = _link_program(_POSTFX_VERT,  _BLUR_FRAG)
        self._prog_composite = _link_program(_POSTFX_VERT,  _COMPOSITE_FRAG)

    def _create_vaos(self) -> None:
        # Static fullscreen NDC quad (pos2 + uv2)
        quad = np.array([
            -1.0, -1.0,  0.0, 0.0,
             1.0, -1.0,  1.0, 0.0,
             1.0,  1.0,  1.0, 1.0,
            -1.0, -1.0,  0.0, 0.0,
             1.0,  1.0,  1.0, 1.0,
            -1.0,  1.0,  0.0, 1.0,
        ], dtype=np.float32)
        self._quad_vao, self._quad_vbo = _make_vao_vbo()
        glBindVertexArray(self._quad_vao)
        _upload_vbo(self._quad_vbo, quad)
        _bind_attribs(_QUAD_STRIDE, _QUAD_ATTRIBS)
        glBindVertexArray(0)

        # Dynamic sprite VAO
        self._sprite_vao, self._sprite_vbo = _make_vao_vbo()
        glBindVertexArray(self._sprite_vao)
        glBindBuffer(GL_ARRAY_BUFFER, self._sprite_vbo)
        _bind_attribs(_SPRITE_STRIDE, _SPRITE_ATTRIBS)
        glBindVertexArray(0)

        # Dynamic colour VAO
        self._color_vao, self._color_vbo = _make_vao_vbo()
        glBindVertexArray(self._color_vao)
        glBindBuffer(GL_ARRAY_BUFFER, self._color_vbo)
        _bind_attribs(_COLOR_STRIDE, _COLOR_ATTRIBS)
        glBindVertexArray(0)

    def _make_world_vao(self) -> tuple[int, int]:
        vao, vbo = _make_vao_vbo()
        glBindVertexArray(vao)
        glBindBuffer(GL_ARRAY_BUFFER, vbo)
        _bind_attribs(_WORLD_STRIDE, _WORLD_ATTRIBS)
        glBindVertexArray(0)
        return vao, vbo

    def _destroy_world_vaos(self) -> None:
        for vao in self._world_vaos.values():
            glDeleteVertexArrays(1, [vao])
        for vbo in self._world_vbos.values():
            glDeleteBuffers(1, [vbo])
        self._world_vaos.clear()
        self._world_vbos.clear()
        self._world_counts.clear()
        for a in ("_floor_vao", "_ceil_vao"):
            v = getattr(self, a)
            if v: glDeleteVertexArrays(1, [v]); setattr(self, a, 0)
        for a in ("_floor_vbo", "_ceil_vbo"):
            v = getattr(self, a)
            if v: glDeleteBuffers(1, [v]); setattr(self, a, 0)
        self._floor_count = self._ceil_count = 0

    # ── Textures ──────────────────────────────────────────────────────────────

    def _build_textures(self, wt, ft, ct, st) -> None:
        self._destroy_textures()
        for wid, surf in wt.items():
            self.wall_tex[wid] = self._create_texture(surf, repeat=True)
        self.floor_tex = self._create_texture(ft, repeat=True)
        self.ceil_tex  = self._create_texture(ct, repeat=True)
        for key, surf in st.items():
            self.sprite_tex[key] = self._create_texture(surf, repeat=False, mipmap=False)
        self.overlay_tex = self._create_empty_texture(self.width, self.height)

    def _create_texture(self, surf: pygame.Surface, repeat: bool,
                         mipmap: bool = True) -> int:
        tid = int(glGenTextures(1))
        glBindTexture(GL_TEXTURE_2D, tid)
        min_filter = GL_LINEAR_MIPMAP_LINEAR if mipmap else GL_NEAREST
        mag_filter = GL_LINEAR if mipmap else GL_NEAREST
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, min_filter)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, mag_filter)
        wrap = GL_REPEAT if repeat else GL_CLAMP_TO_EDGE
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap)
        rgba = surf.convert_alpha()
        data = pygame.image.tostring(rgba, "RGBA", True)
        w, h = rgba.get_size()
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        if mipmap:
            glGenerateMipmap(GL_TEXTURE_2D)
        return tid

    def _create_empty_texture(self, w: int, h: int) -> int:
        tid = int(glGenTextures(1))
        glBindTexture(GL_TEXTURE_2D, tid)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)
        return tid

    def _destroy_textures(self) -> None:
        ids = [t for t in [self.floor_tex, self.ceil_tex, self.overlay_tex] if t]
        ids += list(self.wall_tex.values()) + list(self.sprite_tex.values())
        if self._shadow_tex:
            ids.append(self._shadow_tex)
            self._shadow_tex = 0
        if ids:
            glDeleteTextures(ids)
        self.wall_tex = {}; self.sprite_tex = {}
        self.floor_tex = self.ceil_tex = self.overlay_tex = 0

    # ── Public API ────────────────────────────────────────────────────────────

    def update_materials(self, wall_textures, floor_texture, ceiling_texture,
                         theme: str | None = None) -> None:
        self._wall_surfaces   = dict(wall_textures)
        self._floor_surface   = floor_texture
        self._ceiling_surface = ceiling_texture
        self._build_textures(self._wall_surfaces, self._floor_surface,
                             self._ceiling_surface, self._sprite_surfaces)
        if theme is not None:
            self.set_visual_theme(theme)

    def set_visual_theme(self, theme: str) -> None:
        key = str(theme or "techbase").lower()
        preset = _THEME_PRESETS.get(key, _THEME_PRESETS["techbase"])
        self.visual_theme = key
        self.ambient = float(preset["ambient"])
        self.ambient_color = tuple(preset["ambient_color"])  # type: ignore[assignment]
        self.color_grade = tuple(preset["color_grade"])  # type: ignore[assignment]
        self.contrast_boost = float(preset["contrast"])
        self.wall_light_mult = float(preset["wall_mult"])
        self.floor_light_mult = float(preset["floor_mult"])
        self.fog_color = tuple(preset["fog_color"])  # type: ignore[assignment]
        self.fog_near = float(preset["fog_near"])
        self.fog_far = float(preset["fog_far"])
        self.fog_height_start = float(preset["fog_height_start"])
        self.fog_height_end = float(preset["fog_height_end"])
        cr, cg, cb = self.fog_color
        glClearColor(cr * 0.9, cg * 0.9, cb * 0.9, 1.0)

    def resize(self, width: int, height: int) -> None:
        self.width = width; self.height = height
        glViewport(0, 0, width, height)
        self._proj = _perspective(FOV, width / max(height, 1), 0.018, 50.0)
        if self.overlay_tex:
            glDeleteTextures([self.overlay_tex])
        self.overlay_tex = self._create_empty_texture(width, height)
        self._setup_fbos()

    # ── FBO helpers ───────────────────────────────────────────────────────────

    def _setup_fbos(self) -> None:
        self._destroy_fbos()
        bw, bh = self.width, self.height
        hw, hh = max(1, bw // 2), max(1, bh // 2)

        # Scene FBO: full-res colour + depth renderbuffer
        self._fbo_scene = int(glGenFramebuffers(1))
        glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_scene)
        self._tex_scene = int(glGenTextures(1))
        glBindTexture(GL_TEXTURE_2D, self._tex_scene)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, bw, bh, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, self._tex_scene, 0)
        self._rbo_scene = int(glGenRenderbuffers(1))
        glBindRenderbuffer(GL_RENDERBUFFER, self._rbo_scene)
        glRenderbufferStorage(GL_RENDERBUFFER, GL_DEPTH_COMPONENT24, bw, bh)
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_RENDERBUFFER, self._rbo_scene)
        if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError("Scene framebuffer is incomplete")

        # Bloom ping-pong FBOs: half-res, colour only
        self._fbo_bloom = [0, 0]
        self._tex_bloom = [0, 0]
        for i in range(2):
            self._fbo_bloom[i] = int(glGenFramebuffers(1))
            glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_bloom[i])
            self._tex_bloom[i] = int(glGenTextures(1))
            glBindTexture(GL_TEXTURE_2D, self._tex_bloom[i])
            glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, hw, hh, 0, GL_RGBA, GL_UNSIGNED_BYTE, None)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
            glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, self._tex_bloom[i], 0)
            if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
                raise RuntimeError(f"Bloom framebuffer {i} is incomplete")

        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glBindTexture(GL_TEXTURE_2D, 0)

    def _destroy_fbos(self) -> None:
        if self._fbo_scene:
            glDeleteFramebuffers(1, [self._fbo_scene])
            glDeleteTextures([self._tex_scene])
            glDeleteRenderbuffers(1, [self._rbo_scene])
            self._fbo_scene = self._tex_scene = self._rbo_scene = 0
        for i in range(2):
            if self._fbo_bloom[i]:
                glDeleteFramebuffers(1, [self._fbo_bloom[i]])
                glDeleteTextures([self._tex_bloom[i]])
        self._fbo_bloom = [0, 0]
        self._tex_bloom = [0, 0]

    # ── World building ────────────────────────────────────────────────────────

    def build_world(self, map_data: list[list[int]],
                    light_sources: list[tuple] | None = None) -> None:
        self._build_world_geometry(map_data)
        self._build_lights(map_data, light_sources)

    def _build_world_geometry(self, map_data: list[list[int]]) -> None:
        self._destroy_world_vaos()
        rows = len(map_data)
        cols = len(map_data[0]) if rows else 1
        self.map_rows = rows; self.map_cols = cols
        h = self.ceiling_height

        quads_by_id: dict[int, list] = {}
        for y in range(rows):
            for x in range(cols):
                wid = map_data[y][x]
                if wid == 0:
                    continue
                x0, x1, z0, z1 = float(x), float(x+1), float(y), float(y+1)
                bkt = quads_by_id.setdefault(wid, [])
                if y == 0         or map_data[y-1][x] == 0:
                    bkt.append(((x0,0,z0),(x1,0,z0),(x1,h,z0),(x0,h,z0), 0.0))
                if y == rows-1    or map_data[y+1][x] == 0:
                    bkt.append(((x1,0,z1),(x0,0,z1),(x0,h,z1),(x1,h,z1), 1.0))
                if x == 0         or map_data[y][x-1] == 0:
                    bkt.append(((x0,0,z1),(x0,0,z0),(x0,h,z0),(x0,h,z1), 2.0))
                if x == cols-1    or map_data[y][x+1] == 0:
                    bkt.append(((x1,0,z0),(x1,0,z1),(x1,h,z1),(x1,h,z0), 3.0))

        for wid, quads in quads_by_id.items():
            arr = np.array(self._quads_to_verts(quads, 0.0), dtype=np.float32)
            vao, vbo = self._make_world_vao()
            _upload_vbo(vbo, arr)
            glBindVertexArray(0)
            self._world_vaos[wid]   = vao
            self._world_vbos[wid]   = vbo
            self._world_counts[wid] = arr.size // 7

        arr = np.array(self._floor_ceil_verts(cols, rows, 0.0,  1.0, False), dtype=np.float32)
        self._floor_vao, self._floor_vbo = self._make_world_vao()
        _upload_vbo(self._floor_vbo, arr); glBindVertexArray(0)
        self._floor_count = arr.size // 7

        arr = np.array(self._floor_ceil_verts(cols, rows, h, 2.0, True), dtype=np.float32)
        self._ceil_vao, self._ceil_vbo = self._make_world_vao()
        _upload_vbo(self._ceil_vbo, arr); glBindVertexArray(0)
        self._ceil_count = arr.size // 7

    @staticmethod
    def _quads_to_verts(quads: list, surface: float) -> list[float]:
        verts: list[float] = []
        for *corners, side in quads:
            for a, b, c in [(0,1,2),(0,2,3)]:
                for vi in (a, b, c):
                    v = corners[vi]
                    # Continuous wall UVs: don't restart the texture on every
                    # 1x1 wall cube. This removes the "lighting/grid squares"
                    # look on long generated corridors.
                    if side < 1.5:
                        u = v[0] * 0.5
                    else:
                        u = v[2] * 0.5
                    vv = v[1] * 0.72
                    verts.extend([v[0], v[1], v[2], u, vv, surface, side])
        return verts

    @staticmethod
    def _floor_ceil_verts(cols, rows, y, surface, flip) -> list[float]:
        fc, fr = float(cols), float(rows)
        if not flip:
            corners = [((0,y,0),(0,0)),((fc,y,0),(fc,0)),((fc,y,fr),(fc,fr)),((0,y,fr),(0,fr))]
        else:
            corners = [((0,y,0),(0,0)),((0,y,fr),(0,fr)),((fc,y,fr),(fc,fr)),((fc,y,0),(fc,0))]
        verts: list[float] = []
        for a, b, c in [(0,1,2),(0,2,3)]:
            for vi in (a, b, c):
                pos, uv = corners[vi]
                verts.extend([pos[0], pos[1], pos[2], uv[0], uv[1], surface, 0.0])
        return verts

    # ── Lights ────────────────────────────────────────────────────────────────

    def _build_lights(self, map_data: list[list[int]], light_sources) -> None:
        self.lights = []
        if not LIGHT_SOURCES_ENABLED:
            self._u_lpos.fill(0)
            self._u_lcolor.fill(0)
            self._u_lradius.fill(0)
            self._u_lstr.fill(0)
            return
        if light_sources:
            for x, y, color, radius, strength in light_sources[:_MAX_LIGHTS]:
                self.lights.append((float(x), float(y), tuple(color), float(radius), float(strength)))
        auto = self._build_auto_lights(map_data, max(0, 24 - len(self.lights)))
        self.lights.extend(auto)
        n = min(len(self.lights), _MAX_LIGHTS)
        self._u_lpos.fill(0); self._u_lcolor.fill(0)
        self._u_lradius.fill(0); self._u_lstr.fill(0)
        for i, (lx, ly, col, rad, s) in enumerate(self.lights[:n]):
            self._u_lpos[i*3:i*3+3]   = [lx, 0.65, ly]
            self._u_lcolor[i*3:i*3+3] = list(col[:3])
            self._u_lradius[i] = rad
            self._u_lstr[i]    = s
        # Build 2D shadow discs now that light positions are finalised.
        if SHADOW_MAPS_ENABLED:
            self._build_shadow_textures(map_data)

    def _build_auto_lights(self, map_data, max_lights=24) -> list[tuple]:
        if max_lights <= 0:
            return []
        rows = len(map_data); cols = len(map_data[0]) if rows else 0
        cands: list[tuple[int, tuple]] = []
        for y in range(rows):
            for x in range(cols):
                if map_data[y][x] != 0:
                    continue
                nb = []
                if y > 0:        nb.append(map_data[y-1][x])
                if y < rows-1:   nb.append(map_data[y+1][x])
                if x > 0:        nb.append(map_data[y][x-1])
                if x < cols-1:   nb.append(map_data[y][x+1])
                lt = None; pri = 0
                if 3 in nb:
                    lt = (x+.5, y+.5, (.24,.46,.42), 7.2, .72); pri = 3
                elif 2 in nb and (x*3+y*5)%2==0:
                    lt = (x+.5, y+.5, (.62,.54,.24), 6.4, .58); pri = 2
                elif (x*7+y*11)%17==0:
                    lt = (x+.5, y+.5, (.58,.20,.16), 5.2, .46); pri = 1
                if lt is None: continue
                h = ((x*92837111)^(y*689287499)^(rows*971)^(cols*577))&0xFFFF
                cands.append((pri*100000+h, lt))
        cands.sort(key=lambda t: t[0], reverse=True)
        return [lt for _, lt in cands[:max_lights]]

    # ── Per-light 2D shadow discs ─────────────────────────────────────────────

    @staticmethod
    def _compute_shadow_disc(
        lx: float, ly: float,
        is_wall_fn,
        num_rays: int = _NUM_SHADOW_RAYS,
        max_dist: float = _SHADOW_MAX_DIST,
    ) -> np.ndarray:
        """Cast num_rays evenly around (lx, ly) using DDA; return hit distances."""
        dists = np.full(num_rays, max_dist, dtype=np.float32)
        for i in range(num_rays):
            angle = (math.tau * i) / num_rays
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            mx, my = int(lx), int(ly)
            ddx = abs(1.0 / cos_a) if cos_a != 0.0 else 1e30
            ddy = abs(1.0 / sin_a) if sin_a != 0.0 else 1e30

            if cos_a < 0.0:
                sx = -1; sdx = (lx - mx) * ddx
            else:
                sx =  1; sdx = (mx + 1.0 - lx) * ddx
            if sin_a < 0.0:
                sy = -1; sdy = (ly - my) * ddy
            else:
                sy =  1; sdy = (my + 1.0 - ly) * ddy

            while True:
                if sdx < sdy:
                    sdx += ddx; mx += sx; side = 0
                else:
                    sdy += ddy; my += sy; side = 1
                if side == 0:
                    dist = (mx - lx + (1 - sx) * 0.5) / cos_a
                else:
                    dist = (my - ly + (1 - sy) * 0.5) / sin_a
                dist = abs(dist)
                if dist >= max_dist:
                    break
                if is_wall_fn(mx, my):
                    dists[i] = dist
                    break
        return dists

    def _build_shadow_textures(self, map_data: list[list[int]]) -> None:
        """Build a 2D texture (_NUM_SHADOW_RAYS × _MAX_LIGHTS) encoding shadow discs.

        Each row corresponds to one light.  The R channel stores the normalised
        distance (dist / _SHADOW_MAX_DIST) to the first wall hit at that angle.
        """
        rows = len(map_data)
        cols = len(map_data[0]) if rows else 1

        def is_wall(x: int, y: int) -> bool:
            if x < 0 or y < 0 or x >= cols or y >= rows:
                return True
            return map_data[y][x] != 0

        # RGBA uint8 texture; we only use the R channel.
        data = np.zeros((_MAX_LIGHTS, _NUM_SHADOW_RAYS, 4), dtype=np.uint8)
        n = min(len(self.lights), _MAX_LIGHTS)
        for i, (lx, lz, _col, _rad, _str) in enumerate(self.lights[:n]):
            disc = self._compute_shadow_disc(lx, lz, is_wall)
            # Normalise to [0, 255]
            normalised = np.clip(disc / _SHADOW_MAX_DIST * 255.0, 0.0, 255.0).astype(np.uint8)
            data[i, :, 0] = normalised   # R channel
            data[i, :, 3] = 255          # A = opaque (not used by shader but keeps GL happy)

        # Upload / replace texture
        if self._shadow_tex:
            glDeleteTextures([self._shadow_tex])
        self._shadow_tex = int(glGenTextures(1))
        glBindTexture(GL_TEXTURE_2D, self._shadow_tex)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        # Wrap S (angle) should wrap around; T (light index) clamp.
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexImage2D(
            GL_TEXTURE_2D, 0, GL_RGBA,
            _NUM_SHADOW_RAYS, _MAX_LIGHTS,
            0, GL_RGBA, GL_UNSIGNED_BYTE,
            data.tobytes(),
        )
        glBindTexture(GL_TEXTURE_2D, 0)

    # ── Lighting helper (CPU, used for sprite/particle shading) ───────────────

    def _calc_light_color(self, x: float, z: float,
                          mult: float = 1.0) -> tuple[float,float,float,float]:
        brightness = 0.0; r = g = b = 0.0
        for lx, lz, color, radius, strength in self.lights:
            dist = math.hypot(x - lx, z - lz)
            if dist > radius: continue
            f = 1.0 - dist / radius
            f = max(0.0, f) * f * (0.6 + f * 0.4) * strength * LIGHT_INTENSITY
            brightness += f
            r += color[0]*f; g += color[1]*f; b += color[2]*f
        brightness *= EMISSIVE_STRENGTH
        base = min(1.0, self.ambient + brightness)
        br, bg, bb = self.ambient_color
        if brightness > 0.001:
            mix = min(0.6, brightness)
            return (base*mult,
                    br*(1-mix)+(r/brightness)*mix,
                    bg*(1-mix)+(g/brightness)*mix,
                    bb*(1-mix)+(b/brightness)*mix)
        return base*mult, br, bg, bb

    # ── World shader uniforms ─────────────────────────────────────────────────

    def _set_world_uniforms(self, prog: int, cam: tuple) -> None:
        n = min(len(self.lights), _MAX_LIGHTS)
        glUniform1i(glGetUniformLocation(prog, "u_num_lights"), n)
        if n > 0:
            glUniform3fv(glGetUniformLocation(prog, "u_light_pos"),    n, self._u_lpos[:n*3])
            glUniform3fv(glGetUniformLocation(prog, "u_light_color"),  n, self._u_lcolor[:n*3])
            glUniform1fv(glGetUniformLocation(prog, "u_light_radius"), n, self._u_lradius[:n])
            glUniform1fv(glGetUniformLocation(prog, "u_light_strength"),n,self._u_lstr[:n])
        glUniform1f(glGetUniformLocation(prog, "u_light_intensity"),  LIGHT_INTENSITY)
        glUniform1f(glGetUniformLocation(prog, "u_emissive_strength"), EMISSIVE_STRENGTH)
        cr, cg, cb = self.ambient_color
        glUniform3f(glGetUniformLocation(prog, "u_ambient_color"), cr, cg, cb)
        glUniform1f(glGetUniformLocation(prog, "u_ambient"),       self.ambient)
        glUniform3f(glGetUniformLocation(prog, "u_color_grade"),   *self.color_grade)
        glUniform1f(glGetUniformLocation(prog, "u_contrast"),      self.contrast_boost)
        glUniform1f(glGetUniformLocation(prog, "u_wall_mult"),     self.wall_light_mult)
        glUniform1f(glGetUniformLocation(prog, "u_floor_mult"),    self.floor_light_mult)
        glUniform1i(glGetUniformLocation(prog, "u_fog_enabled"),   int(FOG_ENABLED))
        if FOG_ENABLED:
            glUniform3f(glGetUniformLocation(prog, "u_fog_color"), *self.fog_color)
            glUniform1f(glGetUniformLocation(prog, "u_fog_near"),  self.fog_near)
            glUniform1f(glGetUniformLocation(prog, "u_fog_far"),   self.fog_far)
            glUniform1f(glGetUniformLocation(prog, "u_fog_height_start"), self.fog_height_start)
            glUniform1f(glGetUniformLocation(prog, "u_fog_height_end"),   self.fog_height_end)
        glUniform3f(glGetUniformLocation(prog, "u_cam_pos"), *cam)

    # ── Render scene ─────────────────────────────────────────────────────────

    def render_scene(self, px: float, py: float, angle: float,
                     sprites: Iterable[Sprite]) -> None:
        # Render scene into off-screen FBO so draw_postfx can apply bloom.
        glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_scene)
        glViewport(0, 0, self.width, self.height)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        cam_h = 0.65
        eye    = np.array([px, cam_h, py], dtype=np.float32)
        target = np.array([px + math.cos(angle), cam_h, py + math.sin(angle)], dtype=np.float32)
        up     = np.array([0.0, 1.0, 0.0], dtype=np.float32)
        view   = _look_at(eye, target, up)
        cam    = (px, cam_h, py)
        sl = list(sprites)
        self._draw_world(view, cam)
        self._draw_shadows(sl, view, cam)
        self._draw_light_pools(view)
        self._draw_floor_decals(sl, view)
        self._draw_mesh_spiders(sl, view, cam, angle)
        self._draw_sprites(sl, view, cam, angle)
        # NOTE: FBO remains bound so draw_particles() continues into the same buffer.

    # ── World ─────────────────────────────────────────────────────────────────

    def _draw_world(self, view: np.ndarray, cam: tuple) -> None:
        prog = self._prog_world
        glUseProgram(prog)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_proj"), 1, GL_TRUE, self._proj)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_view"), 1, GL_TRUE, view)
        glUniform1i(glGetUniformLocation(prog, "u_tex"), 0)
        glActiveTexture(GL_TEXTURE0)
        self._set_world_uniforms(prog, cam)

        # Bind shadow map texture to unit 2
        glUniform1i(glGetUniformLocation(prog, "u_shadow_tex"), 2)
        glUniform1i(glGetUniformLocation(prog, "u_shadow_maps_enabled"),
                    int(SHADOW_MAPS_ENABLED and bool(self._shadow_tex)))
        glActiveTexture(GL_TEXTURE2)
        glBindTexture(GL_TEXTURE_2D, self._shadow_tex if self._shadow_tex else 0)
        glActiveTexture(GL_TEXTURE0)

        glBindTexture(GL_TEXTURE_2D, self.floor_tex)
        glBindVertexArray(self._floor_vao)
        glDrawArrays(GL_TRIANGLES, 0, self._floor_count)

        glBindTexture(GL_TEXTURE_2D, self.ceil_tex)
        glBindVertexArray(self._ceil_vao)
        glDrawArrays(GL_TRIANGLES, 0, self._ceil_count)

        for wid, vao in self._world_vaos.items():
            tex = self.wall_tex.get(wid)
            if tex is None: continue
            glBindTexture(GL_TEXTURE_2D, tex)
            glBindVertexArray(vao)
            glDrawArrays(GL_TRIANGLES, 0, self._world_counts[wid])

        glBindVertexArray(0)
        glUseProgram(0)

    # ── Shadows (blob) ────────────────────────────────────────────────────────

    def _draw_shadows(self, sprites: list, view: np.ndarray, cam: tuple) -> None:
        if not SHADOW_BLOB_ENABLED: return
        cx, _, cz = cam
        verts: list[float] = []
        for sp in sprites:
            if not getattr(sp, "alive", True) and not getattr(sp, "render_when_dead", False):
                continue
            dist  = math.hypot(sp.x - cx, sp.y - cz)
            alpha = 0.35 * max(0.0, 1.0 - dist / (self.light_radius * 1.2))
            if alpha <= 0.02: continue
            size = 0.35 * sp.scale
            tid = str(getattr(sp, "texture_id", ""))
            if tid.startswith("spider"): size *= 1.35; alpha = min(0.6, alpha+0.1)
            elif tid.startswith("octo"): size *= 1.20; alpha = min(0.5, alpha+0.08)
            sx, sy = sp.x, sp.y
            c = [0.0, 0.0, 0.0, alpha]
            for px, pz in [(sx-size,sy-size),(sx+size,sy-size),(sx+size,sy+size),
                           (sx-size,sy-size),(sx+size,sy+size),(sx-size,sy+size)]:
                verts.extend([px, 0.01, pz] + c)
        if verts:
            self._draw_color_verts(np.array(verts, dtype=np.float32), view)

    # ── Light pools ───────────────────────────────────────────────────────────

    def _draw_light_pools(self, view: np.ndarray) -> None:
        if not self.lights: return
        verts: list[float] = []
        for lx, lz, color, radius, strength in self.lights:
            size = radius * 0.55
            alpha = min(0.24, 0.07 + strength * 0.10)
            r, g, b = color[0]*0.70, color[1]*0.70, color[2]*0.70
            self._append_soft_disc(verts, lx, lz, size, (r, g, b), alpha, 0.02, 20)
        self._draw_color_verts(np.array(verts, dtype=np.float32), view)

    @staticmethod
    def _append_soft_disc(
        verts: list[float],
        cx: float,
        cz: float,
        radius: float,
        color: tuple[float, float, float],
        alpha: float,
        y: float,
        segments: int = 16,
    ) -> None:
        r, g, b = color
        inner = [r, g, b, alpha]
        outer = [r, g, b, 0.0]
        for i in range(segments):
            a0 = (math.tau * i) / segments
            a1 = (math.tau * (i + 1)) / segments
            x0 = cx + math.cos(a0) * radius
            z0 = cz + math.sin(a0) * radius
            x1 = cx + math.cos(a1) * radius
            z1 = cz + math.sin(a1) * radius
            verts.extend([cx, y, cz] + inner)
            verts.extend([x0, y, z0] + outer)
            verts.extend([x1, y, z1] + outer)

    def _draw_floor_decals(self, sprites: list, view: np.ndarray) -> None:
        verts_by_tex: dict[int, list[float]] = {}
        for sp in sprites:
            if not getattr(sp, "alive", True) and not getattr(sp, "render_when_dead", False):
                continue
            if not _is_floor_decal(sp):
                continue
            tex = self.sprite_tex.get(sp.texture_id)
            if tex is None:
                continue
            alpha = max(0.0, min(1.0, float(getattr(sp, "alpha", 1.0))))
            if alpha <= 0.01:
                continue
            shade, tr, tg, tb = self._calc_light_color(sp.x, sp.y, 0.92)
            sr, sg, sb = min(1.0, shade * tr), min(1.0, shade * tg), min(1.0, shade * tb)
            size_x = 0.55 * sp.scale
            size_z = 0.36 * sp.scale
            y = 0.032
            x0, x1 = sp.x - size_x, sp.x + size_x
            z0, z1 = sp.y - size_z, sp.y + size_z
            corners = [
                ((x0, y, z0), (0.0, 0.0)),
                ((x1, y, z0), (1.0, 0.0)),
                ((x1, y, z1), (1.0, 1.0)),
                ((x0, y, z1), (0.0, 1.0)),
            ]
            bkt = verts_by_tex.setdefault(tex, [])
            for a, b, c in [(0, 1, 2), (0, 2, 3)]:
                for vi in (a, b, c):
                    pos, uv = corners[vi]
                    bkt.extend([pos[0], pos[1], pos[2], uv[0], uv[1], sr, sg, sb, alpha])

        if not verts_by_tex:
            return
        prog = self._prog_sprite
        glUseProgram(prog)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_proj"), 1, GL_TRUE, self._proj)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_view"), 1, GL_TRUE, view)
        glUniform1i(glGetUniformLocation(prog, "u_tex"), 0)
        glActiveTexture(GL_TEXTURE0)
        glBindVertexArray(self._sprite_vao)
        for tex, verts in verts_by_tex.items():
            arr = np.array(verts, dtype=np.float32)
            glBindTexture(GL_TEXTURE_2D, tex)
            _upload_vbo(self._sprite_vbo, arr, dynamic=True)
            glBindBuffer(GL_ARRAY_BUFFER, self._sprite_vbo)
            _bind_attribs(_SPRITE_STRIDE, _SPRITE_ATTRIBS)
            glDrawArrays(GL_TRIANGLES, 0, arr.size // 9)
        glBindVertexArray(0)
        glUseProgram(0)

    # ── Color batch draw ──────────────────────────────────────────────────────

    def _draw_color_verts(self, arr: np.ndarray, view: np.ndarray) -> None:
        if arr.size == 0: return
        prog = self._prog_color
        glUseProgram(prog)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_proj"), 1, GL_TRUE, self._proj)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_view"), 1, GL_TRUE, view)
        glBindVertexArray(self._color_vao)
        _upload_vbo(self._color_vbo, arr, dynamic=True)
        glBindBuffer(GL_ARRAY_BUFFER, self._color_vbo)
        _bind_attribs(_COLOR_STRIDE, _COLOR_ATTRIBS)
        glDrawArrays(GL_TRIANGLES, 0, arr.size // 7)
        glBindVertexArray(0)
        glUseProgram(0)

    # ── Sprites ───────────────────────────────────────────────────────────────

    def _draw_sprites(self, sprites: list, view: np.ndarray,
                      cam: tuple, cam_angle: float) -> None:
        cx, _, cz = cam
        right = (-math.sin(cam_angle), 0.0, math.cos(cam_angle))
        up    = (0.0, 1.0, 0.0)
        verts_by_tex: dict[int, list[float]] = {}

        for sp in sorted(sprites, key=lambda s: math.hypot(s.x-cx, s.y-cz), reverse=True):
            if not getattr(sp, "alive", True) and not getattr(sp, "render_when_dead", False):
                continue
            if _is_floor_decal(sp):
                continue
            tid = str(getattr(sp, "texture_id", ""))
            if self._spider_mesh_deformed is not None and \
               (tid.startswith("spider") or tid.startswith("enemy_spider_boss")):
                continue
            tex = self.sprite_tex.get(sp.texture_id)
            if tex is None: continue
            dx = sp.x - cx; dz = sp.y - cz
            if dx*dx + dz*dz < 0.1: continue

            shade, tr, tg, tb = self._calc_light_color(sp.x, sp.y)
            shade = min(1.0, shade)
            sr, sg, sb = shade*tr, shade*tg, shade*tb
            alpha = max(0.0, min(1.0, float(getattr(sp, "alpha", 1.0))))
            if alpha <= 0.01:
                continue

            height = 0.9 * sp.scale; width = height * 0.8
            center_y = height * 0.5
            if tid.startswith("spider"):
                center_y -= height * (0.28 if "dead" in tid else 0.12)
            elif tid.startswith("octo"):
                center_y -= height * (0.22 if "dead" in tid else 0.10)

            rx = right[0]*width/2; ry = right[1]*width/2; rz = right[2]*width/2
            ux = 0.0; uy = height/2; uz = 0.0
            cx3, cy3, cz3 = sp.x, center_y, sp.y
            corners = [
                (cx3-rx-ux, cy3-ry-uy, cz3-rz-uz),
                (cx3+rx-ux, cy3+ry-uy, cz3+rz-uz),
                (cx3+rx+ux, cy3+ry+uy, cz3+rz+uz),
                (cx3-rx+ux, cy3-ry+uy, cz3-rz+uz),
            ]
            uvs = [(0,0),(1,0),(1,1),(0,1)]
            bkt = verts_by_tex.setdefault(tex, [])
            for a, b, c in [(0,1,2),(0,2,3)]:
                for vi in (a, b, c):
                    p = corners[vi]; u = uvs[vi]
                    bkt.extend([p[0],p[1],p[2], u[0],u[1], sr,sg,sb,alpha])

        if not verts_by_tex: return
        prog = self._prog_sprite
        glUseProgram(prog)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_proj"), 1, GL_TRUE, self._proj)
        glUniformMatrix4fv(glGetUniformLocation(prog, "u_view"), 1, GL_TRUE, view)
        glUniform1i(glGetUniformLocation(prog, "u_tex"), 0)
        glActiveTexture(GL_TEXTURE0)
        glBindVertexArray(self._sprite_vao)
        for tex, verts in verts_by_tex.items():
            arr = np.array(verts, dtype=np.float32)
            glBindTexture(GL_TEXTURE_2D, tex)
            _upload_vbo(self._sprite_vbo, arr, dynamic=True)
            glBindBuffer(GL_ARRAY_BUFFER, self._sprite_vbo)
            _bind_attribs(_SPRITE_STRIDE, _SPRITE_ATTRIBS)
            glDrawArrays(GL_TRIANGLES, 0, arr.size // 9)
        glBindVertexArray(0)
        glUseProgram(0)

    # ── Spider mesh ───────────────────────────────────────────────────────────

    def _load_mesh(self, filename: str) -> list[tuple[float,float,float]] | None:
        path = Path(__file__).resolve().parent.parent / "assets" / "models" / filename
        if not path.exists(): return None
        verts: list[tuple[float,float,float]] = []
        faces: list[list[int]] = []
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("v "):
                    p = line.strip().split()
                    if len(p) >= 4:
                        verts.append((float(p[1]), float(p[2]), float(p[3])))
                elif line.startswith("f "):
                    parts = line.strip().split()[1:]
                    fidx = []; bad = False
                    for part in parts:
                        t = part.split("/")[0]
                        if not t: bad = True; break
                        idx = int(t); idx = len(verts)+idx if idx < 0 else idx-1
                        if not (0 <= idx < len(verts)): bad = True; break
                        fidx.append(idx)
                    if not bad and len(fidx) >= 3: faces.append(fidx)
        except OSError:
            return None
        if not verts or not faces: return None
        xs=[v[0] for v in verts]; ys=[v[1] for v in verts]; zs=[v[2] for v in verts]
        cx=(min(xs)+max(xs))/2; cz=(min(zs)+max(zs))/2; my=min(ys)
        sc = 0.9 / max(0.001, max(ys)-my)
        def n(v): return ((v[0]-cx)*sc, (v[1]-my)*sc, (v[2]-cz)*sc)
        mesh: list[tuple[float,float,float]] = []
        for face in faces:
            b = face[0]
            for i in range(1, len(face)-1):
                mesh.append(n(verts[b])); mesh.append(n(verts[face[i]])); mesh.append(n(verts[face[i+1]]))
        return mesh

    @staticmethod
    def _predeform_spider(mesh: list[tuple[float,float,float]]) -> np.ndarray:
        result: list[float] = []
        for vx, vy, vz in mesh:
            r = math.hypot(vx, vz)
            if vy > 0.55:
                vx*=1.32; vz*=1.32; vy*=1.08
            elif vy > 0.25:
                vx*=0.82; vz*=0.82; vy*=0.98
            else:
                if r > 0.25: vx*=1.35; vz*=1.35; vy*=1.08
                else:        vx*=0.9;  vz*=0.9
            result.extend([vx, vy, vz])
        return np.array(result, dtype=np.float32).reshape(-1, 3)

    def _draw_mesh_spiders(self, sprites: list, view: np.ndarray,
                           cam: tuple, cam_angle: float) -> None:
        if self._spider_mesh_deformed is None: return
        mesh = self._spider_mesh_deformed
        cx, _, cz = cam; t = time.perf_counter()
        right = np.array([-math.sin(cam_angle), 0.0, math.cos(cam_angle)], dtype=np.float32)
        verts: list[float] = []

        for sp in sprites:
            tid = str(getattr(sp, "texture_id", ""))
            if not (tid.startswith("spider") or tid.startswith("enemy_spider_boss")): continue
            if not getattr(sp, "alive", True) and not getattr(sp, "render_when_dead", False): continue
            dist = math.hypot(sp.x - cx, sp.y - cz)
            shade, tr, tg, tb = self._calc_light_color(sp.x, sp.y)
            shade = min(1.0, shade)
            if "hurt"   in tid: r,g,b = 0.45*shade*tr, 0.10*shade*tg, 0.10*shade*tb
            elif "attack" in tid: r,g,b = 0.24*shade*tr, 0.14*shade*tg, 0.10*shade*tb
            else:                 r,g,b = 0.10*shade*tr, 0.10*shade*tg, 0.12*shade*tb

            bob     = math.sin(t*2.0 + sp.x + sp.y) * 0.06
            sway    = math.sin(t*1.3 + sp.x*0.3) * 2.8
            breathe = 1.0 + math.sin(t*2.2 + sp.x*0.2) * 0.06
            yaw     = math.atan2(cx - sp.x, cz - sp.y) + math.radians(sway)
            scale   = sp.scale * 0.9 * breathe

            model = (_translation(sp.x, -0.06 + bob, sp.y)
                     @ _rotation_y(yaw)
                     @ _scale_uniform(scale))

            if dist > 12.0:
                # Far LOD: dark billboard
                h2, w2 = 0.45, 0.3
                center = np.array([sp.x, 0.45, sp.y], dtype=np.float32)
                rx = right * w2; uy = np.array([0.0, h2, 0.0], dtype=np.float32)
                pts = [center-rx-uy, center+rx-uy, center+rx+uy, center-rx+uy]
                for a, b_i, c in [(0,1,2),(0,2,3)]:
                    for vi in (a, b_i, c):
                        p = pts[vi]; verts.extend([p[0],p[1],p[2], r*0.08,g*0.08,b*0.09,1.0])
                continue

            ones = np.ones((len(mesh), 1), dtype=np.float32)
            pts_h = np.hstack([mesh, ones])
            world_pts = (model @ pts_h.T).T[:, :3]
            for wx, wy, wz in world_pts:
                verts.extend([wx, wy, wz, r, g, b, 1.0])

            # Eyes
            eye_local = np.array([[-0.17,0.64,0.20,1.0],[0.17,0.64,0.20,1.0]], dtype=np.float32)
            eye_world = (model @ eye_local.T).T[:, :3]
            es = 0.065
            for ew in eye_world:
                ex, ey, ez = float(ew[0]), float(ew[1]), float(ew[2])
                fx = float(right[0])*es; fz = float(right[2])*es; fy = es
                for px, py, pz in [
                    (ex-fx,ey-fy,ez-fz),(ex+fx,ey-fy,ez+fz),(ex+fx,ey+fy,ez+fz),
                    (ex-fx,ey-fy,ez-fz),(ex+fx,ey+fy,ez+fz),(ex-fx,ey+fy,ez-fz),
                ]:
                    verts.extend([px, py, pz, 1.0, 0.1, 0.1, 1.0])

        if verts:
            self._draw_color_verts(np.array(verts, dtype=np.float32), view)

    # ── Particles ─────────────────────────────────────────────────────────────

    def draw_particles(self, particles: Iterable[object],
                       cam_pos: tuple, cam_angle: float) -> None:
        cx, cy, cz = cam_pos
        right = (-math.sin(cam_angle), 0.0, math.cos(cam_angle))
        verts: list[float] = []
        for p in sorted(particles, key=lambda p: math.hypot(p.x-cx, p.z-cz), reverse=True):
            if p.a <= 0.01: continue
            dist = math.hypot(p.x-cx, p.z-cz)
            shade, tr, tg, tb = self._calc_light_color(p.x, p.z)
            shade = min(1.0, shade * (self.ambient + max(0.0, 1.0-dist/max(0.01,self.light_radius))**2 * LIGHT_INTENSITY))
            r = min(1.0, p.r*shade*tr); g = min(1.0, p.g*shade*tg); b = min(1.0, p.b*shade*tb)
            size = p.size
            rx, rz = right[0]*size, right[2]*size
            x, y, z = p.x, p.y, p.z
            corners = [
                (x-rx-0, y-size, z-rz-0),
                (x+rx-0, y-size, z+rz-0),
                (x+rx+0, y+size, z+rz+0),
                (x-rx+0, y+size, z-rz+0),
            ]
            for a, b_i, c in [(0,1,2),(0,2,3)]:
                for vi in (a, b_i, c):
                    pt = corners[vi]; verts.extend([pt[0],pt[1],pt[2], r,g,b, p.a])
        if not verts: return
        eye    = np.array([cx, cy, cz], dtype=np.float32)
        target = np.array([cx+math.cos(cam_angle), cy, cz+math.sin(cam_angle)], dtype=np.float32)
        view   = _look_at(eye, target, np.array([0.0,1.0,0.0], dtype=np.float32))
        self._draw_color_verts(np.array(verts, dtype=np.float32), view)

    # ── Overlay (HUD) ─────────────────────────────────────────────────────────

    def draw_overlay(self, surface: pygame.Surface) -> None:
        if not self.overlay_tex: return
        data = pygame.image.tostring(surface, "RGBA", True)
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glViewport(0, 0, self.width, self.height)
        glBindTexture(GL_TEXTURE_2D, self.overlay_tex)
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, self.width, self.height,
                        GL_RGBA, GL_UNSIGNED_BYTE, data)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        prog = self._prog_overlay
        glUseProgram(prog)
        glUniform1i(glGetUniformLocation(prog, "u_tex"), 0)
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.overlay_tex)
        glBindVertexArray(self._quad_vao)
        glDrawArrays(GL_TRIANGLES, 0, 6)
        glBindVertexArray(0); glUseProgram(0)
        glEnable(GL_DEPTH_TEST)

    def clear_frame(self) -> None:
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glViewport(0, 0, self.width, self.height)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

    def get_debug_snapshot(self) -> dict[str, object]:
        return {
            "resolution": f"{self.width}x{self.height}",
            "theme": self.visual_theme,
            "lights": len(self.lights),
            "fog": f"{self.fog_near:.1f}-{self.fog_far:.1f}" if FOG_ENABLED else "off",
            "bloom": "on" if BLOOM_ENABLED else "off",
            "spider_pipeline": "mesh" if self._spider_mesh_deformed is not None else "sprite",
            "fbo_scene": bool(self._fbo_scene and self._tex_scene and self._rbo_scene),
            "fbo_bloom": bool(all(self._fbo_bloom) and all(self._tex_bloom)),
        }

    # ── Post-FX ───────────────────────────────────────────────────────────────

    def draw_postfx(self, damage_flash: float, vignette: bool = True,
                    bullet_time_strength: float = 0.0) -> None:
        """Bloom pipeline + composite: bright-pass → blur x3 → composite to screen."""
        hw = max(1, self.width  // 2)
        hh = max(1, self.height // 2)
        t  = float(time.perf_counter())
        bt = max(0.0, min(1.0, bullet_time_strength))

        glDisable(GL_DEPTH_TEST)
        glDisable(GL_BLEND)

        # 1. Bright-pass extraction  (scene → bloom[0], half-res)
        glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_bloom[0])
        glViewport(0, 0, hw, hh)
        prog = self._prog_bright
        glUseProgram(prog)
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self._tex_scene)
        glUniform1i(glGetUniformLocation(prog, "u_scene"), 0)
        glUniform1f(glGetUniformLocation(prog, "u_threshold"), 0.72)
        glBindVertexArray(self._quad_vao)
        glDrawArrays(GL_TRIANGLES, 0, 6)

        # 2. Ping-pong Gaussian blur  (3 iterations)
        prog = self._prog_blur
        glUseProgram(prog)
        glUniform1i(glGetUniformLocation(prog, "u_tex"), 0)
        for _ in range(3):
            glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_bloom[1])
            glBindTexture(GL_TEXTURE_2D, self._tex_bloom[0])
            glUniform2f(glGetUniformLocation(prog, "u_dir"), 1.0 / hw, 0.0)
            glDrawArrays(GL_TRIANGLES, 0, 6)
            glBindFramebuffer(GL_FRAMEBUFFER, self._fbo_bloom[0])
            glBindTexture(GL_TEXTURE_2D, self._tex_bloom[1])
            glUniform2f(glGetUniformLocation(prog, "u_dir"), 0.0, 1.0 / hh)
            glDrawArrays(GL_TRIANGLES, 0, 6)

        # 3. Composite to default framebuffer
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glViewport(0, 0, self.width, self.height)
        prog = self._prog_composite
        glUseProgram(prog)
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self._tex_scene)
        glUniform1i(glGetUniformLocation(prog, "u_scene"), 0)
        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self._tex_bloom[0])
        glUniform1i(glGetUniformLocation(prog, "u_bloom"), 1)
        glUniform1f(glGetUniformLocation(prog, "u_bloom_strength"),
                    BLOOM_STRENGTH * 0.9 if BLOOM_ENABLED else 0.0)
        glUniform1f(glGetUniformLocation(prog, "u_vignette_strength"),
                    VIGNETTE_STRENGTH if (vignette and VIGNETTE_ENABLED) else 0.0)
        glUniform1f(glGetUniformLocation(prog, "u_damage_flash"),
                    max(0.0, min(1.0, damage_flash)) * DAMAGE_FLASH_STRENGTH)
        glUniform1f(glGetUniformLocation(prog, "u_bullet_time"), bt)
        glUniform1f(glGetUniformLocation(prog, "u_time"), t)
        glUniform1f(glGetUniformLocation(prog, "u_chroma"), 0.003 + bt * 0.006)
        glBindVertexArray(self._quad_vao)
        glDrawArrays(GL_TRIANGLES, 0, 6)
        glBindVertexArray(0)
        glUseProgram(0)
        glEnable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        glActiveTexture(GL_TEXTURE0)

    def draw_emissive_bloom(self) -> None:
        # Bloom is now handled inside draw_postfx; kept for API compatibility.
        pass
