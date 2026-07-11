"""Implementations of the actions the agent can request on the controlled
machine: screenshots, mouse/keyboard control, and (optionally) shell
commands.

This module intentionally has no dependency on the server code - it only
needs to be able to run on the machine that should be controlled.
"""

from __future__ import annotations

import base64
import io
import platform
import subprocess
import time
from typing import Any, Dict, Tuple

import pyautogui

# Moving the mouse to a screen corner is a common "panic button" in
# pyautogui; disable it since the agent legitimately needs to reach every
# corner of the screen.
pyautogui.FAILSAFE = False

_KEY_ALIASES = {
    "return": "enter",
    "super": {"Windows": "win", "Darwin": "command"}.get(platform.system(), "super"),
    "win": {"Darwin": "command"}.get(platform.system(), "win"),
    "cmd": "command" if platform.system() == "Darwin" else "win",
}


def _translate_key(key: str) -> str:
    return _KEY_ALIASES.get(key.lower(), key)


def _scale_factors(display_width: int, display_height: int) -> Tuple[float, float]:
    screen_width, screen_height = pyautogui.size()
    return screen_width / display_width, screen_height / display_height


def _to_screen_coordinates(coordinate, scale_x: float, scale_y: float) -> Tuple[int, int]:
    x, y = coordinate
    return int(round(x * scale_x)), int(round(y * scale_y))


def take_screenshot(display_width: int, display_height: int) -> str:
    image = pyautogui.screenshot()
    if image.size != (display_width, display_height):
        image = image.resize((display_width, display_height))

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def execute_action(action: Dict[str, Any], display_width: int, display_height: int) -> Dict[str, Any]:
    """Execute a single Anthropic "computer" tool action.

    ``action`` follows the same input schema Claude produces for the
    computer-use tool, e.g. ``{"action": "left_click", "coordinate": [x, y]}``.
    """
    name = action.get("action")
    coordinate = action.get("coordinate")
    text = action.get("text")
    scale_x, scale_y = _scale_factors(display_width, display_height)

    def to_screen(coord):
        return _to_screen_coordinates(coord, scale_x, scale_y)

    if name == "screenshot":
        return {"image_base64": take_screenshot(display_width, display_height)}

    if name == "cursor_position":
        x, y = pyautogui.position()
        return {"x": int(round(x / scale_x)), "y": int(round(y / scale_y))}

    if name == "mouse_move":
        pyautogui.moveTo(*to_screen(coordinate))
        return {}

    if name == "left_click":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        pyautogui.click(button="left")
        return {}

    if name == "right_click":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        pyautogui.click(button="right")
        return {}

    if name == "middle_click":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        pyautogui.click(button="middle")
        return {}

    if name == "double_click":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        pyautogui.doubleClick()
        return {}

    if name == "triple_click":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        pyautogui.tripleClick()
        return {}

    if name == "left_click_drag":
        start_coordinate = action.get("start_coordinate")
        if start_coordinate:
            pyautogui.moveTo(*to_screen(start_coordinate))
        pyautogui.dragTo(*to_screen(coordinate), button="left", duration=0.3)
        return {}

    if name == "key":
        keys = [_translate_key(part) for part in text.split("+")]
        pyautogui.hotkey(*keys)
        return {}

    if name == "hold_key":
        duration = float(action.get("duration", 1))
        keys = [_translate_key(part) for part in text.split("+")]
        for key in keys:
            pyautogui.keyDown(key)
        time.sleep(duration)
        for key in reversed(keys):
            pyautogui.keyUp(key)
        return {}

    if name == "type":
        pyautogui.typewrite(text, interval=0.02)
        return {}

    if name == "scroll":
        if coordinate:
            pyautogui.moveTo(*to_screen(coordinate))
        direction = action.get("scroll_direction", "down")
        amount = int(action.get("scroll_amount", 3))
        if direction == "up":
            pyautogui.scroll(amount)
        elif direction == "down":
            pyautogui.scroll(-amount)
        elif direction == "left":
            pyautogui.hscroll(-amount)
        elif direction == "right":
            pyautogui.hscroll(amount)
        return {}

    if name == "wait":
        time.sleep(float(action.get("duration", 1)))
        return {}

    raise ValueError(f"Unsupported computer action: {name!r}")


def execute_bash(command: str, timeout: float = 60.0) -> Dict[str, Any]:
    """Execute a shell command on the controlled machine.

    Only invoked when ``ENABLE_SHELL_TOOL=true`` on the server, since this is
    the single riskiest capability exposed to the agent.
    """
    try:
        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "stdout": completed.stdout[-8000:],
            "stderr": completed.stderr[-8000:],
            "exit_code": completed.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Command timed out", "exit_code": -1}
