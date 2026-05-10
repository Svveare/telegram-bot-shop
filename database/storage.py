"""JSON-backed catalog + promotions; cart persisted separately. No SQLite."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from config import BASE_DIR, CARTS_PATH, CATALOG_PATH

_lock = asyncio.Lock()
_catalog: dict[str, Any] | None = None
_carts: dict[str, dict[str, int]] | None = None

_MISSING = object()

_SEED_PRODUCTS: dict[str, tuple[str, list[dict[str, Any]]]] = {
    "redbull": (
        "Red Bull",
        [
            {"name": "Red Bull Classic (0.33л)", "price": 6.0, "desc": "Оригинал", "photo": "images/redbull_classic.jpg"},
            {"name": "Red Bull Classic (0.25л)", "price": 5.0, "desc": "Оригинал", "photo": "images/redbull_classic.jpg"},
            {"name": "Red Bull Sugarfree", "price": 5.0, "desc": "Без сахара", "photo": "images/redbull_sugarfree.jpg"},
            {"name": "Red Bull Blueberry", "price": 5.0, "desc": "Черника", "photo": "images/redbull_blueberry.jpg"},
            {"name": "Red Bull Watermelon", "price": 5.0, "desc": "Арбуз", "photo": "images/redbull_watermelon.jpg"},
        ],
    ),
    "dynamite": (
        "Dynamite Energy",
        [
            {"name": "Dynamite Original (bottle)", "price": 4.0, "desc": "Классический вкус", "photo": "images/dynamite_original_bottle.jpg"},
            {"name": "Dynamite Energy (bottle)", "price": 4.0, "desc": "Сильная энергия", "photo": "images/dynamite_energy_bottle.jpg"},
            {"name": "Dynamite Blueberry (bottle)", "price": 4.0, "desc": "Черника", "photo": "images/dynamite_blueberry_bottle.jpg"},
            {"name": "Dynamite Cherry (bottle)", "price": 4.0, "desc": "Вишня", "photo": "images/dynamite_cherry_bottle.jpg"},
            {"name": "Dynamite Passion Star", "price": 3.5, "desc": "Экзотический вкус маракуйи", "photo": "images/dynamite_passion.jpg"},
            {"name": "Dynamite Mojito", "price": 3.5, "desc": "Освежающий мохито", "photo": "images/dynamite_mojito.jpg"},
            {"name": "Dynamite Game", "price": 3.5, "desc": "Геймерский вкус", "photo": "images/dynamite_game.jpg"},
            {"name": "Dynamite Watermelon", "price": 3.5, "desc": "Сочный арбуз", "photo": "images/dynamite_watermelon.jpg"},
            {"name": "Dynamite Pina Colada", "price": 3.5, "desc": "Ананас и кокос", "photo": "images/dynamite_pina_colada.jpg"},
            {"name": "Dynamite Red Fusion", "price": 3.5, "desc": "Ягодный микс", "photo": "images/dynamite_red_fusion.jpg"},
        ],
    ),
    "gorilla": (
        "Gorilla Energy",
        [
            {"name": "Gorilla Original", "price": 4.0, "desc": "Классический вкус", "photo": "images/gorilla_original.jpg"},
            {"name": "Gorilla Sugar Free", "price": 4.0, "desc": "Без сахара", "photo": "images/gorilla_sugarfree.jpg"},
            {"name": "Gorilla Berry Blast", "price": 4.0, "desc": "Ягодный взрыв", "photo": "images/gorilla_berry.jpg"},
            {"name": "Gorilla Green Boost", "price": 4.0, "desc": "Энергия и свежесть", "photo": "images/gorilla_green.jpg"},
            {"name": "Gorilla Ultimate", "price": 8.0, "desc": "Ультимейт версия", "photo": "images/gorilla_ultimate.jpg"},
            {"name": "Gorilla Mango Coconut", "price": 4.0, "desc": "Манго и кокос", "photo": "images/gorilla_mango.jpg"},
            {"name": "Gorilla Watermelon", "price": 4.0, "desc": "Арбуз", "photo": "images/gorilla_watermelon.jpg"},
        ],
    ),
}


def _build_default_catalog() -> dict[str, Any]:
    categories: list[dict] = []
    products: list[dict] = []
    cid = 1
    pid = 1
    order = 0
    for slug, (title, items) in _SEED_PRODUCTS.items():
        categories.append({"id": cid, "slug": slug, "title": title, "sort_order": order})
        for pos, it in enumerate(items):
            products.append(
                {
                    "id": pid,
                    "category_id": cid,
                    "name": it["name"],
                    "description": it["desc"],
                    "price": float(it["price"]),
                    "old_price": None,
                    "photo_file_id": None,
                    "photo_path": it["photo"],
                    "sort_order": pos,
                    "is_active": 1,
                }
            )
            pid += 1
        cid += 1
        order += 1
    return {"categories": categories, "products": products, "promotions": []}


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _save_catalog_unlocked() -> None:
    global _catalog
    if _catalog is None:
        return
    _atomic_write(CATALOG_PATH, json.dumps(_catalog, ensure_ascii=False, indent=2))


def _save_carts_unlocked() -> None:
    global _carts
    if _carts is None:
        return
    _atomic_write(CARTS_PATH, json.dumps(_carts, ensure_ascii=False))


def _normalize_carts(raw: Any) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    if not isinstance(raw, dict):
        return out
    for uid, lines in raw.items():
        if not isinstance(lines, dict):
            continue
        out[str(uid)] = {str(p): int(q) for p, q in lines.items()}
    return out


def _cat_by_id(cid: int) -> dict | None:
    assert _catalog is not None
    for c in _catalog["categories"]:
        if int(c["id"]) == cid:
            return c
    return None


def _product_by_id(pid: int) -> dict | None:
    assert _catalog is not None
    for p in _catalog["products"]:
        if int(p["id"]) == pid:
            return p
    return None


def _next_id(rows: list[dict], key: str = "id") -> int:
    return max((int(r[key]) for r in rows), default=0) + 1


def _purge_cart_product(product_id: int) -> None:
    assert _carts is not None
    sp = str(product_id)
    for lines in _carts.values():
        lines.pop(sp, None)


async def init_db() -> None:
    global _catalog, _carts
    async with _lock:
        CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CARTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        if CATALOG_PATH.exists():
            _catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        else:
            _catalog = _build_default_catalog()
            _save_catalog_unlocked()
        if CARTS_PATH.exists():
            raw = json.loads(CARTS_PATH.read_text(encoding="utf-8") or "{}")
            _carts = _normalize_carts(raw)
        else:
            _carts = {}
            _save_carts_unlocked()


async def category_count() -> int:
    async with _lock:
        assert _catalog is not None
        return len(_catalog["categories"])


async def list_categories() -> list[dict]:
    async with _lock:
        assert _catalog is not None
        rows = list(_catalog["categories"])
    rows.sort(key=lambda r: (int(r["sort_order"]), int(r["id"])))
    return rows


async def get_category_by_slug(slug: str) -> dict | None:
    async with _lock:
        assert _catalog is not None
        for c in _catalog["categories"]:
            if c["slug"] == slug:
                return dict(c)
    return None


async def add_category(slug: str, title: str, sort_order: int = 0) -> int:
    async with _lock:
        assert _catalog is not None
        nid = _next_id(_catalog["categories"])
        _catalog["categories"].append(
            {"id": nid, "slug": slug, "title": title, "sort_order": sort_order}
        )
        _save_catalog_unlocked()
        return nid


async def list_products_for_category(category_id: int, active_only: bool = True) -> list[dict]:
    async with _lock:
        assert _catalog is not None
        out = []
        for p in _catalog["products"]:
            if int(p["category_id"]) != category_id:
                continue
            if active_only and not int(p["is_active"]):
                continue
            out.append(dict(p))
    out.sort(key=lambda r: (int(r["sort_order"]), int(r["id"])))
    return out


async def get_product(product_id: int) -> dict | None:
    async with _lock:
        assert _catalog is not None
        p = _product_by_id(product_id)
        if not p:
            return None
        row = dict(p)
        cat = _cat_by_id(int(p["category_id"]))
        row["category_slug"] = cat["slug"] if cat else ""
    return row


async def insert_product(
    category_id: int,
    name: str,
    description: str,
    price: float,
    old_price: float | None,
    photo_file_id: str | None,
    photo_path: str | None,
    sort_order: int = 0,
    is_active: int = 1,
) -> int:
    async with _lock:
        assert _catalog is not None
        nid = _next_id(_catalog["products"])
        _catalog["products"].append(
            {
                "id": nid,
                "category_id": category_id,
                "name": name,
                "description": description,
                "price": float(price),
                "old_price": old_price,
                "photo_file_id": photo_file_id,
                "photo_path": photo_path,
                "sort_order": sort_order,
                "is_active": int(is_active),
            }
        )
        _save_catalog_unlocked()
        return nid


async def update_product(
    product_id: int,
    *,
    category_id: int | None = None,
    name: str | None = None,
    description: str | None = None,
    price: float | None = None,
    old_price: float | None | object = _MISSING,
    photo_file_id: str | None = None,
    photo_path: str | None = None,
    sort_order: int | None = None,
    is_active: int | None = None,
) -> None:
    async with _lock:
        assert _catalog is not None
        p = _product_by_id(product_id)
        if not p:
            return
        if category_id is not None:
            p["category_id"] = category_id
        if name is not None:
            p["name"] = name
        if description is not None:
            p["description"] = description
        if price is not None:
            p["price"] = float(price)
        if old_price is not _MISSING:
            p["old_price"] = old_price
        if photo_file_id is not None:
            p["photo_file_id"] = photo_file_id
        if photo_path is not None:
            p["photo_path"] = photo_path
        if sort_order is not None:
            p["sort_order"] = sort_order
        if is_active is not None:
            p["is_active"] = int(is_active)
        _save_catalog_unlocked()


async def delete_product(product_id: int) -> None:
    async with _lock:
        assert _catalog is not None
        assert _carts is not None
        _catalog["products"] = [p for p in _catalog["products"] if int(p["id"]) != product_id]
        _catalog["promotions"] = [
            pr
            for pr in _catalog["promotions"]
            if pr.get("product_id") is None or int(pr["product_id"]) != product_id
        ]
        _purge_cart_product(product_id)
        _save_catalog_unlocked()
        _save_carts_unlocked()


async def list_products_admin() -> list[dict]:
    async with _lock:
        assert _catalog is not None
        out: list[dict] = []
        for p in _catalog["products"]:
            cat = _cat_by_id(int(p["category_id"]))
            row = dict(p)
            row["category_slug"] = cat["slug"] if cat else ""
            row["category_title"] = cat["title"] if cat else ""
            out.append(row)
    out.sort(
        key=lambda r: (
            str(r.get("category_title") or ""),
            int(r["sort_order"]),
            int(r["id"]),
        )
    )
    return out


def resolve_photo_absolute(photo_path: str | None) -> Path | None:
    if not photo_path:
        return None
    p = Path(photo_path)
    if p.is_absolute():
        return p if p.exists() else None
    candidate = BASE_DIR / photo_path
    return candidate if candidate.exists() else None


def _active_promos_for_product(product_id: int, promo_type: str) -> list[dict]:
    assert _catalog is not None
    hit = []
    for pr in _catalog["promotions"]:
        if pr.get("promo_type") != promo_type:
            continue
        if not int(pr.get("is_active", 1)):
            continue
        if pr.get("product_id") is not None and int(pr["product_id"]) != product_id:
            continue
        if promo_type in ("bogo", "percent") and pr.get("product_id") is None:
            continue
        hit.append(dict(pr))
    hit.sort(key=lambda r: int(r["id"]), reverse=True)
    return hit


async def list_banner_promotions() -> list[dict]:
    async with _lock:
        assert _catalog is not None
        banners = []
        for pr in _catalog["promotions"]:
            if pr.get("promo_type") != "banner":
                continue
            if not int(pr.get("is_active", 1)):
                continue
            banners.append(
                {"id": pr["id"], "title": pr.get("title"), "body": pr.get("body")}
            )
        banners.sort(key=lambda r: int(r["id"]), reverse=True)
    return banners


async def get_bogo_for_product(product_id: int) -> dict | None:
    async with _lock:
        assert _catalog is not None
        rows = _active_promos_for_product(product_id, "bogo")
    return rows[0] if rows else None


async def get_percent_promo_for_product(product_id: int) -> dict | None:
    async with _lock:
        assert _catalog is not None
        rows = _active_promos_for_product(product_id, "percent")
    return rows[0] if rows else None


async def insert_promotion(
    title: str,
    promo_type: str,
    *,
    body: str | None = None,
    product_id: int | None = None,
    buy_qty: int | None = None,
    pay_qty: int | None = None,
    percent_off: float | None = None,
    is_active: int = 1,
) -> int:
    async with _lock:
        assert _catalog is not None
        nid = _next_id(_catalog["promotions"])
        _catalog["promotions"].append(
            {
                "id": nid,
                "title": title,
                "body": body,
                "promo_type": promo_type,
                "product_id": product_id,
                "buy_qty": buy_qty,
                "pay_qty": pay_qty,
                "percent_off": percent_off,
                "is_active": int(is_active),
            }
        )
        _save_catalog_unlocked()
        return nid


async def list_promotions_admin() -> list[dict]:
    async with _lock:
        assert _catalog is not None
        out = []
        for pr in _catalog["promotions"]:
            row = dict(pr)
            pid = pr.get("product_id")
            if pid is not None:
                p = _product_by_id(int(pid))
                row["product_name"] = p["name"] if p else None
            else:
                row["product_name"] = None
            out.append(row)
    out.sort(key=lambda r: int(r["id"]), reverse=True)
    return out


async def delete_promotion(promo_id: int) -> None:
    async with _lock:
        assert _catalog is not None
        _catalog["promotions"] = [p for p in _catalog["promotions"] if int(p["id"]) != promo_id]
        _save_catalog_unlocked()


async def set_promotion_active(promo_id: int, active: bool) -> None:
    async with _lock:
        assert _catalog is not None
        for pr in _catalog["promotions"]:
            if int(pr["id"]) == promo_id:
                pr["is_active"] = 1 if active else 0
                break
        _save_catalog_unlocked()


async def add_to_cart(user_id: int, product_id: int, qty: int = 1) -> None:
    async with _lock:
        assert _carts is not None
        uid = str(user_id)
        _carts.setdefault(uid, {})
        sp = str(product_id)
        _carts[uid][sp] = _carts[uid].get(sp, 0) + qty
        _save_carts_unlocked()


async def set_cart_qty(user_id: int, product_id: int, qty: int) -> None:
    async with _lock:
        assert _carts is not None
        uid = str(user_id)
        if qty <= 0:
            if uid in _carts:
                _carts[uid].pop(str(product_id), None)
            _save_carts_unlocked()
            return
        _carts.setdefault(uid, {})
        _carts[uid][str(product_id)] = qty
        _save_carts_unlocked()


async def remove_cart_line(user_id: int, product_id: int) -> None:
    async with _lock:
        assert _carts is not None
        uid = str(user_id)
        if uid in _carts:
            _carts[uid].pop(str(product_id), None)
        _save_carts_unlocked()


async def clear_cart(user_id: int) -> None:
    async with _lock:
        assert _carts is not None
        _carts.pop(str(user_id), None)
        _save_carts_unlocked()


async def get_cart_lines(user_id: int) -> list[dict]:
    async with _lock:
        assert _catalog is not None
        assert _carts is not None
        lines = dict(_carts.get(str(user_id), {}))
        out: list[dict] = []
        for sp, qty in lines.items():
            pid = int(sp)
            p = _product_by_id(pid)
            if not p:
                continue
            out.append(
                {
                    "product_id": pid,
                    "qty": int(qty),
                    "name": p["name"],
                    "price": float(p["price"]),
                    "old_price": p.get("old_price"),
                }
            )
    out.sort(key=lambda r: str(r["name"]))
    return out


def compute_line_total(price: float, qty: int, bogo: dict | None, percent_promo: dict | None) -> float:
    unit = float(price)
    n = qty
    if bogo is not None and bogo.get("buy_qty") and bogo.get("pay_qty"):
        bq = int(bogo["buy_qty"])
        pq = int(bogo["pay_qty"])
        if bq > 0 and pq >= 0 and bq > pq:
            paid_units = (n // bq) * pq + (n % bq)
            sub = paid_units * unit
        else:
            sub = n * unit
    else:
        sub = n * unit
    if percent_promo is not None and percent_promo.get("percent_off"):
        pct = float(percent_promo["percent_off"])
        if 0 < pct <= 100:
            sub *= 1 - pct / 100.0
    return round(sub, 2)
