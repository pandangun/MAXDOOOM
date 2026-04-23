Expected first-person weapon sprite paths:

assets/weapons/pistol/pistol_idle.png
assets/weapons/pistol/pistol_fire_1.png
assets/weapons/pistol/pistol_fire_2.png
assets/weapons/pistol/pistol_switch_in.png
assets/weapons/pistol/pistol_switch_out.png
assets/weapons/shotgun/shotgun_idle.png
assets/weapons/shotgun/shotgun_fire_1.png
assets/weapons/shotgun/shotgun_fire_2.png
assets/weapons/shotgun/shotgun_pump_1.png
assets/weapons/shotgun/shotgun_pump_2.png
assets/weapons/shotgun/shotgun_switch_in.png
assets/weapons/shotgun/shotgun_switch_out.png
assets/weapons/plasma/plasma_idle_0.png
assets/weapons/plasma/plasma_idle_1.png
assets/weapons/plasma/plasma_idle_2.png
assets/weapons/plasma/plasma_idle_3.png
assets/weapons/plasma/plasma_fire_0.png
assets/weapons/plasma/plasma_fire_1.png
assets/weapons/plasma/plasma_fire_2.png
assets/weapons/plasma/plasma_fire_3.png
assets/weapons/plasma/plasma_switch_in.png
assets/weapons/plasma/plasma_switch_out.png
assets/weapons/plasma/plasma_glow_mask.png
assets/weapons/common/muzzle_flash_small.png
assets/weapons/common/muzzle_flash_large.png

Notes:
- Missing pistol fire/switch frames fall back to idle automatically.
- Missing shotgun fire/pump/switch frames also fall back safely.
- Missing plasma idle/fire/switch frames also fall back safely.
- Missing plasma_glow_mask.png simply disables the extra emissive overlay.
- Missing muzzle flash falls back to the built-in procedural flash.
- PNGs should have transparent background.
