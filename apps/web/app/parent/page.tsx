"use client";

import { useEffect, useMemo, useState } from "react";

import DietProfilesCard from "./components/DietProfilesCard";
import DinnerHistoryCard from "./components/DinnerHistoryCard";
import PlanningDinnerCard from "./components/PlanningDinnerCard";

const DEFAULT_FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12";
const API = "/backend/api";

type Member = { id: string; role: string; display_name: string; is_active: boolean };
type Task = { id: string; title: string; status: string; assigned_to_member_id: string | null };
type Channel = { telegram_chat_id: number; type: string; member_id: string | null };
type Suggestion = {
  title: string;
  assigned_to_member_id: string;
  assigned_to_display_name?: string;
  reason: string;
  score?: number;
};
type SyncEvent = { id: string; direction: string; event_type: string; created_at: string };
type Reward = { id: string; reward_key: string; status: string; created_at: string; redeemed_at: string | null };
type GamificationSummary = {
  current_streak: number;
  best_streak: number;
  total_points: number;
  rewards: Reward[];
};
type DietProfile = {
  member_id: string;
  diet_type: string;
  allergens: string[];
  restrictions: string[];
  macro_targets: Record<string, string | number | boolean>;
  notes: string | null;
};
type DinnerCandidate = {
  meal_name: string;
  similarity_score?: number;
  is_selected?: boolean;
};
type DinnerPlan = {
  id: string;
  attempt_no: number;
  status: string;
  chosen_meal_name: string | null;
  ai_reasoning_summary: string | null;
};
type DinnerHistoryItem = {
  served_date: string;
  meal_name: string;
};

