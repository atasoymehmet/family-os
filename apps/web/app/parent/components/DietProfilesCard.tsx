type Member = { id: string; role: string; display_name: string; is_active: boolean };

type DietProfile = {
  member_id: string;
  diet_type: string;
  allergens: string[];
  restrictions: string[];
  macro_targets: Record<string, string | number | boolean>;
  notes: string | null;
};

type Props = {
  members: Member[];
  profiles: DietProfile[];
  selectedMemberId: string;
  selectedDietType: string;
  onSelectMember: (memberId: string) => void;
  onSelectDietType: (dietType: string) => void;
  onSave: () => Promise<void>;
};

export default function DietProfilesCard({
  members,
  profiles,
  selectedMemberId,
  selectedDietType,
  onSelectMember,
  onSelectDietType,
  onSave,
}: Props) {
  return (
    <section className="card stack" id="planlamalar-diet-profiles">
      <h2 style={{ margin: 0 }}>Beslenme profilleri</h2>
      <select className="select" value={selectedMemberId} onChange={(e) => onSelectMember(e.target.value)}>
        {members.map((member) => (
          <option key={member.id} value={member.id}>{member.display_name}</option>
        ))}
      </select>
      <select className="select" value={selectedDietType} onChange={(e) => onSelectDietType(e.target.value)}>
        <option value="NONE">NONE</option>
        <option value="KETO">KETO</option>
        <option value="BODYBUILDING">BODYBUILDING</option>
        <option value="CHILD_ATHLETE">CHILD_ATHLETE</option>
      </select>
      <button className="btn secondary" onClick={() => void onSave()} disabled={!selectedMemberId}>Diyet profilini kaydet</button>
      <div className="stack">
        {profiles.map((profile) => (
          <div className="task-item row" key={profile.member_id}>
            <span>{profile.member_id}</span>
            <span className="badge">{profile.diet_type}</span>
          </div>
        ))}
      </div>
    </section>
  );
}
