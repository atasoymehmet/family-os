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

type Props = {
  plan: DinnerPlan | null;
  candidates: DinnerCandidate[];
  onRun: () => Promise<void>;
  onFinalize: () => Promise<void>;
  onVoteApprove: () => Promise<void>;
  onVoteReject: () => Promise<void>;
};

export default function PlanningDinnerCard({
  plan,
  candidates,
  onRun,
  onFinalize,
  onVoteApprove,
  onVoteReject,
}: Props) {
  return (
    <section className="card stack" id="planlamalar-dinner">
      <div className="row">
        <h2 style={{ margin: 0 }}>Planlamalar</h2>
        <span className="badge">Aksam yemegi</span>
      </div>
      <div className="row">
        <button className="btn" onClick={() => void onRun()}>AI plan olustur</button>
        <button className="btn secondary" onClick={() => void onFinalize()} disabled={!plan}>Durumu finalize et</button>
      </div>
      {plan ? (
        <>
          <div className="task-item stack">
            <div className="row">
              <strong>{plan.chosen_meal_name || "-"}</strong>
              <span className="badge">attempt {plan.attempt_no}</span>
            </div>
            <small className="muted">Durum: {plan.status}</small>
            {plan.ai_reasoning_summary ? <small className="muted">{plan.ai_reasoning_summary}</small> : null}
          </div>
          <div className="row">
            <button className="btn" onClick={() => void onVoteApprove()}>Onayla</button>
            <button className="btn danger" onClick={() => void onVoteReject()}>Reddet</button>
          </div>
          <div className="stack">
            {candidates.map((candidate, idx) => (
              <div className="task-item row" key={`${candidate.meal_name}-${idx}`}>
                <span>
                  {candidate.meal_name}
                  {candidate.is_selected ? " (secili)" : ""}
                </span>
                <small className="muted">similarity: {candidate.similarity_score ?? 0}</small>
              </div>
            ))}
          </div>
        </>
      ) : (
        <small className="muted">Bugun icin plan olusturulmadi.</small>
      )}
    </section>
  );
}
