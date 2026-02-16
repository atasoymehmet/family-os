from __future__ import annotations

from datetime import datetime, timedelta

from family_os.enums import ChannelType, Sensitivity
from family_os.schemas import NudgePreference


def guard_sensitive_channel(sensitivity: Sensitivity, channel_type: ChannelType) -> bool:
    if sensitivity in {Sensitivity.ROMANTIC, Sensitivity.ADULT} and channel_type != ChannelType.PARENT_PRIVATE:
        return False
    return True


def guard_adult_opt_in(adult_opt_in: bool, sensitivity: Sensitivity) -> bool:
    if sensitivity == Sensitivity.ADULT and not adult_opt_in:
        return False
    return True


def is_in_quiet_hours(now_local: datetime, pref: NudgePreference) -> bool:
    start = now_local.replace(hour=pref.quiet_hours_start.hour, minute=pref.quiet_hours_start.minute, second=0, microsecond=0)
    end = now_local.replace(hour=pref.quiet_hours_end.hour, minute=pref.quiet_hours_end.minute, second=0, microsecond=0)
    if start <= end:
        return start <= now_local < end
    return now_local >= start or now_local < end


def next_quiet_end(now_local: datetime, pref: NudgePreference) -> datetime:
    candidate = now_local.replace(hour=pref.quiet_hours_end.hour, minute=pref.quiet_hours_end.minute, second=0, microsecond=0)
    if candidate <= now_local:
        return candidate + timedelta(days=1)
    return candidate
