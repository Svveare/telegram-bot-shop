from __future__ import annotations

import html

CURRENCY_SUFFIX = "Б"


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def money(value: float) -> str:
    v = round(float(value), 2)
    if v == int(v):
        return str(int(v))
    return f"{v:.2f}".rstrip("0").rstrip(".")


def price_line_html(price: float, old_price: float | None) -> str:
    p = money(price)
    if old_price is not None and float(old_price) > float(price):
        o = money(old_price)
        return f"<s>{esc(o)}{CURRENCY_SUFFIX}</s>  <b>{esc(p)}{CURRENCY_SUFFIX}</b>"
    return f"<b>{esc(p)}{CURRENCY_SUFFIX}</b>"


def product_caption(product: dict, bogo: dict | None = None, percent: dict | None = None) -> str:
    name = esc(str(product["name"]))
    desc = esc(str(product.get("description") or "").strip())
    price_block = price_line_html(float(product["price"]), product.get("old_price"))

    lines = [f"⚡️ <b>{name}</b>"]
    if desc:
        lines.append("")
        lines.append(desc)
    lines.append("")
    lines.append(f"💰 {price_block}")

    extras: list[str] = []
    if bogo and bogo.get("buy_qty") and bogo.get("pay_qty"):
        t = esc(str(bogo.get("title") or "Акция"))
        bq = int(bogo["buy_qty"])
        pq = int(bogo["pay_qty"])
        body = (bogo.get("body") or "").strip()
        extras.append(f"🎁 <b>{t}</b>: за {bq} шт. платите как за {pq} шт.")
        if body:
            extras.append(esc(body))
    if percent and percent.get("percent_off"):
        po = float(percent["percent_off"])
        ttl = esc(str(percent.get("title") or "Скидка"))
        extras.append(f"📉 <b>{ttl}</b>: −{money(po)}% к цене в корзине")

    if extras:
        lines.append("")
        lines.extend(extras)
    return "\n".join(lines)


async def cart_subtotal_for_line(product_id: int, price: float, qty: int) -> float:
    from database import storage

    bogo = await storage.get_bogo_for_product(product_id)
    pct = await storage.get_percent_promo_for_product(product_id)
    return storage.compute_line_total(price, qty, bogo, pct)
