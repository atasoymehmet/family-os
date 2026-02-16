import Link from "next/link";

export default function HomePage() {
  const familyId = "4fa67dc2-a16f-4c5e-bd9e-a4f5cf8f3b12";
  const childId = "5d5abf2f-e609-4d08-9435-f18de73adfd9";
  return (
    <main className="shell stack">
      <section className="hero stack">
        <span className="badge">Family OS - Telegram first</span>
        <h1 style={{ margin: 0 }}>Ebeveynler Telegram ile iletisime devam eder, panel kontrol merkezi olur.</h1>
        <p style={{ margin: 0, opacity: 0.92 }}>
          Bu mockup, gunluk plan, gorev atama, kids akisi, nudge kurallari ve takvim onay akisini mobil oncekli panel olarak gosterir.
        </p>
      </section>

      <section className="split">
        <article className="card stack">
          <h2 style={{ margin: 0 }}>Ana Ebeveyn Paneli</h2>
          <p className="muted" style={{ margin: 0 }}>
            Aile ayarlari, Telegram kanal baglari, plan/task operasyonlari, kids template yonetimi ve kural tabanli nudge denetimleri.
          </p>
          <Link className="btn" href="/parent">
            Panele git
          </Link>
        </article>

        <article className="card stack">
          <h2 style={{ margin: 0 }}>Kids Bugun Ekrani</h2>
          <p className="muted" style={{ margin: 0 }}>
            Cocuk odakli sade akista bugunun checklisti ve ilerleme durumu.
          </p>
          <Link className="btn secondary" href={`/kids/today?token=kids-token&family_id=${familyId}&member_id=${childId}`}>
            Kids ekranini ac
          </Link>
        </article>
      </section>
    </main>
  );
}
