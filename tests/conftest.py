from family_os.store import STORE


def pytest_runtest_setup() -> None:
    STORE.families.clear()
    STORE.members.clear()
    STORE.tasks.clear()
    STORE.plans.clear()
    STORE.nudge_prefs.clear()
    STORE.audit_logs.clear()
    STORE.channels.clear()
    STORE.calendar_busy.clear()
    STORE.calendar_snapshots.clear()
    STORE.conversation_states.clear()
    STORE.parent_pins.clear()
    STORE.pickup_history.clear()
