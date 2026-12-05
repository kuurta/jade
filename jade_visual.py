# jade_visual.py
# Stage 6 — transparent Windows desktop companion window
# Uses per-pixel alpha (UpdateLayeredWindow), so there is no pink colour-key fringe.
# Requires pygame >= 2.1.4 (for Surface.premul_alpha).

from __future__ import annotations

import ctypes
import json
import math
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pygame


# ── Settings ─────────────────────────────────────────────────────────────────

WINDOW_SIZE = (560, 560)
FPS = 60

# Set a specific file only if automatic image detection chooses the wrong one.
# Example: IMAGE_PATH = "avatar/jade_crystal.png"
IMAGE_PATH = None

EMOTION_FILE = "jade_emotion.json"

# Set this to False only if Windows transparency causes a problem.
USE_TRANSPARENT_WINDOW = True

# Used only in fallback mode.
FALLBACK_BACKGROUND = (10, 12, 16)

# How strong the outer glow is (alpha multiplier). Raise for a brighter aura.
GLOW_ALPHA = 60


# ── Windows layered-window support ───────────────────────────────────────────

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_NOZORDER = 0x0004
HWND_TOPMOST = -1

ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class LayeredCanvas:
    """Pushes an RGBA pygame surface to a window with true per-pixel alpha."""

    def __init__(self, hwnd: int, size: tuple[int, int]) -> None:
        self.hwnd = hwnd
        self.size = size

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        user32.GetDC.restype = ctypes.c_void_p
        user32.GetDC.argtypes = [ctypes.c_void_p]
        gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
        gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
        gdi32.CreateDIBSection.restype = ctypes.c_void_p
        gdi32.CreateDIBSection.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_void_p,
            ctypes.c_uint,
        ]
        gdi32.SelectObject.restype = ctypes.c_void_p
        gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        user32.UpdateLayeredWindow.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(POINT),
            ctypes.POINTER(SIZE),
            ctypes.c_void_p,
            ctypes.POINTER(POINT),
            wintypes.DWORD,
            ctypes.POINTER(BLENDFUNCTION),
            wintypes.DWORD,
        ]

        self.user32 = user32
        self.screen_dc = user32.GetDC(None)
        self.mem_dc = gdi32.CreateCompatibleDC(self.screen_dc)

        header = BITMAPINFOHEADER()
        header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        header.biWidth = size[0]
        header.biHeight = -size[1]  # negative = top-down rows
        header.biPlanes = 1
        header.biBitCount = 32
        header.biCompression = 0  # BI_RGB

        bits = ctypes.c_void_p()
        self.bitmap = gdi32.CreateDIBSection(
            self.screen_dc, ctypes.byref(header), 0, ctypes.byref(bits), None, 0
        )
        if not self.bitmap or not bits.value:
            raise OSError("Could not create the layered-window bitmap.")

        gdi32.SelectObject(self.mem_dc, self.bitmap)
        self.bits = bits
        self.byte_count = size[0] * size[1] * 4

        self.blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        self.src_point = POINT(0, 0)
        self.win_size = SIZE(size[0], size[1])

    def update(self, surface: pygame.Surface) -> None:
        # Windows wants premultiplied BGRA.
        premultiplied = surface.premul_alpha()
        data = pygame.image.tobytes(premultiplied, "BGRA")
        ctypes.memmove(self.bits, data, self.byte_count)

        self.user32.UpdateLayeredWindow(
            self.hwnd,
            self.screen_dc,
            None,  # keep the current window position
            ctypes.byref(self.win_size),
            self.mem_dc,
            ctypes.byref(self.src_point),
            0,
            ctypes.byref(self.blend),
            ULW_ALPHA,
        )


def make_window_layered(hwnd: int) -> LayeredCanvas | None:
    if not USE_TRANSPARENT_WINDOW or sys.platform != "win32":
        return None

    try:
        user32 = ctypes.windll.user32
        current_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)

        user32.SetWindowLongW(
            hwnd,
            GWL_EXSTYLE,
            current_style | WS_EX_LAYERED | WS_EX_TOOLWINDOW,
        )

        canvas = LayeredCanvas(hwnd, WINDOW_SIZE)

        user32.SetWindowPos(
            hwnd,
            HWND_TOPMOST,
            0,
            0,
            0,
            0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE,
        )
        return canvas

    except (AttributeError, OSError):
        return None


