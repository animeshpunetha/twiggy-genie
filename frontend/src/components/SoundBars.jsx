import { useEffect, useRef, useState } from "react";

import { openSoundMeter } from "../voice.js";

const BAR_COUNT = 15;
const MIDDLE = (BAR_COUNT - 1) / 2;

/** Bars that rise and fall with the speaker's voice. Low pitches are in the middle. */
export default function SoundBars() {
  const bars = useRef(null);
  const [measured, setMeasured] = useState(true);

  useEffect(() => {
    let meter = null;
    let frame = null;
    let closed = false;

    function draw() {
      const levels = meter.read();
      Array.from(bars.current.children).forEach((bar, index) => {
        const pitch = 2 + 2 * Math.abs(index - MIDDLE);
        bar.style.transform = `scaleY(${Math.max(0.12, levels[pitch] / 255)})`;
      });
      frame = requestAnimationFrame(draw);
    }

    openSoundMeter().then((opened) => {
      meter = opened;
      if (closed) meter?.close();
      else if (meter) draw();
      else setMeasured(false); // a steady wave still shows that the microphone is on
    });

    return () => {
      closed = true;
      cancelAnimationFrame(frame);
      meter?.close();
    };
  }, []);

  return (
    <div ref={bars} className="flex h-8 shrink-0 items-center gap-[3px]" aria-hidden="true">
      {Array.from({ length: BAR_COUNT }, (_, index) => (
        <span
          key={index}
          className={`h-full w-[3px] rounded-full bg-leaf ${measured ? "" : "wave"}`}
          style={{ transform: "scaleY(0.12)", animationDelay: `${index * -0.13}s` }}
        />
      ))}
    </div>
  );
}
