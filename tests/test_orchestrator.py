from datetime import date

from family_os.enums import DailyPlanStatus, TaskStatus
from family_os.orchestrator import decide_pickup_assignee, generate_daily_plan
from family_os.store import InMemoryStore


def test_generate_daily_plan_idempotent() -> None:
    store = InMemoryStore()
    today = date(2026, 2, 15)
    first = generate_daily_plan(store, "f1", today)
    second = generate_daily_plan(store, "f1", today)
    assert first.id == second.id
    assert first.status == DailyPlanStatus.DRAFT
    assert len(store.get_tasks_for_date("f1", today)) == 3


def test_store_mark_done_and_todo() -> None:
    store = InMemoryStore()
    today = date(2026, 2, 15)
    generate_daily_plan(store, "f1", today)
    task = store.get_tasks_for_date("f1", today)[0]
    done = store.mark_done(task.id)
    assert done.status == TaskStatus.DONE
    todo = store.mark_todo(task.id)
    assert todo.status == TaskStatus.TODO


def test_approve_plan() -> None:
    store = InMemoryStore()
    today = date(2026, 2, 15)
    generate_daily_plan(store, "f1", today)
    approved = store.approve_plan("f1", today)
    assert approved.status == DailyPlanStatus.APPROVED


def test_decide_pickup_assignee_scoring() -> None:
    mom_busy = [{"start": "15:00", "end": "16:00"}]
    dad_busy = [{"start": "10:00", "end": "11:00"}]
    assert decide_pickup_assignee(mom_busy, dad_busy, "15:30", 0, 0) == "father"

    mom_busy = []
    dad_busy = [{"start": "14:00", "end": "15:30"}]
    assert decide_pickup_assignee(mom_busy, dad_busy, "15:30", 5, 1) == "mother"


def test_store_extra_methods() -> None:
    store = InMemoryStore()
    family = store.create_family("f1", "Home")
    assert family.id == "f1"

    state = store.set_state("f1", 11, "X", {"a": 1})
    assert state.state_key == "X"
    assert store.get_state(11) is not None
