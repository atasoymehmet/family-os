from datetime import datetime, time

from family_os.enums import ChannelType, Sensitivity
from family_os.policies import guard_adult_opt_in, guard_sensitive_channel, is_in_quiet_hours, next_quiet_end
from family_os.schemas import NudgePreference


def test_guard_sensitive_channel_rules() -> None:
    assert guard_sensitive_channel(Sensitivity.SAFE, ChannelType.FAMILY_GROUP)
    assert not guard_sensitive_channel(Sensitivity.ROMANTIC, ChannelType.FAMILY_GROUP)
    assert not guard_sensitive_channel(Sensitivity.ADULT, ChannelType.FAMILY_GROUP)
    assert guard_sensitive_channel(Sensitivity.ROMANTIC, ChannelType.PARENT_PRIVATE)


def test_guard_adult_opt_in_rules() -> None:
    assert guard_adult_opt_in(True, Sensitivity.ADULT)
    assert not guard_adult_opt_in(False, Sensitivity.ADULT)
    assert guard_adult_opt_in(False, Sensitivity.ROMANTIC)


def test_quiet_hours_wraps_midnight() -> None:
    pref = NudgePreference(
        member_id="m1",
        quiet_hours_start=time(22, 0),
        quiet_hours_end=time(7, 30),
    )
    assert is_in_quiet_hours(datetime(2026, 2, 15, 23, 0), pref)
    assert is_in_quiet_hours(datetime(2026, 2, 15, 6, 15), pref)
    assert not is_in_quiet_hours(datetime(2026, 2, 15, 12, 0), pref)


def test_quiet_hours_non_wrapped_and_next_end() -> None:
    pref = NudgePreference(
        member_id="m1",
        quiet_hours_start=time(12, 0),
        quiet_hours_end=time(14, 0),
    )
    now = datetime(2026, 2, 15, 13, 0)
    assert is_in_quiet_hours(now, pref)
    later = datetime(2026, 2, 15, 15, 0)
    assert not is_in_quiet_hours(later, pref)

    first_end = next_quiet_end(datetime(2026, 2, 15, 13, 0), pref)
    second_end = next_quiet_end(datetime(2026, 2, 15, 15, 0), pref)
    assert first_end == datetime(2026, 2, 15, 14, 0)
    assert second_end == datetime(2026, 2, 16, 14, 0)
