import { useState, useEffect, useRef, useCallback } from "react";
import "../styles/count-up.css";

const DIGITS = Array.from({ length: 20 }, (_, i) => i % 10);

function useInView(ref) {
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || seen) return undefined;
    if (typeof IntersectionObserver === "undefined") {
      setSeen(true);
      return undefined;
    }
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setSeen(true);
        io.disconnect();
      }
    }, { threshold: 0.3 });
    io.observe(el);
    return () => io.disconnect();
  }, [ref, seen]);
  return seen;
}

function RollNumber({ value, duration, delay, replayOnHover, className, style }) {
  const ref = useRef(null);
  const seen = useInView(ref);
  const [active, setActive] = useState(false);
  const [instant, setInstant] = useState(false);
  const target = Math.round(Number(value));
  const text = String(Math.abs(target));
  const digits = text.split("").map(Number);

  useEffect(() => {
    if (!seen) return undefined;
    const id = requestAnimationFrame(() => setActive(true));
    return () => cancelAnimationFrame(id);
  }, [seen, target]);

  const replay = useCallback(() => {
    setInstant(true);
    setActive(false);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      setInstant(false);
      setActive(true);
    }));
  }, []);

  return (
    <span
      ref={ref}
      className={`cu-roll ${instant ? "cu-instant" : ""} ${className || ""}`}
      style={style}
      aria-label={String(target)}
      onMouseEnter={replayOnHover ? replay : undefined}
    >
      {target < 0 && <span aria-hidden="true">−</span>}
      {digits.map((d, i) => (
        <span className="cu-col" aria-hidden="true" key={`${text.length}-${i}`}>
          <span
            className="cu-strip"
            style={{
              transform: `translateY(${active ? -(10 + d) * 5 : 0}%)`,
              transitionDuration: `${duration}s`,
              transitionDelay: `${delay + (digits.length - 1 - i) * 0.06}s`,
            }}
          >
            {DIGITS.map((n, j) => <span key={j}>{n}</span>)}
          </span>
        </span>
      ))}
    </span>
  );
}

export default function CountUp({ value, duration = 900, mode = "count", delay = 0, replayOnHover = false, className, style }) {
  const target = Number(value);
  const [display, setDisplay] = useState(Number.isFinite(target) ? 0 : value);
  const raf = useRef(null);

  useEffect(() => {
    if (mode === "roll") return undefined;
    if (!Number.isFinite(target)) {
      setDisplay(value ?? "—");
      return undefined;
    }
    const start = performance.now();
    function tick(now) {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(Math.round(target * eased));
      if (t < 1) raf.current = requestAnimationFrame(tick);
    }
    raf.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf.current);
  }, [target, value, duration, mode]);

  if (mode === "roll") {
    if (!Number.isFinite(target)) return <>{value ?? "—"}</>;
    return (
      <RollNumber
        value={target}
        duration={duration > 50 ? duration / 1000 : duration}
        delay={delay}
        replayOnHover={replayOnHover}
        className={className}
        style={style}
      />
    );
  }

  return <>{display}</>;
}
