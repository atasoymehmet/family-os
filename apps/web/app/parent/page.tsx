"use client";

import { useEffect, useMemo, useState } from "react";

const DEFAULT_FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12";
const API = "/backend/api";

type TabKey = "tasks" | "telegram" | "monitoring" | "settings";

type Member = { id: string; role: string; display_name: string; is_active: boolean };
type Task = { id: string; title: string; status: string; assigned_to_member_id: string | null };
type Channel = { telegram_chat_id: number; type: string; member_id: string | null };
type Suggestion = {
  title: string;
  assigned_to_member_id: string;
  assigned_to_display_name?: string;
  reason: string;
};
type SyncEvent = { id: string; direction: string; event_type: string; created_at: string };
type DinnerPlan = {
  id: string;
  attempt_no: number;
  status: string;
  chosen_meal_name: string | null;
  ai_reasoning_summary: string | null;
  decision_reason?: string | null;
};
type DinnerCandidate = {
  meal_name: string;
  similarity_score?: number;
  is_selected?: boolean;
};
type DinnerHistoryItem = {
  served_date: string;
  meal_name: string;
};

type TaskModalMode = "single" | "bulk";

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

function tabLabel(tab: TabKey): string {
  if (tab === "tasks") return "Gorevler";
  if (tab === "telegram") return "Telegram";
  if (tab === "monitoring") return "Monitoring";
  return "Settings";
}

