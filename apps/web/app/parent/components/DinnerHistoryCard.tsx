type DinnerHistoryItem = {
  served_date: string;
  meal_name: string;
};

type Props = {
  history: DinnerHistoryItem[];
};

export default function DinnerHistoryCard({ history }: Props) {
  return (
    <section className="card stack" id="planlamalar-history">
      <h2 style={{ margin: 0 }}>Aksam yemegi gecmisi (30 gun)</h2>
      <div className="stack">
        {history.map((item, idx) => (
          <div className="task-item row" key={`${item.served_date}-${item.meal_name}-${idx}`}>
            <span>{item.meal_name}</span>
            <small className="muted">{item.served_date}</small>
          </div>
        ))}
      </div>
    </section>
  );
}
