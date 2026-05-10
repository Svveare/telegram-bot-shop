from aiogram.fsm.state import State, StatesGroup


class AdminProductStates(StatesGroup):
    name = State()
    description = State()
    price = State()
    old_price = State()
    photo = State()


class EditField(StatesGroup):
    awaiting = State()


class PromoBannerStates(StatesGroup):
    title = State()
    body = State()


class PromoBogoStates(StatesGroup):
    title = State()
    buy_qty = State()
    pay_qty = State()


class PromoPercentStates(StatesGroup):
    percent = State()
    title = State()


class EditProductPhotoState(StatesGroup):
    wait_photo = State()
