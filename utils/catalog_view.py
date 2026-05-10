from __future__ import annotations

from database import storage
from utils.formatting import esc


async def catalog_text_and_categories() -> tuple[str, list[dict]]:
    banners = await storage.list_banner_promotions()
    categories = await storage.list_categories()
    lines: list[str] = [
        "🛍 <b>Наш каталог</b>",
        "",
        "Листайте товары стрелками, меняйте количество в корзине кнопками <b>±</b>, оформляйте через раздел корзины.",
    ]
    if banners:
        lines.append("")
        lines.append("🔥 <b>Сейчас в магазине</b>")
        for b in banners:
            bt = esc(str(b.get("title") or "").strip())
            body = esc(str(b.get("body") or "").strip())
            if body:
                lines.append(f"• <b>{bt}</b>")
                lines.append(f"  <i>{body}</i>")
            else:
                lines.append(f"• <b>{bt}</b>")
    lines.extend(["", "<b>Категории</b>", "Выберите кнопку ниже 👇"])
    return "\n".join(lines), categories