export default function ParentDashboardPage() {
  const [activeTab, setActiveTab] = useState<TabKey>("tasks");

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
  const [templateText, setTemplateText] = useState("Dis fircala\nCantani hazirla\n30 dk kitap oku");

  const [channels, setChannels] = useState<Channel[]>([]);
  const [groupChatId, setGroupChatId] = useState("-1001234567890");
  const [privateChatId, setPrivateChatId] = useState("200001");

  const [planSummary, setPlanSummary] = useState("");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [workerInfo, setWorkerInfo] = useState<string | null>(null);

  const [dinnerPlan, setDinnerPlan] = useState<DinnerPlan | null>(null);
  const [dinnerCandidates, setDinnerCandidates] = useState<DinnerCandidate[]>([]);
  const [dinnerHistory, setDinnerHistory] = useState<DinnerHistoryItem[]>([]);
  const [syncEvents, setSyncEvents] = useState<SyncEvent[]>([]);

  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [taskModalMode, setTaskModalMode] = useState<TaskModalMode>("single");
  const [newTaskTitle, setNewTaskTitle] = useState("");
  const [bulkTaskText, setBulkTaskText] = useState("");
  const [autoAssignAfterCreate, setAutoAssignAfterCreate] = useState(true);
  const [autoAssignAfterBulk, setAutoAssignAfterBulk] = useState(true);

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
      callApi<{ rules: Array<{ rule_key: string; is_enabled: boolean; config_json?: Record<string, number | boolean> }> }>(
        `/family/rules?family_id=${familyId}`,
        {},
        activeSession,
      ),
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

    setChannels(channelRows.channels);
    setPlanSummary(plan.summary);
    setTasks(taskRows.tasks);
    setSyncEvents(events.events || []);
    setSuggestions(initialSuggestions.suggestions || []);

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

    try {
      const [history, todayPlan] = await Promise.all([
        callApi<{ history: DinnerHistoryItem[] }>(`/planning/dinner/history?family_id=${familyId}&days=30`, {}, activeSession),
        callApi<DinnerPlan>(`/planning/dinner/today?family_id=${familyId}`, {}, activeSession),
      ]);
      setDinnerHistory(history.history || []);
      setDinnerPlan(todayPlan);
      const candidateRows = await callApi<{ candidates: DinnerCandidate[] }>(
        `/planning/dinner/candidates?plan_id=${todayPlan.id}&family_id=${familyId}`,
        {},
        activeSession,
      );
      setDinnerCandidates(candidateRows.candidates || []);
    } catch (_err) {
      setDinnerPlan(null);
      setDinnerCandidates([]);
      setDinnerHistory([]);
    }

    if (chosen) {
      const pref = await callApi<{ member_id: string; is_enabled: boolean; adult_opt_in: boolean }>(
        `/nudges/prefs?member_id=${chosen}`,
        {},
        activeSession,
      );
      setNudgeEnabled(pref.is_enabled);
      setAdultOptIn(pref.adult_opt_in);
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
      } catch (err) {
        setError(err instanceof Error ? err.message : "Beklenmeyen hata");
      }
    })();
  }, [session, selectedMemberId]);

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
    await loadDashboard(session);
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

  async function refreshSuggestions() {
    if (!session) return;
    const data = await callApi<{ suggestions: Suggestion[] }>(`/tasks/suggestions?family_id=${familyId}&date_query=${today}`, {}, session);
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

  async function submitSingleTask() {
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
    } else if (session) {
      await loadDashboard(session);
    }
    setTaskModalOpen(false);
  }

  async function submitBulkTasks() {
    const titles = bulkTaskText
      .split("\n")
      .map((value) => value.trim())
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
    } else if (session) {
      await loadDashboard(session);
    }
    setTaskModalOpen(false);
  }

  async function saveTemplate() {
    if (!session) return;
    const items = templateText
      .split("\n")
      .map((value) => value.trim())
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

  function taskAssignmentReason(task: Task): string | null {
    if (!task.assigned_to_member_id) return null;
    const hit = suggestions.find(
      (suggestion) => suggestion.title.toLowerCase() === task.title.toLowerCase() && suggestion.assigned_to_member_id === task.assigned_to_member_id,
    );
    return hit?.reason || null;
  }

  function openTaskModal(mode: TaskModalMode) {
    setTaskModalMode(mode);
    setTaskModalOpen(true);
  }

  if (!session) {
    return (
      <main className="ios-shell stack">
        <section className="login-card stack">
          <div className="chip">Parent Login</div>
          <h1 className="title">Family OS Parent Panel</h1>
          <p className="subtitle">PIN ile giris yap ve aile aksiyonlarini tek panelden yonet.</p>
          <input className="field" value={familyId} onChange={(event) => setFamilyId(event.target.value)} placeholder="family_id" />
          <input className="field" value={pin} onChange={(event) => setPin(event.target.value)} placeholder="PIN" inputMode="numeric" />
          <button className="primary-btn" onClick={login}>Giris yap</button>
          {error ? <p className="danger-text">{error}</p> : null}
        </section>
      </main>
    );
  }

  return (
    <main className="ios-shell stack">
      <section className="hero-card stack">
        <div className="row">
          <div>
            <h1 className="hero-title">{familyName}</h1>
            <p className="subtitle">{timezone} - Parent cockpit</p>
          </div>
          <button className="ghost-btn" onClick={logout}>Cikis</button>
        </div>
        {error ? <p className="danger-text">{error}</p> : null}
      </section>

      <section className="tabbar" aria-label="Parent panel tabs">
        {(["tasks", "telegram", "monitoring", "settings"] as TabKey[]).map((tab) => (
          <button
            key={tab}
            className={tab === activeTab ? "tab-btn active" : "tab-btn"}
            onClick={() => setActiveTab(tab)}
            type="button"
          >
            {tabLabel(tab)}
          </button>
        ))}
      </section>

      {activeTab === "tasks" ? (
        <section className="pane stack">
          <div className="card stack">
            <div className="row">
              <h2 className="card-title">Plan ve gorevler</h2>
              <div className="row compact">
                <button className="ghost-btn" onClick={draftPlan}>Draft yenile</button>
                <button className="primary-btn" onClick={approvePlan}>Approve</button>
              </div>
            </div>
            <textarea className="field textarea" rows={3} value={planSummary} onChange={(event) => setPlanSummary(event.target.value)} />
            <div className="row compact">
              <button className="soft-btn" onClick={savePlanSummary}>Plan ozetini kaydet</button>
              <button className="ghost-btn" onClick={runAssignmentWorker}>Worker assign</button>
            </div>
            {workerInfo ? <small className="hint">{workerInfo}</small> : null}
            <div className="progress-track"><span style={{ width: `${completion}%` }} /></div>
          </div>

          <div className="card stack">
            <div className="row">
              <h2 className="card-title">Gorev aksiyonlari</h2>
              <div className="row compact">
                <button className="primary-btn" onClick={() => openTaskModal("single")}>Tek gorev ekle</button>
                <button className="soft-btn" onClick={() => openTaskModal("bulk")}>Toplu gorev modal</button>
              </div>
            </div>
            <small className="hint">Modal akisi: once olustur, istersen otomatik atama calistir.</small>
          </div>

          <div className="card stack">
            <div className="row">
              <h2 className="card-title">Akilli gorev onerileri</h2>
              <div className="row compact">
                <button className="ghost-btn" onClick={refreshSuggestions}>Yenile</button>
                <button className="soft-btn" onClick={applySuggestions} disabled={suggestions.length === 0}>Uygula</button>
              </div>
            </div>
            <div className="stack">
              {suggestions.map((suggestion, index) => (
                <div className="list-item" key={`${suggestion.title}-${index}`}>
                  <div className="row">
                    <strong>{suggestion.title}</strong>
                    <span className="chip">{suggestion.assigned_to_display_name || suggestion.assigned_to_member_id}</span>
                  </div>
                  <small className="hint">{suggestion.reason}</small>
                </div>
              ))}
            </div>
          </div>

          <div className="card stack">
            <h2 className="card-title">Bugunun gorev listesi</h2>
            <div className="stack">
              {tasks.map((task) => (
                <div className="list-item" key={task.id}>
                  <div className="row">
                    <div className="stack compact-gap">
                      <strong>{task.title}</strong>
                      <small className="hint">
                        {task.assigned_to_member_id
                          ? `assigned: ${memberNameById.get(task.assigned_to_member_id) || task.assigned_to_member_id.slice(0, 8)}`
                          : "unassigned"}
                        {taskAssignmentReason(task) ? ` - ${taskAssignmentReason(task)}` : ""}
                      </small>
                    </div>
                    <button className="ghost-btn" onClick={() => toggleTask(task)}>{task.status === "DONE" ? "Undo" : "Done"}</button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      ) : null}

      {activeTab === "telegram" ? (
        <section className="pane stack">
          <div className="card stack">
            <h2 className="card-title">Telegram entegre sihirbazi</h2>
            <p className="hint">Burada bagladigin kanallar Telegram mesajlari ile panel verisini esler. Dinner kararlari Telegram uzerinden yonetilir.</p>

            <div className="wizard-step stack">
              <h3 className="step-title">Adim 1 - Aile grup kanali</h3>
              <p className="hint">Grup kanalina plan duyurulari ve ortak bildirimler gider.</p>
              <div className="row">
                <input className="field" value={groupChatId} onChange={(event) => setGroupChatId(event.target.value)} placeholder="Group chat id" />
                <button className="primary-btn" onClick={linkGroup}>Grup kanalini bagla</button>
              </div>
            </div>

            <div className="wizard-step stack">
              <h3 className="step-title">Adim 2 - Uye ozel kanali</h3>
              <p className="hint">Ozel kanal uyeye ozel nudge ve hassas bildirimler icin kullanilir.</p>
              <div className="row">
                <select className="field" value={selectedMemberId} onChange={(event) => setSelectedMemberId(event.target.value)}>
                  {members.map((member) => (
                    <option key={member.id} value={member.id}>{member.display_name} ({member.role})</option>
                  ))}
                </select>
                <input className="field" value={privateChatId} onChange={(event) => setPrivateChatId(event.target.value)} placeholder="Private chat id" />
                <button className="soft-btn" onClick={linkPrivate} disabled={!selectedMemberId}>Uye ozel kanalini bagla</button>
              </div>
            </div>

            <div className="wizard-step stack">
              <h3 className="step-title">Adim 3 - Baglanti dogrulama</h3>
              <p className="hint">Asagida bagli channel tiplerini gorursun. Hata olursa chat id ve bot yetkilerini kontrol et.</p>
              <div className="stack">
                {channels.map((channel) => (
                  <div className="list-item row" key={`${channel.telegram_chat_id}-${channel.type}`}>
                    <span>{channel.type}</span>
                    <span className="chip">{channel.telegram_chat_id}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>
      ) : null}

      {activeTab === "monitoring" ? (
        <section className="pane stack">
          <div className="card stack">
            <h2 className="card-title">Planlamalar - dinner monitor</h2>
            <p className="hint">Bu bolum sadece izleme amaclidir. Parent secimleri Telegram mesajlari uzerinden yapilir.</p>
            {dinnerPlan ? (
              <div className="list-item stack">
                <div className="row">
                  <strong>{dinnerPlan.chosen_meal_name || "AI yemek secimi"}</strong>
                  <span className="chip">attempt {dinnerPlan.attempt_no}</span>
                </div>
                <small className="hint">Durum: {dinnerPlan.status}</small>
                {dinnerPlan.ai_reasoning_summary ? <small className="hint">{dinnerPlan.ai_reasoning_summary}</small> : null}
                {dinnerPlan.decision_reason ? <small className="hint">Karar nedeni: {dinnerPlan.decision_reason}</small> : null}
              </div>
            ) : (
              <small className="hint">Bugun icin dinner plan kaydi yok.</small>
            )}

            <h3 className="step-title">Aday yemekler</h3>
            <div className="stack">
              {dinnerCandidates.map((candidate, idx) => (
                <div className="list-item row" key={`${candidate.meal_name}-${idx}`}>
                  <span>{candidate.meal_name}{candidate.is_selected ? " (secili)" : ""}</span>
                  <small className="hint">similarity: {candidate.similarity_score ?? 0}</small>
                </div>
              ))}
            </div>
          </div>

          <div className="card stack">
            <h2 className="card-title">Dinner history (30 gun)</h2>
            <div className="stack">
              {dinnerHistory.map((item, index) => (
                <div className="list-item row" key={`${item.served_date}-${item.meal_name}-${index}`}>
                  <span>{item.meal_name}</span>
                  <small className="hint">{item.served_date}</small>
                </div>
              ))}
            </div>
          </div>

          <details className="card advanced-log">
            <summary>Advanced - Telegram x Panel sync log</summary>
            <div className="stack">
              {syncEvents.map((event) => (
                <div className="list-item row" key={event.id}>
                  <span>{event.event_type}</span>
                  <small className="hint">{event.direction}</small>
                </div>
              ))}
            </div>
          </details>
        </section>
      ) : null}

      {activeTab === "settings" ? (
        <section className="pane stack">
          <div className="card stack">
            <h2 className="card-title">Aile ayarlari</h2>
            <input className="field" value={familyName} onChange={(event) => setFamilyName(event.target.value)} placeholder="Aile adi" />
            <input className="field" value={timezone} onChange={(event) => setTimezone(event.target.value)} placeholder="Europe/Istanbul" />
            <input className="field" value={language} onChange={(event) => setLanguage(event.target.value)} placeholder="tr" />
            <select className="field" value={weekStart} onChange={(event) => setWeekStart(event.target.value)}>
              <option value="MONDAY">MONDAY</option>
              <option value="SUNDAY">SUNDAY</option>
            </select>
            <div className="row">
              <input className="field" value={quietStart} onChange={(event) => setQuietStart(event.target.value)} placeholder="23:00:00" />
              <input className="field" value={quietEnd} onChange={(event) => setQuietEnd(event.target.value)} placeholder="07:30:00" />
            </div>
            <button className="primary-btn" onClick={saveSettings}>Aile ayarlarini kaydet</button>
          </div>

          <div className="card stack">
            <h2 className="card-title">Uye, nudge ve kurallar</h2>
            <select className="field" value={selectedMemberId} onChange={(event) => setSelectedMemberId(event.target.value)}>
              {members.map((member) => (
                <option key={member.id} value={member.id}>{member.display_name} ({member.role})</option>
              ))}
            </select>
            <div className="toggle-row"><span>Nudge aktif</span><input type="checkbox" checked={nudgeEnabled} onChange={() => setNudgeEnabled((value) => !value)} /></div>
            <div className="toggle-row"><span>Adult opt-in</span><input type="checkbox" checked={adultOptIn} onChange={() => setAdultOptIn((value) => !value)} /></div>
            <div className="toggle-row"><span>Sensitive only private</span><input type="checkbox" checked={sensitivePrivateOnly} onChange={() => setSensitivePrivateOnly((value) => !value)} /></div>
            <div className="toggle-row"><span>Adult content requires opt-in</span><input type="checkbox" checked={adultRequiresOptin} onChange={() => setAdultRequiresOptin((value) => !value)} /></div>
            <div className="toggle-row"><span>Child adult block</span><input type="checkbox" checked={childAdultBlock} onChange={() => setChildAdultBlock((value) => !value)} /></div>

            <h3 className="step-title">Assignment ayarlari</h3>
            <div className="row">
              <label className="compact-label">Recent done weight</label>
              <input className="field tiny" value={doneWeight} onChange={(event) => setDoneWeight(Number(event.target.value || 0))} />
            </div>
            <div className="row">
              <label className="compact-label">Busy minute weight</label>
              <input className="field tiny" value={busyWeight} onChange={(event) => setBusyWeight(Number(event.target.value || 0))} />
            </div>
            <div className="row">
              <label className="compact-label">Daily load weight</label>
              <input className="field tiny" value={dailyWeight} onChange={(event) => setDailyWeight(Number(event.target.value || 0))} />
            </div>
            <div className="row">
              <label className="compact-label">Max tasks per day</label>
              <input className="field tiny" value={maxTasksPerDay} onChange={(event) => setMaxTasksPerDay(Number(event.target.value || 1))} />
            </div>
            <button className="soft-btn" onClick={saveRulesAndNudges}>Uye ve kural ayarlarini kaydet</button>
          </div>

          <div className="card stack">
            <h2 className="card-title">Kids template</h2>
            <textarea className="field textarea" rows={5} value={templateText} onChange={(event) => setTemplateText(event.target.value)} />
            <button className="soft-btn" onClick={saveTemplate}>Template kaydet</button>
          </div>
        </section>
      ) : null}

      {taskModalOpen ? (
        <div className="modal-backdrop" role="presentation" onClick={() => setTaskModalOpen(false)}>
          <section className="modal-card" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}>
            <div className="row">
              <h2 className="card-title">Gorev olusturma modal</h2>
              <button className="ghost-btn" onClick={() => setTaskModalOpen(false)}>Kapat</button>
            </div>
            <div className="segmented">
              <button className={taskModalMode === "single" ? "seg-btn active" : "seg-btn"} onClick={() => setTaskModalMode("single")}>Tekli gorev</button>
              <button className={taskModalMode === "bulk" ? "seg-btn active" : "seg-btn"} onClick={() => setTaskModalMode("bulk")}>Toplu gorev</button>
            </div>

            {taskModalMode === "single" ? (
              <div className="stack">
                <input className="field" value={newTaskTitle} onChange={(event) => setNewTaskTitle(event.target.value)} placeholder="Yeni gorev basligi" />
                <label className="toggle-row"><span>Olusturunca worker assign calissin</span><input type="checkbox" checked={autoAssignAfterCreate} onChange={() => setAutoAssignAfterCreate((value) => !value)} /></label>
                <button className="primary-btn" onClick={submitSingleTask}>Gorev olustur</button>
              </div>
            ) : (
              <div className="stack">
                <textarea
                  className="field textarea"
                  rows={6}
                  value={bulkTaskText}
                  onChange={(event) => setBulkTaskText(event.target.value)}
                  placeholder={"Her satira bir gorev yaz\nSofrayi topla\nBulasik makinesi\nKiyafet katla"}
                />
                <label className="toggle-row"><span>Toplu olusturmadan sonra worker assign</span><input type="checkbox" checked={autoAssignAfterBulk} onChange={() => setAutoAssignAfterBulk((value) => !value)} /></label>
                <button className="primary-btn" onClick={submitBulkTasks}>Toplu gorev olustur</button>
              </div>
            )}
          </section>
        </div>
      ) : null}
    </main>
  );
}
