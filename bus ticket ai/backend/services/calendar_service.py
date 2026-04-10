import json
import logging
from datetime import date, timedelta
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)


FESTIVAL_KEYWORDS = {
    "christmas",
    "diwali",
    "deepavali",
    "holi",
    "pongal",
    "onam",
    "eid",
    "easter",
    "dussehra",
    "dasara",
    "navratri",
    "ganesh",
    "bakrid",
    "ramzan",
    "ramadan",
    "ugadi",
    "vishu",
    "baisakhi",
    "maha shivaratri",
    "sankranti",
    "raksha bandhan",
    "karwa chauth",
    "pooja",
    "durga",
    "janmashtami",
    "muharram",
    "guru nanak",
}

SPECIAL_DAY_KEYWORDS = {
    "new year",
    "republic day",
    "independence day",
    "gandhi jayanti",
    "labour day",
    "good friday",
    "valentine",
    "halloween",
    "thanksgiving",
}


class TravelCalendarService:
    """Fetch real holiday context from a calendar API and cache it by year."""

    def __init__(self):
        self._year_cache = {}
        self._lock = Lock()

    def _empty_context(self, source="none"):
        return {
            "is_holiday": False,
            "holiday_names": [],
            "is_festival_day": False,
            "festival_names": [],
            "festival_multiplier": 0.0,
            "is_special_day": False,
            "special_names": [],
            "special_day_multiplier": 0.0,
            "is_long_weekend": False,
            "long_weekend_names": [],
            "source": source,
        }

    def _normalize_name(self, entry):
        return (
            str(entry.get("localName") or "").strip()
            or str(entry.get("local_name") or "").strip()
            or str(entry.get("name") or "").strip()
        )

    def _calculate_easter_sunday(self, year):
        """Anonymous Gregorian computus for Easter Sunday."""
        a = year % 19
        b = year // 100
        c = year % 100
        d = b // 4
        e = b % 4
        f = (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - d - g + 15) % 30
        i = c // 4
        k = c % 4
        l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        month = (h + l - 7 * m + 114) // 31
        day = ((h + l - 7 * m + 114) % 31) + 1
        return date(year, month, day)

    def _get_builtin_fallback_entries(self, travel_day):
        easter_sunday = self._calculate_easter_sunday(travel_day.year)
        good_friday = easter_sunday - timedelta(days=2)

        recurring = {
            date(travel_day.year, 1, 1): [{"name": "New Year", "types": ["Public"]}],
            date(travel_day.year, 1, 14): [{"name": "Pongal", "types": ["Festival"]}],
            date(travel_day.year, 12, 31): [{"name": "New Year Travel Rush", "types": ["Public"]}],
            date(travel_day.year, 1, 26): [{"name": "Republic Day", "types": ["Public"]}],
            date(travel_day.year, 4, 14): [{"name": "Vishu", "types": ["Festival"]}],
            date(travel_day.year, 8, 15): [{"name": "Independence Day", "types": ["Public"]}],
            date(travel_day.year, 10, 2): [{"name": "Gandhi Jayanti", "types": ["Public"]}],
            date(travel_day.year, 12, 25): [{"name": "Christmas", "types": ["Public"]}],
            easter_sunday: [{"name": "Easter Sunday", "types": ["Public"]}],
            good_friday: [{"name": "Good Friday", "types": ["Public"]}],
        }

        return recurring.get(travel_day, [])

    def _get_entries_for_day(self, travel_day):
        entries = []
        if getattr(settings, "CALENDAR_API_ENABLED", True):
            holiday_map = self._get_year_holidays(travel_day.year)
            entries = holiday_map.get(travel_day.isoformat(), [])

        long_weekend_entries = self._get_long_weekend_entries(travel_day)
        if long_weekend_entries:
            entries = list(entries) + long_weekend_entries

        if entries:
            return entries, "calendar_api"

        entries = self._get_builtin_fallback_entries(travel_day)
        if entries:
            return entries, "builtin_fallback"

        return [], (
            "disabled"
            if not getattr(settings, "CALENDAR_API_ENABLED", True)
            else "calendar_api"
        )

    def _build_context_from_entries(self, entries, source="none"):
        if not entries:
            return self._empty_context(source=source)

        festival_names = []
        special_names = []
        festival_multiplier = 0.0
        special_multiplier = 0.0

        for entry in entries:
            classification, multiplier = self._classify_holiday(entry)
            if classification == "festival":
                festival_names.append(entry["name"])
                festival_multiplier = max(festival_multiplier, multiplier)
            else:
                special_names.append(entry["name"])
                special_multiplier = max(special_multiplier, multiplier)

        return {
            "is_holiday": True,
            "holiday_names": [entry["name"] for entry in entries],
            "is_festival_day": bool(festival_names),
            "festival_names": list(dict.fromkeys(festival_names)),
            "festival_multiplier": festival_multiplier,
            "is_special_day": bool(special_names),
            "special_names": list(dict.fromkeys(special_names)),
            "special_day_multiplier": special_multiplier,
            "is_long_weekend": any("long weekend" in entry["name"].lower() for entry in entries),
            "long_weekend_names": [
                entry["name"]
                for entry in entries
                if "long weekend" in entry["name"].lower()
            ],
            "source": source,
        }

    def _classify_holiday(self, entry):
        name = self._normalize_name(entry).lower()
        types = [str(item).lower() for item in entry.get("types", [])]

        if any(keyword in name for keyword in FESTIVAL_KEYWORDS):
            # Significant increase for major festivals (25-35% surge)
            if any(keyword in name for keyword in {"diwali", "deepavali", "pongal", "sankranti", "christmas"}):
                return "festival", 0.35
            if any(keyword in name for keyword in {"holi", "eid", "onam", "dussehra"}):
                return "festival", 0.28
            return "festival", 0.20

        if any(keyword in name for keyword in SPECIAL_DAY_KEYWORDS):
            # 15% increase for special days like New Year
            return "special", 0.15

        if "public" in types or "national" in types:
            return "special", 0.12
        return "special", 0.08

    def _get_long_weekend_entries(self, travel_day):
        if travel_day.weekday() not in {4, 5, 6, 0}:
            return []

        holiday_map = self._get_year_holidays(travel_day.year)
        candidates = []
        for offset in range(-2, 3):
            if offset == 0:
                continue
            nearby_day = travel_day + timedelta(days=offset)
            if nearby_day.year != travel_day.year:
                continue
            for entry in holiday_map.get(nearby_day.isoformat(), []):
                classification, _ = self._classify_holiday(entry)
                if classification in {"festival", "special"}:
                    candidates.append(entry["name"])

        if not candidates:
            return []

        primary_name = list(dict.fromkeys(candidates))[0]
        return [{"name": f"Long Weekend around {primary_name}", "types": ["Long Weekend"]}]

    def _fetch_year_holidays(self, year):
        if not getattr(settings, "CALENDAR_API_ENABLED", True):
            return {}

        base_url = str(getattr(settings, "CALENDAR_API_BASE_URL", "https://date.nager.at/api/v3/PublicHolidays") or "https://date.nager.at/api/v3/PublicHolidays").rstrip("/")
        country_code = str(getattr(settings, "CALENDAR_API_COUNTRY_CODE", "IN") or "IN").upper()
        timeout = int(getattr(settings, "CALENDAR_API_TIMEOUT", 10) or 10)
        if not base_url:
            return {}

        request = Request(
            f"{base_url}/{year}/{country_code}",
            headers={
                "Accept": "application/json",
                "User-Agent": "AIBusBooking/1.0",
            },
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            logger.warning("Calendar API fetch failed for %s: %s", year, exc)
            return {}

        holiday_map = {}
        for item in payload if isinstance(payload, list) else []:
            date_key = str(item.get("date") or "").strip()
            name = self._normalize_name(item)
            if not date_key or not name:
                continue
            holiday_map.setdefault(date_key, []).append(
                {
                    "name": name,
                    "types": item.get("types") or [],
                }
            )
        return holiday_map

    def _get_year_holidays(self, year):
        with self._lock:
            if year not in self._year_cache:
                self._year_cache[year] = self._fetch_year_holidays(year)
            return self._year_cache[year]

    def get_travel_day_context(self, travel_day):
        entries, source = self._get_entries_for_day(travel_day)
        return self._build_context_from_entries(entries, source=source)

    def get_nearby_travel_event_context(self, travel_day, lookahead_days=7):
        for offset in range(0, max(int(lookahead_days or 0), 0) + 1):
            target_day = travel_day + timedelta(days=offset)
            entries, source = self._get_entries_for_day(target_day)
            if not entries:
                continue

            context = self._build_context_from_entries(entries, source=source)
            context["event_date"] = target_day.isoformat()
            context["days_until_event"] = offset
            return context

        context = self._empty_context(
            source="disabled" if not getattr(settings, "CALENDAR_API_ENABLED", True) else "calendar_api"
        )
        context["event_date"] = ""
        context["days_until_event"] = None
        return context

    def get_event_window_context(self, travel_day, lookahead_days=30, lookback_days=3):
        future_limit = max(int(lookahead_days or 0), 0)
        past_limit = max(int(lookback_days or 0), 0)

        for offset in range(0, future_limit + 1):
            target_day = travel_day + timedelta(days=offset)
            entries, source = self._get_entries_for_day(target_day)
            if not entries:
                continue

            context = self._build_context_from_entries(entries, source=source)
            context["event_date"] = target_day.isoformat()
            context["days_until_event"] = offset
            context["event_phase"] = "event_day" if offset == 0 else "pre_event"
            return context

        for offset in range(1, past_limit + 1):
            target_day = travel_day - timedelta(days=offset)
            entries, source = self._get_entries_for_day(target_day)
            if not entries:
                continue

            context = self._build_context_from_entries(entries, source=source)
            context["event_date"] = target_day.isoformat()
            context["days_until_event"] = -offset
            context["event_phase"] = "post_event"
            return context

        context = self._empty_context(
            source="disabled" if not getattr(settings, "CALENDAR_API_ENABLED", True) else "calendar_api"
        )
        context["event_date"] = ""
        context["days_until_event"] = None
        context["event_phase"] = "normal"
        return context

    def get_special_days(self, start_day, end_day):
        days = []
        cursor = start_day
        while cursor <= end_day:
            context = self.get_travel_day_context(cursor)
            if context.get("is_holiday"):
                days.append(
                    {
                        "date": cursor,
                        "context": context,
                    }
                )
            cursor += timedelta(days=1)
        return days


calendar_service = TravelCalendarService()
