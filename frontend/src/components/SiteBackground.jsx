import { lazy, Suspense, useEffect, useState } from "react";

const LetterGlitch = lazy(() => import("./LetterGlitch.jsx"));

function canRun() {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return false;
  if (window.innerWidth < 900) return false;
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return false;
  }
}

export default function SiteBackground() {
  const [on, setOn] = useState(false);
  useEffect(() => {
    const id = window.setTimeout(() => setOn(canRun()), 600);
    return () => window.clearTimeout(id);
  }, []);
  if (!on) return null;
  return (
    <div className="site-bg" aria-hidden="true">
      <Suspense fallback={null}>
        <LetterGlitch
          baseColor="#8a8a98"
          glitchColors={["#ff6a21", "#ffb33d", "#ff9257"]}
          baseOpacity={0.07}
          glitchAmount={0.22}
          speed={0.8}
          flow={0.6}
          fontSize={14}
          density={0.75}
          cursorRadius={160}
          clickEffect="none"
          centerFade={0.35}
          edgeFade={0.04}
          dpr={1}
        />
      </Suspense>
    </div>
  );
}