def get_cursor_position() -> tuple[int, int]:
    point = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def get_window_position(hwnd: int) -> tuple[int, int]:
    rect = RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top


def move_window(hwnd: int, x: int, y: int) -> None:
    ctypes.windll.user32.SetWindowPos(
        hwnd,
        0,
        x,
        y,
        0,
        0,
        SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
    )


def left_button_down() -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000)


def right_button_down() -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000)


# ── Jade image and emotion helpers ───────────────────────────────────────────

ROOT = Path(__file__).resolve().parent
AVATAR_DIR = ROOT / "avatar"
EMOTION_PATH = ROOT / EMOTION_FILE


def find_crystal_image() -> Path:
    if IMAGE_PATH:
        image = ROOT / IMAGE_PATH
        if image.is_file():
            return image
        raise FileNotFoundError(f"Could not find IMAGE_PATH: {image}")

    preferred_names = (
        "jade_crystal.png",
        "jade.png",
        "crystal.png",
        "avatar.png",
    )

    for name in preferred_names:
        image = AVATAR_DIR / name
        if image.is_file():
            return image

    available_images = sorted(AVATAR_DIR.glob("*.png"))
    if available_images:
        return available_images[0]

    raise FileNotFoundError("No PNG image was found in the avatar folder.")


EMOTION_ALIASES = {
    "joy": "happy",
    "excited": "happy",
    "love": "happy",
    "affectionate": "happy",
    "calm": "neutral",
    "relaxed": "neutral",
    "thinking": "curious",
    "confused": "curious",
    "upset": "sad",
}


# These colours affect only Jade's outer glow—not the crystal image itself.
EMOTIONS = {
    "neutral": {
        "glow": (82, 224, 190),
        "strength": 0.30,
        "scale": 1.00,
        "rotation": 1.0,
    },
    "happy": {
        "glow": (125, 255, 183),
        "strength": 0.58,
        "scale": 1.04,
        "rotation": 2.0,
    },
    "sad": {
        "glow": (92, 142, 255),
        "strength": 0.22,
        "scale": 0.96,
        "rotation": 0.5,
    },
    "curious": {
        "glow": (186, 130, 255),
        "strength": 0.45,
        "scale": 1.01,
        "rotation": 2.8,
    },
    "angry": {
        "glow": (255, 99, 99),
        "strength": 0.46,
        "scale": 1.03,
        "rotation": 3.5,
    },
}


def read_emotion() -> str:
    try:
        data = json.loads(EMOTION_PATH.read_text(encoding="utf-8"))

        if isinstance(data, str):
            emotion = data
        else:
            emotion = data.get("emotion", data.get("current_emotion", "neutral"))

        emotion = str(emotion).strip().lower()
        emotion = EMOTION_ALIASES.get(emotion, emotion)

        return emotion if emotion in EMOTIONS else "neutral"

    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return "neutral"


def lerp(start: float, end: float, amount: float) -> float:
    return start + (end - start) * amount


def lerp_colour(
    start: tuple[int, int, int],
    end: tuple[int, int, int],
    amount: float,
) -> tuple[int, int, int]:
    return tuple(round(lerp(a, b, amount)) for a, b in zip(start, end))


def is_visible_pixel(sprite: pygame.Surface, rect: pygame.Rect, position) -> bool:
    if not rect.collidepoint(position):
        return False

    x = position[0] - rect.left
    y = position[1] - rect.top
    return sprite.get_at((x, y)).a > 20


def create_glow(
    size: tuple[int, int],
    centre: tuple[int, int],
    colour: tuple[int, int, int],
    strength: float,
) -> pygame.Surface:
    glow = pygame.Surface(size, pygame.SRCALPHA)
    radius = int(125 + strength * 105)

    # Drawn from the outside in; each ring overwrites the one before it,
    # which gives a smooth fade to fully transparent at the edge.
    for current_radius in range(radius, 10, -4):
        progress = current_radius / radius
        alpha = int((1.0 - progress) ** 2 * GLOW_ALPHA * strength)
        pygame.draw.circle(glow, (*colour, alpha), centre, current_radius)

    return glow


# ── Main visual loop ─────────────────────────────────────────────────────────

