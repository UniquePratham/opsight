import type { Metadata } from "next";
import { Studio } from "@/components/Studio";

export const metadata: Metadata = {
  title: "Studio",
  description:
    "Run the OpsSight pipeline in the browser: generate seeded scenarios, paint dashboards, derive questions, compute reference answers and re-derive them from the painted page.",
};

export default function StudioPage() {
  return (
    <>
      <header className="page-head">
        <div className="page-head__text">
          <p className="eyebrow">The project, running</p>
          <h1>Studio</h1>
          <p className="page-head__lede">
            The pipeline executes here, in this tab. It generates seeded scenarios, paints each
            dashboard into a live DOM, derives questions, computes every reference answer
            deterministically, then re-derives each answer from what was actually painted. No
            server, no model, no network.
          </p>
        </div>
      </header>

      <Studio />
    </>
  );
}
