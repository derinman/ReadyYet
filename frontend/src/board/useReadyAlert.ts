import { useCallback, useEffect, useRef, useState } from "react";
import type { BoardTicket } from "./api";

/** Alert the Customer when one of their Tickets turns Ready: vibrate where the
 * browser supports it, and beep once they have tapped to enable sound (browsers
 * only allow audio after a user gesture). Tickets already Ready when the page
 * first loads do not alert. */
export function useReadyAlert(tickets: BoardTicket[] | undefined) {
  const seen = useRef<Map<number, BoardTicket["state"]> | null>(null);
  const audio = useRef<AudioContext | null>(null);
  const [soundOn, setSoundOn] = useState(false);

  const enableSound = useCallback(() => {
    const context = audio.current ?? new AudioContext();
    audio.current = context;
    void context.resume().then(() => {
      setSoundOn(true);
      beep(context); // confirms sound works
    });
  }, []);

  useEffect(() => {
    if (!tickets) return;
    const previous = seen.current;
    seen.current = new Map(tickets.map((t) => [t.id, t.state]));
    if (previous === null) return;
    const turnedReady = tickets.some((t) => t.state === "ready" && previous.get(t.id) !== "ready");
    if (!turnedReady) return;
    navigator.vibrate?.([300, 150, 300]);
    if (audio.current && soundOn) beep(audio.current);
  }, [tickets, soundOn]);

  return { soundOn, enableSound };
}

function beep(context: AudioContext) {
  const start = context.currentTime;
  for (const [offset, frequency] of [[0, 880], [0.25, 1175]] as const) {
    const oscillator = context.createOscillator();
    const gain = context.createGain();
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0.3, start + offset);
    gain.gain.exponentialRampToValueAtTime(0.001, start + offset + 0.2);
    oscillator.connect(gain).connect(context.destination);
    oscillator.start(start + offset);
    oscillator.stop(start + offset + 0.2);
  }
}
