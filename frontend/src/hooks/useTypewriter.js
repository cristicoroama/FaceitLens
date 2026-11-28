import { useEffect, useState } from "react";

const TYPE_MS = 70;
const ERASE_MS = 30;
const HOLD_MS = 1600;
const GAP_MS = 350;

function reducedMotion() {
  try {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return false;
  }
}

export default function useTypewriter(words, active = true) {
  const [text, setText] = useState("");
  useEffect(() => {
    if (!active || !words?.length) return undefined;
    if (reducedMotion()) {
      setText(words[0]);
      return undefined;
    }
    let i = 0;
    let pos = 0;
    let erasing = false;
    let timer;
    const tick = () => {
      const word = words[i % words.length];
      if (!erasing) {
        pos += 1;
        setText(word.slice(0, pos));
        if (pos >= word.length) {
          erasing = true;
          timer = setTimeout(tick, HOLD_MS);
          return;
        }
        timer = setTimeout(tick, TYPE_MS + Math.random() * 40);
      } else {
        pos -= 1;
        setText(word.slice(0, Math.max(0, pos)));
        if (pos <= 0) {
          erasing = false;
          i += 1;
          timer = setTimeout(tick, GAP_MS);
          return;
        }
        timer = setTimeout(tick, ERASE_MS);
      }
    };
    timer = setTimeout(tick, 600);
    return () => clearTimeout(timer);
  }, [active, words]);
  return active ? text : "";
}
