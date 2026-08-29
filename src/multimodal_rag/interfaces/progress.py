from typing import Callable

ProgressCallback = Callable[[str, str, dict | None], None]
"""Callback signature: (step_name, status, data). status: pending|running|completed|failed"""
