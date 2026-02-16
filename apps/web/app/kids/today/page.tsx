import { Suspense } from "react";

import KidsTodayClient from "./KidsTodayClient";

export default function KidsTodayPage() {
  return (
    <Suspense fallback={<main className="shell"><p>Yukleniyor...</p></main>}>
      <KidsTodayClient />
    </Suspense>
  );
}
