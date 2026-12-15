from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class PlanCreateStates(StatesGroup):
    waiting_name = State()
    waiting_traffic_gb = State()
    waiting_duration_days = State()
    waiting_price_stars = State()
    waiting_group_selection = State()


class PlanEditStates(StatesGroup):
    waiting_new_value = State()
