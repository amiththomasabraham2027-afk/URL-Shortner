"""
QuickLink – Analytics helpers
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import func

from app import db
from app.models import Click, URL


# ── Click recording ───────────────────────────────────────────────────────────

def record_click(
    url: URL,
    ip: str | None,
    user_agent_string: str | None,
    referrer: str | None,
) -> None:
    """Parse UA, resolve geo (basic), persist a Click row."""
    device, browser, os_name = _parse_ua(user_agent_string)

    click = Click(
        url_id=url.id,
        ip_address=ip,
        device=device,
        browser=browser,
        os=os_name,
        referrer=referrer,
        country=_resolve_country(ip),
    )
    url.click_count += 1
    db.session.add(click)
    db.session.commit()


# ── UA parsing ────────────────────────────────────────────────────────────────

def _parse_ua(ua_string: str | None) -> tuple[str, str, str]:
    """Return (device_type, browser, os) strings."""
    if not ua_string:
        return "Unknown", "Unknown", "Unknown"

    try:
        from user_agents import parse
        ua = parse(ua_string)
        if ua.is_mobile:
            device = "Mobile"
        elif ua.is_tablet:
            device = "Tablet"
        else:
            device = "Desktop"
        browser = ua.browser.family or "Unknown"
        os_name = ua.os.family or "Unknown"
        return device, browser, os_name
    except Exception:
        return "Unknown", "Unknown", "Unknown"


# ── Geo lookup (lightweight, no DB required) ──────────────────────────────────

def _resolve_country(ip: str | None) -> str | None:
    """Best-effort country resolution using ip-api.com (free, no key).
    Falls back to None on any error so it never blocks the redirect."""
    if not ip or ip in ("127.0.0.1", "::1"):
        return "Local"
    try:
        import requests
        resp = requests.get(
            f"http://ip-api.com/json/{ip}?fields=country",
            timeout=1,
        )
        if resp.ok:
            return resp.json().get("country")
    except Exception:
        pass
    return None


# ── Aggregated stats ──────────────────────────────────────────────────────────

def get_link_stats(url: URL) -> dict:
    """Return a stats dict for a single URL."""
    clicks = url.clicks.all()
    total  = len(clicks)

    # Daily clicks for the last 30 days
    today      = datetime.now(timezone.utc).date()
    daily: dict[str, int] = {}
    for i in range(29, -1, -1):
        day = today - timedelta(days=i)
        daily[day.strftime("%b %d")] = 0

    for c in clicks:
        day_key = c.timestamp.date().strftime("%b %d")
        if day_key in daily:
            daily[day_key] += 1

    # Breakdowns
    countries = _top_n(Counter(c.country for c in clicks if c.country), 10)
    devices   = _top_n(Counter(c.device  for c in clicks if c.device),  6)
    browsers  = _top_n(Counter(c.browser for c in clicks if c.browser), 6)
    os_list   = _top_n(Counter(c.os      for c in clicks if c.os),      6)
    referrers = _top_n(Counter(c.referrer for c in clicks if c.referrer), 10)

    return {
        "total_clicks": total,
        "daily_labels": list(daily.keys()),
        "daily_data":   list(daily.values()),
        "countries":    countries,
        "devices":      devices,
        "browsers":     browsers,
        "os":           os_list,
        "referrers":    referrers,
        "last_click":   clicks[-1].timestamp if clicks else None,
    }


def get_dashboard_stats(user_id: int) -> dict:
    """Aggregate stats across all URLs owned by a user."""
    urls = URL.query.filter_by(user_id=user_id).all()
    total_links  = len(urls)
    total_clicks = sum(u.click_count for u in urls)
    active_links = sum(1 for u in urls if u.is_active and not u.is_expired)

    # Top 5 performing links
    top_links = sorted(urls, key=lambda u: u.click_count, reverse=True)[:5]

    # Clicks per day (last 7 days) across all links
    week_ago  = datetime.now(timezone.utc) - timedelta(days=7)
    daily_raw = (
        db.session.query(
            func.date(Click.timestamp).label("day"),
            func.count(Click.id).label("cnt"),
        )
        .join(URL)
        .filter(URL.user_id == user_id, Click.timestamp >= week_ago)
        .group_by(func.date(Click.timestamp))
        .all()
    )
    daily_map = {str(row.day): row.cnt for row in daily_raw}
    today = datetime.now(timezone.utc).date()
    week_labels = [(today - timedelta(days=i)).strftime("%b %d") for i in range(6, -1, -1)]
    week_data   = [daily_map.get((today - timedelta(days=i)).strftime("%Y-%m-%d"), 0)
                   for i in range(6, -1, -1)]

    return {
        "total_links":  total_links,
        "total_clicks": total_clicks,
        "active_links": active_links,
        "top_links":    top_links,
        "week_labels":  week_labels,
        "week_data":    week_data,
    }


# ── Admin stats ───────────────────────────────────────────────────────────────

def get_admin_stats() -> dict:
    from app.models import User
    total_users  = User.query.count()
    total_urls   = URL.query.count()
    total_clicks = db.session.query(func.sum(URL.click_count)).scalar() or 0
    active_urls  = URL.query.filter_by(is_active=True).count()
    return {
        "total_users":  total_users,
        "total_urls":   total_urls,
        "total_clicks": total_clicks,
        "active_urls":  active_urls,
    }


# ── Internal helpers ──────────────────────────────────────────────────────────

def _top_n(counter: Counter, n: int) -> list[dict]:
    return [{"label": k, "count": v} for k, v in counter.most_common(n)]
