"use client";

import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";

const API = "/backend/api";
const DEFAULT_FAMILY_ID = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12";
const DEFAULT_CHILD_ID = "5d5abf2f-e609-4d08-9435-f18de73adfd9";

type KidItem = { id: string; title: string; done: boolean; points: number };

function toKidItems(items: string[]): KidItem[] {
  return items.map((title, index) => ({
    id: String(index + 1),
    title,
    done: false,
    points: (index + 1) * 10,
  }));
}

export default function KidsTodayClient() {
  const params = useSearchParams();
  const token = params.get("token") || "";
  const familyId = params.get("family_id") || DEFAULT_FAMILY_ID;
  const memberId = params.get("member_id") || DEFAULT_CHILD_ID;

  const [items, setItems] = useState<KidItem[]>(toKidItems(["Dis fircala", "Cantani hazirla", "30 dk kitap oku"]));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (token !== "kids-token") return;
    (async () => {
      try {
        setError(null);
        const res = await fetch(`${API}/kids/today`, {
          headers: { "x-kids-token": token },
          cache: "no-store",
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data?.detail || "Kids verisi alinamadi");
        setItems(toKidItems(Array.isArray(data.items) ? data.items : []));
      } catch (err) {
        setError(err instanceof Error ? err.message : "Beklenmeyen hata");
      }
    })();
  }, [token]);

  const doneCount = useMemo(() => items.filter((x) => x.done).length, [items]);
  const progress = items.length ? Math.round((doneCount / items.length) * 100) : 0;
  const points = useMemo(() => items.filter((x) => x.done).reduce((sum, x) => sum + x.points, 0), [items]);

  async function toggleDone(item: KidItem) {
    const nextDone = !item.done;
    setItems((prev) => prev.map((x) => (x.id === item.id ? { ...x, done: nextDone } : x)));
    if (!nextDone) return;

    const res = await fetch(`${API}/kids/today/items/${item.id}/done`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "x-kids-token": token,
      },
      body: JSON.stringify({
        family_id: familyId,
        member_id: memberId,
        item_title: item.title,
        points: item.points,
      }),
    });
    if (!res.ok) {
      const data = await res.json();
      setError(data?.detail || "Done isareti gonderilemedi");
    }
  }

  if (token !== "kids-token") {
    return (
      <main className="shell stack">
        <section className="phone">
          <div className="phone-top" />
          <div className="phone-body">
            <h1 style={{ margin: 0 }}>Erisim engellendi</h1>
            <p className="muted" style={{ margin: 0 }}>
              Gecerli kids token gerekli.
            </p>
          </div>
        </section>
      </main>
    );
  }

  return (
    <main className="shell stack">
      <section className="phone">
        <div className="phone-top" />
        <div className="phone-body">
          <section className="card stack" style={{ margin: 0 }}>
            <div className="row">
              <span className="badge">Kids mode</span>
              <span className="badge">Lina</span>
            </div>
            <h1 style={{ margin: 0 }}>Bugunun macerasi</h1>
            <p className="muted" style={{ margin: 0 }}>
              Gorevlerini bitir, puan topla, ebeveynlere Telegram uzerinden done akisi gitsin.
            </p>
            <div className="progress">
              <span style={{ width: `${progress}%` }} />
            </div>
            <div className="row">
              <strong>%{progress}</strong>
              <strong>{points} puan</strong>
            </div>
            {error ? <small style={{ color: "#b91c1c" }}>{error}</small> : null}
          </section>

          <section className="stack">
            {items.map((item) => (
              <button
                key={item.id}
                className={`btn ${item.done ? "secondary" : "ghost"}`}
                onClick={() => toggleDone(item)}
                style={{ textAlign: "left" }}
              >
                {item.done ? "✅" : "⬜"} {item.title} - {item.points} puan
              </button>
            ))}
          </section>

          {progress === 100 ? (
            <section className="card stack" style={{ margin: 0 }}>
              <h2 style={{ margin: 0 }}>Super! Tum gorevler bitti.</h2>
              <p className="muted" style={{ margin: 0 }}>
                Telegram uzerinden ebeveynlere otomatik &quot;done&quot; bildirimi gitti.
              </p>
            </section>
          ) : null}
        </div>
      </section>
    </main>
  );
}
