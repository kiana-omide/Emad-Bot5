from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdminSettingStates(StatesGroup):
    waiting_setting_value = State()
    waiting_order_search = State()