def main() -> None:
    pygame.init()
    pygame.display.set_caption("Jade")

    screen = pygame.display.set_mode(WINDOW_SIZE, pygame.NOFRAME)
    hwnd = pygame.display.get_wm_info()["window"]

    layered = make_window_layered(hwnd)
    transparent_active = layered is not None

    if transparent_active:
        print("Jade visual: transparent desktop window enabled.")
    else:
        print("Jade visual: normal-window fallback enabled.")

    image_path = find_crystal_image()
    original = pygame.image.load(str(image_path)).convert_alpha()

    max_dimension = 390
    image_width, image_height = original.get_size()
    fit_scale = min(max_dimension / image_width, max_dimension / image_height)

    base_sprite = pygame.transform.smoothscale(
        original,
        (
            max(1, int(image_width * fit_scale)),
            max(1, int(image_height * fit_scale)),
        ),
    )

    # Off-screen canvas with a real alpha channel.
    canvas = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)

    print(f"Jade visual: using {image_path.name}")
    print("Drag Jade to move her. Press Esc or right-click Jade to close.")

    clock = pygame.time.Clock()
    running = True
    dragging = False
    drag_offset = (0, 0)
    prev_left = False
    prev_right = False

    last_emotion_check = 0.0
    target_emotion = "neutral"

    current_colour = EMOTIONS["neutral"]["glow"]
    current_strength = EMOTIONS["neutral"]["strength"]
    current_scale = EMOTIONS["neutral"]["scale"]
    current_rotation = EMOTIONS["neutral"]["rotation"]

    visible_sprite = base_sprite
    visible_rect = visible_sprite.get_rect(
        center=(WINDOW_SIZE[0] // 2, WINDOW_SIZE[1] // 2)
    )

    while running:
        now = time.perf_counter()

        if now - last_emotion_check >= 0.20:
            target_emotion = read_emotion()
            last_emotion_check = now

        target = EMOTIONS[target_emotion]
        transition = min(1.0, clock.get_time() / 1000.0 * 4.5)

        current_colour = lerp_colour(current_colour, target["glow"], transition)
        current_strength = lerp(current_strength, target["strength"], transition)
        current_scale = lerp(current_scale, target["scale"], transition)
        current_rotation = lerp(current_rotation, target["rotation"], transition)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        # Mouse handling polls Windows directly instead of using pygame mouse
        # events, which layered windows don't reliably receive.
        left_now = left_button_down()
        right_now = right_button_down()
        cursor_x, cursor_y = get_cursor_position()
        window_x, window_y = get_window_position(hwnd)
        local_pos = (cursor_x - window_x, cursor_y - window_y)

        if right_now and not prev_right:
            if is_visible_pixel(visible_sprite, visible_rect, local_pos):
                running = False

        if left_now and not prev_left:
            if is_visible_pixel(visible_sprite, visible_rect, local_pos):
                drag_offset = local_pos
                dragging = True

        prev_left = left_now
        prev_right = right_now

        if dragging:
            if left_now:
                cursor_x, cursor_y = get_cursor_position()
                move_window(
                    hwnd,
                    cursor_x - drag_offset[0],
                    cursor_y - drag_offset[1],
                )
            else:
                dragging = False

        # Breathing, gentle movement, and emotion-based motion.
        breath = 1.0 + 0.025 * math.sin(now * 2.0 * math.pi / 3.8)
        emotional_pulse = 1.0 + (0.010 * current_strength) * math.sin(now * 5.0)

        scale = breath * emotional_pulse * current_scale
        sway_x = int(math.sin(now * 2.0 * math.pi / 5.2) * 13)
        sway_y = int(math.sin(now * 2.0 * math.pi / 3.8) * 4)
        angle = math.sin(now * 2.0 * math.pi / 6.3) * current_rotation

        # Jade's original image is intentionally never colour-tinted.
        visible_sprite = pygame.transform.rotozoom(base_sprite, angle, scale)
        visible_rect = visible_sprite.get_rect(
            center=(
                WINDOW_SIZE[0] // 2 + sway_x,
                WINDOW_SIZE[1] // 2 + sway_y,
            )
        )

        # Only the aura changes colour with emotion.
        glow = create_glow(
            WINDOW_SIZE,
            visible_rect.center,
            current_colour,
            current_strength,
        )

        if transparent_active:
            canvas.fill((0, 0, 0, 0))
            canvas.blit(glow, (0, 0))
            canvas.blit(visible_sprite, visible_rect)
            layered.update(canvas)
        else:
            screen.fill(FALLBACK_BACKGROUND)
            screen.blit(glow, (0, 0))
            screen.blit(visible_sprite, visible_rect)
            pygame.display.flip()

        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()