async function callApi<T>(path: string, init: RequestInit = {}, session?: string): Promise<T> {
  const headers = new Headers(init.headers || {});
  headers.set("Content-Type", "application/json");
  if (session) headers.set("x-parent-session", session);

  const res = await fetch(`${API}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  const body = await res.text();
  const data = body ? JSON.parse(body) : null;
  if (!res.ok) {
    const detail = data?.detail || `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return data as T;
}

export default function ParentDashboardPage() {
  const [pin, setPin] = useState("");
  const [familyId, setFamilyId] = useState(DEFAULT_FAMILY_ID);
  const [session, setSession] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [familyName, setFamilyName] = useState("Atasoylar Ailesi");
  const [timezone, setTimezone] = useState("Europe/Istanbul");
  const [language, setLanguage] = useState("tr");
  const [weekStart, setWeekStart] = useState("MONDAY");
  const [quietStart, setQuietStart] = useState("23:00:00");
  const [quietEnd, setQuietEnd] = useState("07:30:00");

  const [members, setMembers] = useState<Member[]>([]);
  const [selectedMemberId, setSelectedMemberId] = useState("");
  const [nudgeEnabled, setNudgeEnabled] = useState(true);
  const [adultOptIn, setAdultOptIn] = useState(false);
  const [sensitivePrivateOnly, setSensitivePrivateOnly] = useState(true);
  const [adultRequiresOptin, setAdultRequiresOptin] = useState(true);
  const [childAdultBlock, setChildAdultBlock] = useState(true);
  const [doneWeight, setDoneWeight] = useState(10);
  const [busyWeight, setBusyWeight] = useState(1);
  const [dailyWeight, setDailyWeight] = useState(25);
  const [maxTasksPerDay, setMaxTasksPerDay] = useState(6);

  const [channels, setChannels] = useState<Channel[]>([]);
  const [groupChatId, setGroupChatId] = useState("-1001234567890");
  const [privateChatId, setPrivateChatId] = useState("200001");

  const [planSummary, setPlanSummary] = useState("");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [autoAssignAfterCreate, setAutoAssignAfterCreate] = useState(true);
  const [bulkTaskText, setBulkTaskText] = useState("");
  const [autoAssignAfterBulk, setAutoAssignAfterBulk] = useState(true);
  const [workerInfo, setWorkerInfo] = useState<string | null>(null);

  const [templateText, setTemplateText] = useState("Dis fircala\nCantani hazirla\n30 dk kitap oku");

  const [snapshotChatId, setSnapshotChatId] = useState("200001");
  const [snapshotStart, setSnapshotStart] = useState("10:00");
  const [snapshotEnd, setSnapshotEnd] = useState("11:00");
  const [snapshotId, setSnapshotId] = useState("");
  const [calendarIntervals, setCalendarIntervals] = useState<Array<{ start: string; end: string }>>([]);
  const [syncEvents, setSyncEvents] = useState<SyncEvent[]>([]);
  const [gamification, setGamification] = useState<GamificationSummary | null>(null);
  const [dietProfiles, setDietProfiles] = useState<DietProfile[]>([]);
  const [dietMemberId, setDietMemberId] = useState("");
  const [dietType, setDietType] = useState("NONE");
  const [dinnerPlan, setDinnerPlan] = useState<DinnerPlan | null>(null);
  const [dinnerCandidates, setDinnerCandidates] = useState<DinnerCandidate[]>([]);
  const [dinnerHistory, setDinnerHistory] = useState<DinnerHistoryItem[]>([]);

  const today = new Date().toISOString().slice(0, 10);

  const completion = useMemo(() => {
    if (tasks.length === 0) return 0;
    const done = tasks.filter((t) => t.status === "DONE").length;
    return Math.round((done / tasks.length) * 100);
  }, [tasks]);

  const memberNameById = useMemo(() => {
    const out = new Map<string, string>();
    members.forEach((m) => out.set(m.id, m.display_name));
    return out;
  }, [members]);

  const selectedMember = members.find((m) => m.id === selectedMemberId) || null;

  async function loadDashboard(activeSession: string) {
    const [family, settings, memberRows, channelRows, plan, taskRows, templates, rules, events, initialSuggestions] = await Promise.all([
      callApi<{ id: string; name: string; timezone: string }>(`/family?family_id=${familyId}`),
      callApi<{ family_id: string; language: string; week_starts_on: string; quiet_hours_start: string; quiet_hours_end: string }>(
        `/family/settings?family_id=${familyId}`,
        {},
        activeSession,
      ),
      callApi<{ members: Member[] }>(`/members?family_id=${familyId}`),
      callApi<{ channels: Channel[] }>(`/telegram/channels?family_id=${familyId}`),
      callApi<{ status: string; summary: string }>(`/plans/today?family_id=${familyId}`),
      callApi<{ tasks: Task[] }>(`/tasks?family_id=${familyId}&date_query=${today}`),
      callApi<{ templates: Array<{ name: string; items: string[] }> }>(`/kids/templates`, {}, activeSession),
      callApi<{ rules: Array<{ rule_key: string; is_enabled: boolean; config_json?: Record<string, number | boolean> }> }>(`/family/rules?family_id=${familyId}`, {}, activeSession),
      callApi<{ events: SyncEvent[] }>(`/sync/events?family_id=${familyId}&limit=20`, {}, activeSession),
      callApi<{ suggestions: Suggestion[] }>(`/tasks/suggestions?family_id=${familyId}&date_query=${today}`, {}, activeSession),
    ]);

    setFamilyName(family.name);
    setTimezone(family.timezone);

    setLanguage(settings.language);
    setWeekStart(settings.week_starts_on);
    setQuietStart(settings.quiet_hours_start);
    setQuietEnd(settings.quiet_hours_end);

    setMembers(memberRows.members);
    const firstParent = memberRows.members.find((m) => m.role.includes("PARENT"));
    const chosen = firstParent?.id || memberRows.members[0]?.id || "";
    setSelectedMemberId(chosen);
    setDietMemberId(chosen);

    setChannels(channelRows.channels);
    setPlanSummary(plan.summary);
    setTasks(taskRows.tasks);
    setSyncEvents(events.events || []);
    setSuggestions(initialSuggestions.suggestions || []);

    try {
      const [profiles, history] = await Promise.all([
        callApi<{ profiles: DietProfile[] }>(`/planning/diet-profiles?family_id=${familyId}`, {}, activeSession),
        callApi<{ history: DinnerHistoryItem[] }>(`/planning/dinner/history?family_id=${familyId}&days=30`, {}, activeSession),
      ]);
      setDietProfiles(profiles.profiles || []);
      setDinnerHistory(history.history || []);
      const profileForMember = (profiles.profiles || []).find((profile) => profile.member_id === chosen);
      if (profileForMember) {
        setDietType(profileForMember.diet_type);
      }
    } catch (_err) {
      setDietProfiles([]);
      setDinnerHistory([]);
    }

    try {
      const plan = await callApi<DinnerPlan>(`/planning/dinner/today?family_id=${familyId}`, {}, activeSession);
      setDinnerPlan(plan);
      const candidateRows = await callApi<{ candidates: DinnerCandidate[] }>(
        `/planning/dinner/candidates?plan_id=${plan.id}&family_id=${familyId}`,
        {},
        activeSession,
      );
      setDinnerCandidates(candidateRows.candidates || []);
    } catch (_err) {
      setDinnerPlan(null);
      setDinnerCandidates([]);
    }

    if (templates.templates[0]) {
      setTemplateText((templates.templates[0].items || []).join("\n"));
    }

    const ruleMap = new Map(rules.rules.map((r) => [r.rule_key, !!r.is_enabled]));
    setSensitivePrivateOnly(ruleMap.get("SENSITIVE_ONLY_PRIVATE_CHANNEL") ?? true);
    setAdultRequiresOptin(ruleMap.get("ADULT_CONTENT_REQUIRES_OPT_IN") ?? true);
    setChildAdultBlock(ruleMap.get("CHILD_ADULT_CONTENT_BLOCK") ?? true);
    const assignmentRule = rules.rules.find((r) => r.rule_key === "TASK_ASSIGNMENT")?.config_json || {};
    setDoneWeight(Number(assignmentRule.recent_done_weight ?? 10));
    setBusyWeight(Number(assignmentRule.busy_minute_weight ?? 1));
    setDailyWeight(Number(assignmentRule.daily_load_weight ?? 25));
    setMaxTasksPerDay(Number(assignmentRule.max_tasks_per_day ?? 6));

    if (chosen) {
      const pref = await callApi<{ member_id: string; is_enabled: boolean; adult_opt_in: boolean }>(
        `/nudges/prefs?member_id=${chosen}`,
        {},
        activeSession,
      );
      setNudgeEnabled(pref.is_enabled);
      setAdultOptIn(pref.adult_opt_in);

      const calendar = await callApi<{ member_id: string; intervals: Array<{ start: string; end: string }> }>(
        `/calendar/today?member_id=${chosen}`,
        {},
        activeSession,
      );
      setCalendarIntervals(calendar.intervals || []);

      const game = await callApi<GamificationSummary>(
        `/kids/gamification/summary?family_id=${familyId}&member_id=${chosen}`,
        {},
        activeSession,
      );
      setGamification(game);
    }
  }

  useEffect(() => {
    if (!session || !selectedMemberId) return;
    (async () => {
      try {
        const pref = await callApi<{ member_id: string; is_enabled: boolean; adult_opt_in: boolean }>(
          `/nudges/prefs?member_id=${selectedMemberId}`,
          {},
          session,
        );
        setNudgeEnabled(pref.is_enabled);
        setAdultOptIn(pref.adult_opt_in);

        const calendar = await callApi<{ member_id: string; intervals: Array<{ start: string; end: string }> }>(
          `/calendar/today?member_id=${selectedMemberId}`,
          {},
          session,
        );
        setCalendarIntervals(calendar.intervals || []);

        const game = await callApi<GamificationSummary>(
          `/kids/gamification/summary?family_id=${familyId}&member_id=${selectedMemberId}`,
          {},
          session,
        );
        setGamification(game);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Beklenmeyen hata");
      }
    })();
  }, [session, selectedMemberId, familyId]);

  async function login() {
    try {
      setError(null);
      const data = await callApi<{ session: string; family_id: string }>("/auth/pin/login", {
        method: "POST",
        body: JSON.stringify({ family_id: familyId, pin }),
      });
      setSession(data.session);
      await loadDashboard(data.session);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Giris basarisiz");
    }
  }

  async function logout() {
    if (!session) return;
    await callApi<{ status: string }>("/auth/logout", { method: "POST" }, session);
    setSession(null);
  }

  async function saveSettings() {
    if (!session) return;
    await callApi("/family", {
      method: "PUT",
      body: JSON.stringify({ family_id: familyId, name: familyName, timezone }),
    });
    await callApi(
      "/family/settings",
      {
        method: "PUT",
        body: JSON.stringify({
          family_id: familyId,
          language,
          week_starts_on: weekStart,
          quiet_hours_start: quietStart,
          quiet_hours_end: quietEnd,
        }),
      },
      session,
    );
    await loadDashboard(session);
  }

  async function saveRulesAndNudges() {
    if (!session || !selectedMemberId) return;
    await Promise.all([
      callApi(
        "/family/rules",
        {
          method: "PUT",
          body: JSON.stringify({ family_id: familyId, rule_key: "SENSITIVE_ONLY_PRIVATE_CHANNEL", is_enabled: sensitivePrivateOnly }),
        },
        session,
      ),
      callApi(
        "/family/rules",
        {
          method: "PUT",
          body: JSON.stringify({ family_id: familyId, rule_key: "ADULT_CONTENT_REQUIRES_OPT_IN", is_enabled: adultRequiresOptin }),
        },
        session,
      ),
      callApi(
        "/family/rules",
        {
          method: "PUT",
          body: JSON.stringify({ family_id: familyId, rule_key: "CHILD_ADULT_CONTENT_BLOCK", is_enabled: childAdultBlock }),
        },
        session,
      ),
      callApi(
        "/family/rules",
        {
          method: "PUT",
          body: JSON.stringify({
            family_id: familyId,
            rule_key: "TASK_ASSIGNMENT",
            is_enabled: true,
            config_json: {
              recent_done_weight: doneWeight,
              busy_minute_weight: busyWeight,
              daily_load_weight: dailyWeight,
              max_tasks_per_day: maxTasksPerDay,
              parents_only: true,
              active_only: true,
            },
          }),
        },
        session,
      ),
      callApi(
        "/nudges/prefs",
        {
          method: "PUT",
          body: JSON.stringify({ member_id: selectedMemberId, is_enabled: nudgeEnabled, adult_opt_in: adultOptIn }),
        },
        session,
      ),
    ]);
  }

  async function linkGroup() {
    await callApi("/telegram/link-group", {
      method: "POST",
      body: JSON.stringify({ family_id: familyId, telegram_chat_id: Number(groupChatId) }),
    });
    if (session) await loadDashboard(session);
  }

  async function linkPrivate() {
    if (!selectedMemberId) return;
    await callApi("/telegram/link-private", {
      method: "POST",
      body: JSON.stringify({ family_id: familyId, telegram_chat_id: Number(privateChatId), member_id: selectedMemberId }),
    });
    if (session) await loadDashboard(session);
  }

  async function draftPlan() {
    await callApi<{ status: string; summary: string }>(`/plans/${today}/draft?family_id=${familyId}`, { method: "POST" });
    if (session) await loadDashboard(session);
  }

  async function approvePlan() {
    await callApi(`/plans/${today}/approve`, { method: "POST", body: JSON.stringify({ family_id: familyId }) });
    if (session) await loadDashboard(session);
  }

  async function savePlanSummary() {
    await callApi(`/plans/${today}/edit`, {
      method: "POST",
      body: JSON.stringify({ family_id: familyId, summary_text: planSummary }),
    });
    if (session) await loadDashboard(session);
  }

  async function toggleTask(task: Task) {
    const endpoint = task.status === "DONE" ? "undo" : "done";
    await callApi(`/tasks/${task.id}/${endpoint}`, {
      method: "POST",
      body: JSON.stringify({ family_id: familyId }),
    });
    if (session) await loadDashboard(session);
  }

  async function createTaskUnassigned() {
    if (!newTaskTitle.trim()) return;
    await callApi("/tasks", {
      method: "POST",
      body: JSON.stringify({
        family_id: familyId,
        date_query: today,
        title: newTaskTitle.trim(),
        category: "CHORES",
        assigned_to_member_id: null,
        source: "PANEL",
      }),
    });
    setNewTaskTitle("");
    if (session && autoAssignAfterCreate) {
      await runAssignmentWorker();
      return;
    }
    if (session) await loadDashboard(session);
  }

  async function runAssignmentWorker() {
    if (!session) return;
    const result = await callApi<{ open_count: number; assigned_count: number }>(
      `/tasks/assign/worker?family_id=${familyId}&date_query=${today}`,
      { method: "POST" },
      session,
    );
    setWorkerInfo(`${result.assigned_count}/${result.open_count} acik gorev atandi`);
    await loadDashboard(session);
  }

  function taskAssignmentReason(task: Task): string | null {
    if (!task.assigned_to_member_id) return null;
    const hit = suggestions.find(
      (s) => s.title.toLowerCase() === task.title.toLowerCase() && s.assigned_to_member_id === task.assigned_to_member_id,
    );
    return hit?.reason || null;
  }

  async function createBulkTasks() {
    const titles = bulkTaskText
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    if (titles.length === 0) return;

    await Promise.all(
      titles.map((title) =>
        callApi("/tasks", {
          method: "POST",
          body: JSON.stringify({
            family_id: familyId,
            date_query: today,
            title,
            category: "CHORES",
            assigned_to_member_id: null,
            source: "PANEL_BULK",
          }),
        }),
      ),
    );

    setBulkTaskText("");
    if (session && autoAssignAfterBulk) {
      await runAssignmentWorker();
      return;
    }
    if (session) await loadDashboard(session);
  }

  async function refreshSuggestions() {
    if (!session) return;
    const data = await callApi<{ suggestions: Suggestion[] }>(
      `/tasks/suggestions?family_id=${familyId}&date_query=${today}`,
      {},
      session,
    );
    setSuggestions(data.suggestions || []);
  }

  async function applySuggestions() {
    if (!session) return;
    await callApi(
      "/tasks/suggestions/apply",
      {
        method: "POST",
        body: JSON.stringify({ family_id: familyId, date_query: today, suggestions }),
      },
      session,
    );
    await loadDashboard(session);
  }

  async function saveTemplate() {
    if (!session) return;
    const items = templateText
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean);
    await callApi(
      "/kids/templates",
      {
        method: "POST",
        body: JSON.stringify({ family_id: familyId, name: "varsayilan-gunluk", items, is_default: true, is_active: true }),
      },
      session,
    );
    await loadDashboard(session);
  }

  async function uploadSnapshot() {
    if (!selectedMemberId) return;
    const data = await callApi<{ snapshot_id: string }>("/calendar/snapshots/upload", {
      method: "POST",
      body: JSON.stringify({
        family_id: familyId,
        member_id: selectedMemberId,
        date_hint: today,
        telegram_chat_id: Number(snapshotChatId),
        intervals: [{ start: snapshotStart, end: snapshotEnd }],
      }),
    });
    setSnapshotId(data.snapshot_id);
  }

  async function confirmSnapshot(action: "CONFIRM" | "REJECT") {
    if (!snapshotId || !session) return;
    await callApi(`/calendar/snapshots/${snapshotId}/confirm`, {
      method: "POST",
      body: JSON.stringify({ action }),
    });
    await loadDashboard(session);
  }

  async function generateNudge() {
    if (!selectedMemberId) return;
    await callApi("/nudges/generate", {
      method: "POST",
      body: JSON.stringify({ family_id: familyId, member_id: selectedMemberId, sensitivity: adultOptIn ? "adult" : "romantic" }),
    });
    if (session) await loadDashboard(session);
  }

  async function redeemReward(rewardId: string) {
    if (!session) return;
    await callApi(`/parent/rewards/${rewardId}/redeem?family_id=${familyId}`, { method: "POST" }, session);
    await loadDashboard(session);
  }

  async function saveDietProfile() {
    if (!session || !dietMemberId) return;
    await callApi(
      `/planning/diet-profile/${dietMemberId}`,
      {
        method: "PUT",
        body: JSON.stringify({ family_id: familyId, diet_type: dietType, allergens: [], restrictions: [], macro_targets: {}, notes: null }),
      },
      session,
    );
    await loadDashboard(session);
  }

  async function runDinnerPlan() {
    if (!session) return;
    await callApi(`/planning/dinner/run?family_id=${familyId}`, { method: "POST" }, session);
    await loadDashboard(session);
  }

  async function finalizeDinnerPlan() {
    if (!session || !dinnerPlan) return;
    await callApi(
      `/planning/dinner/${dinnerPlan.id}/finalize`,
      { method: "POST", body: JSON.stringify({ family_id: familyId }) },
      session,
    );
    await loadDashboard(session);
  }

  async function voteDinner(vote: "APPROVE" | "REJECT") {
    if (!session || !dinnerPlan || !selectedMemberId) return;
    await callApi(
      `/planning/dinner/${dinnerPlan.id}/vote`,
      {
        method: "POST",
        body: JSON.stringify({ family_id: familyId, member_id: selectedMemberId, vote, note: "panel" }),
      },
      session,
    );
    await loadDashboard(session);
  }

  if (!session) {
    return (
      <main className="shell stack">
        <section className="phone">
          <div className="phone-top" />
          <div className="phone-body stack">
            <h1 style={{ margin: 0 }}>Parent Login</h1>
            <input className="input" value={familyId} onChange={(e) => setFamilyId(e.target.value)} placeholder="family_id" />
            <input className="input" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="PIN" inputMode="numeric" />
            <button className="btn" onClick={login}>Giris yap</button>
            {error ? <p style={{ color: "#b91c1c", margin: 0 }}>{error}</p> : null}
          </div>
        </section>
      </main>
    );
  }

  return (
    <main className="shell stack">
      <section className="hero stack">
        <div className="row">
          <span className="badge">{familyName}</span>
          <button className="btn ghost" onClick={logout}>Cikis</button>
        </div>
        <p style={{ margin: 0 }}>Telegram first panel, backend endpointlerine bagli canli demo.</p>
        {error ? <p style={{ color: "#ffd8d8", margin: 0 }}>{error}</p> : null}
      </section>

      <section className="card stack" id="telegram">
        <h2 style={{ margin: 0 }}>Telegram kanallari</h2>
        <div className="row">
          <input className="input" value={groupChatId} onChange={(e) => setGroupChatId(e.target.value)} placeholder="Group chat id" />
          <button className="btn" onClick={linkGroup}>Group bagla</button>
        </div>
        <div className="row">
          <input className="input" value={privateChatId} onChange={(e) => setPrivateChatId(e.target.value)} placeholder="Private chat id" />
          <button className="btn secondary" onClick={linkPrivate} disabled={!selectedMemberId}>Private bagla</button>
        </div>
        <div className="stack">
          {channels.map((c) => (
            <div className="task-item row" key={`${c.telegram_chat_id}-${c.type}`}>
              <span>{c.type}</span>
              <span className="muted">{c.telegram_chat_id}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="card stack" id="plan">
        <h2 style={{ margin: 0 }}>Plan ve gorevler</h2>
        <div className="row">
          <button className="btn ghost" onClick={draftPlan}>Draft yenile</button>
          <button className="btn" onClick={approvePlan}>Approve</button>
        </div>
        {workerInfo ? <small className="muted">{workerInfo}</small> : null}
        <div className="row">
          <input
            className="input"
            value={newTaskTitle}
            onChange={(e) => setNewTaskTitle(e.target.value)}
            placeholder="Yeni gorev (varsayilan unassigned)"
          />
          <button className="btn secondary" onClick={createTaskUnassigned}>Gorev ekle</button>
          <button className="btn ghost" onClick={runAssignmentWorker}>Worker assign</button>
        </div>
        <label className="row" style={{ justifyContent: "flex-start", gap: 8 }}>
          <input type="checkbox" checked={autoAssignAfterCreate} onChange={() => setAutoAssignAfterCreate((v) => !v)} />
          <span>Yeni gorev eklendiginde sistemi hemen atama calistirsin</span>
        </label>
        <textarea
          className="input"
          rows={4}
          value={bulkTaskText}
          onChange={(e) => setBulkTaskText(e.target.value)}
          placeholder={"Toplu gorev ekle (her satir bir gorev)\nSofrayi topla\nBulasik makinesi\nKiyafet katla"}
        />
        <div className="row">
          <label className="row" style={{ justifyContent: "flex-start", gap: 8 }}>
            <input type="checkbox" checked={autoAssignAfterBulk} onChange={() => setAutoAssignAfterBulk((v) => !v)} />
            <span>Toplu eklemeden sonra worker assign</span>
          </label>
          <button className="btn secondary" onClick={createBulkTasks}>Toplu gorev olustur</button>
        </div>
        <textarea className="input" rows={3} value={planSummary} onChange={(e) => setPlanSummary(e.target.value)} />
        <button className="btn secondary" onClick={savePlanSummary}>Plan ozeti kaydet</button>
        <div className="progress"><span style={{ width: `${completion}%` }} /></div>
        <div className="stack">
          {tasks.map((task) => (
            <div className="task-item row" key={task.id}>
              <span>
                {task.title}
                <small className="muted" style={{ marginLeft: 8 }}>
                  {task.assigned_to_member_id ? `assigned:${memberNameById.get(task.assigned_to_member_id) || task.assigned_to_member_id.slice(0, 8)}` : "unassigned"}
                </small>
                {taskAssignmentReason(task) ? <small className="muted" style={{ marginLeft: 8 }}>- {taskAssignmentReason(task)}</small> : null}
              </span>
              <button className="btn ghost" onClick={() => toggleTask(task)}>
                {task.status === "DONE" ? "Undo" : "Done"}
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="card stack" id="suggestions">
        <div className="row">
          <h2 style={{ margin: 0 }}>Akilli gorev onerileri</h2>
          <button className="btn ghost" onClick={refreshSuggestions}>Yenile</button>
        </div>
        <small className="muted">Takvim uygunlugu + son 14 gun is yukune gore dagitim yapilir.</small>
        <div className="stack">
          {suggestions.map((s, idx) => (
            <div className="task-item stack" key={`${s.title}-${idx}`}>
              <div className="row">
                <strong>{s.title}</strong>
                <span className="badge">{s.assigned_to_display_name || s.assigned_to_member_id}</span>
              </div>
              <small className="muted">{s.reason}</small>
            </div>
          ))}
        </div>
        <button className="btn secondary" onClick={applySuggestions} disabled={suggestions.length === 0}>Onerileri gorevlere uygula</button>
      </section>

      <section className="card stack" id="members-rules">
        <h2 style={{ margin: 0 }}>Uye, nudge ve kurallar</h2>
        <select className="select" value={selectedMemberId} onChange={(e) => setSelectedMemberId(e.target.value)}>
          {members.map((m) => (
            <option key={m.id} value={m.id}>{m.display_name} ({m.role})</option>
          ))}
        </select>
        <div className="row"><span>Nudge aktif</span><input type="checkbox" checked={nudgeEnabled} onChange={() => setNudgeEnabled((v) => !v)} /></div>
        <div className="row"><span>Adult opt-in</span><input type="checkbox" checked={adultOptIn} onChange={() => setAdultOptIn((v) => !v)} /></div>
        <div className="row"><span>Sensitive only private</span><input type="checkbox" checked={sensitivePrivateOnly} onChange={() => setSensitivePrivateOnly((v) => !v)} /></div>
        <div className="row"><span>Adult content requires opt-in</span><input type="checkbox" checked={adultRequiresOptin} onChange={() => setAdultRequiresOptin((v) => !v)} /></div>
        <div className="row"><span>Child adult block</span><input type="checkbox" checked={childAdultBlock} onChange={() => setChildAdultBlock((v) => !v)} /></div>
        <h3 style={{ margin: "8px 0 0" }}>Task assignment rules</h3>
        <div className="row"><span>Recent done weight</span><input className="input" style={{ maxWidth: 80 }} value={doneWeight} onChange={(e) => setDoneWeight(Number(e.target.value || 0))} /></div>
        <div className="row"><span>Busy minute weight</span><input className="input" style={{ maxWidth: 80 }} value={busyWeight} onChange={(e) => setBusyWeight(Number(e.target.value || 0))} /></div>
        <div className="row"><span>Daily load weight</span><input className="input" style={{ maxWidth: 80 }} value={dailyWeight} onChange={(e) => setDailyWeight(Number(e.target.value || 0))} /></div>
        <div className="row"><span>Max tasks per day</span><input className="input" style={{ maxWidth: 80 }} value={maxTasksPerDay} onChange={(e) => setMaxTasksPerDay(Number(e.target.value || 1))} /></div>
        <div className="row">
          <button className="btn secondary" onClick={saveRulesAndNudges}>Kural ve nudge kaydet</button>
          <button className="btn" onClick={generateNudge} disabled={!selectedMember}>Nudge generate</button>
        </div>
      </section>

      <PlanningDinnerCard
        plan={dinnerPlan}
        candidates={dinnerCandidates}
        onRun={runDinnerPlan}
        onFinalize={finalizeDinnerPlan}
        onVoteApprove={() => voteDinner("APPROVE")}
        onVoteReject={() => voteDinner("REJECT")}
      />

      <DietProfilesCard
        members={members}
        profiles={dietProfiles}
        selectedMemberId={dietMemberId}
        selectedDietType={dietType}
        onSelectMember={setDietMemberId}
        onSelectDietType={setDietType}
        onSave={saveDietProfile}
      />

      <DinnerHistoryCard history={dinnerHistory} />

      <section className="card stack" id="kids-template">
        <h2 style={{ margin: 0 }}>Kids template</h2>
        <textarea className="input" rows={5} value={templateText} onChange={(e) => setTemplateText(e.target.value)} />
        <button className="btn secondary" onClick={saveTemplate}>Template kaydet</button>
      </section>

      <section className="card stack" id="gamification">
        <h2 style={{ margin: 0 }}>Gamification 2.0</h2>
        <div className="row">
          <span>Current streak</span>
          <strong>{gamification?.current_streak ?? 0}</strong>
        </div>
        <div className="row">
          <span>Best streak</span>
          <strong>{gamification?.best_streak ?? 0}</strong>
        </div>
        <div className="row">
          <span>Total points</span>
          <strong>{gamification?.total_points ?? 0}</strong>
        </div>
        <h3 style={{ margin: 0 }}>Parent reward queue</h3>
        <div className="stack">
          {(gamification?.rewards || []).map((reward) => (
            <div className="task-item row" key={reward.id}>
              <span>{reward.reward_key}</span>
              {reward.status === "PENDING" ? (
                <button className="btn" onClick={() => redeemReward(reward.id)}>Redeem</button>
              ) : (
                <span className="badge">{reward.status}</span>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="card stack" id="calendar">
        <h2 style={{ margin: 0 }}>Takvim snapshot</h2>
        <div className="row">
          <input className="input" value={snapshotChatId} onChange={(e) => setSnapshotChatId(e.target.value)} placeholder="telegram_chat_id" />
          <input className="input" value={snapshotStart} onChange={(e) => setSnapshotStart(e.target.value)} placeholder="10:00" />
          <input className="input" value={snapshotEnd} onChange={(e) => setSnapshotEnd(e.target.value)} placeholder="11:00" />
        </div>
        <div className="row">
          <button className="btn" onClick={uploadSnapshot} disabled={!selectedMemberId}>Upload</button>
          <button className="btn secondary" onClick={() => confirmSnapshot("CONFIRM")} disabled={!snapshotId}>Confirm</button>
          <button className="btn danger" onClick={() => confirmSnapshot("REJECT")} disabled={!snapshotId}>Reject</button>
        </div>
        <small className="muted">Snapshot id: {snapshotId || "-"}</small>
        <div className="stack">
          {calendarIntervals.map((i, idx) => (
            <div className="task-item" key={`${i.start}-${i.end}-${idx}`}>{i.start} - {i.end}</div>
          ))}
        </div>
      </section>

      <section className="card stack" id="settings">
        <h2 style={{ margin: 0 }}>Aile ayarlari</h2>
        <input className="input" value={familyName} onChange={(e) => setFamilyName(e.target.value)} placeholder="Aile adi" />
        <input className="input" value={timezone} onChange={(e) => setTimezone(e.target.value)} placeholder="Europe/Istanbul" />
        <input className="input" value={language} onChange={(e) => setLanguage(e.target.value)} placeholder="tr" />
        <select className="select" value={weekStart} onChange={(e) => setWeekStart(e.target.value)}>
          <option value="MONDAY">MONDAY</option>
          <option value="SUNDAY">SUNDAY</option>
        </select>
        <input className="input" value={quietStart} onChange={(e) => setQuietStart(e.target.value)} placeholder="23:00:00" />
        <input className="input" value={quietEnd} onChange={(e) => setQuietEnd(e.target.value)} placeholder="07:30:00" />
        <button className="btn" onClick={saveSettings}>Ayar kaydet</button>
      </section>

      <section className="card stack" id="sync-events">
        <h2 style={{ margin: 0 }}>Telegram x Panel sync log</h2>
        <div className="stack">
          {syncEvents.map((evt) => (
            <div className="task-item row" key={evt.id}>
              <span>{evt.event_type}</span>
              <small className="muted">{evt.direction}</small>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
