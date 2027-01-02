import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import type { View } from "./ribbonMesh";
import { drag, frameInterval, illustrations, rotationInterval, step, wrap } from "./proteinViews";

type Drag = { pointer: number; x: number; y: number; pose: View };
const reduced = "(prefers-reduced-motion: reduce)";

export function useProteinView() {
  const box = useRef<HTMLElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(() => typeof window !== "undefined" && !window.matchMedia(reduced).matches);
  const [shown, setShown] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const [ready, setReady] = useState(false);
  const [reading, setReading] = useState(false);
  const slide = illustrations[index];
  const pose = useRef<View>(slide.pose);
  const grab = useRef<Drag | undefined>(undefined);
  const paint = useRef<(() => void) | undefined>(undefined);
  const running = playing && ready && shown && !blocked && !reading && !unavailable;

  const choose = useCallback((target: number, manual = true) => {
    if (manual) setPlaying(false);
    grab.current = undefined;
    const next = wrap(target);
    if (index === next) {
      pose.current = illustrations[next].pose;
      paint.current?.();
    } else {
      setReady(false);
      setIndex(next);
    }
  }, [index]);

  useEffect(() => {
    const host = box.current;
    if (!host) return;
    const media = window.matchMedia(reduced);
    const stop = () => { if (media.matches) setPlaying(false); };
    const update = () => setBlocked(document.hidden || !!document.querySelector("dialog[open]"));
    const modal = new MutationObserver(update);
    modal.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ["open"] });
    const visible = typeof IntersectionObserver === "undefined" ? null
      : new IntersectionObserver(([entry]) => setShown(entry.isIntersecting && entry.intersectionRatio >= 0.12),
        { threshold: [0, 0.12] });
    if (visible) visible.observe(host);
    else setShown(true);
    update();
    media.addEventListener("change", stop);
    document.addEventListener("visibilitychange", update);
    return () => {
      visible?.disconnect();
      modal.disconnect();
      media.removeEventListener("change", stop);
      document.removeEventListener("visibilitychange", update);
    };
  }, []);

  // The still image is also the fallback for unavailable canvas and network errors.
  // Keep the larger geometry and renderer outside both the router and chat bundles.
  useEffect(() => {
    const node = canvas.current;
    pose.current = slide.pose;
    if (!node || unavailable) return;
    let disposed = false;
    let pending = 0;
    import("./ribbonRenderer").then(({ makeRenderer, buildRibbon }) => {
      if (disposed) return;
      const render = makeRenderer(node);
      if (!render) {
        setUnavailable(true);
        return;
      }
      const mesh = buildRibbon(slide.id);
      const draw = () => {
        pending = 0;
        render(mesh, pose.current, slide.palette);
      };
      draw();
      paint.current = () => {
        if (!pending) pending = window.requestAnimationFrame(draw);
      };
      setReady(true);
    }).catch(() => { if (!disposed) setUnavailable(true); });
    return () => {
      disposed = true;
      window.cancelAnimationFrame(pending);
      paint.current = undefined;
    };
  }, [slide, unavailable]);

  useEffect(() => {
    if (!running) return;
    let previous = performance.now();
    const start = previous;
    let frame: number;
    const spin = (now: number) => {
      if (now - start >= rotationInterval) {
        choose(index + 1, false);
        return;
      }
      if (now - previous >= frameInterval) {
        const elapsed = Math.min((now - previous) / 1000, 0.12);
        const [x, y, z] = pose.current;
        pose.current = [x + elapsed * 0.053 * Math.cos((now - start) * 0.00059), y + elapsed * 0.255, z];
        previous = now;
        paint.current?.();
      }
      frame = window.requestAnimationFrame(spin);
    };
    frame = window.requestAnimationFrame(spin);
    return () => window.cancelAnimationFrame(frame);
  }, [running, index, choose]);

  function startDrag(event: PointerEvent<HTMLCanvasElement>) {
    if (event.button !== 0 || !event.isPrimary || unavailable) return;
    setPlaying(false);
    grab.current = { pointer: event.pointerId, x: event.clientX, y: event.clientY, pose: pose.current };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function move(event: PointerEvent<HTMLCanvasElement>) {
    const pick = grab.current;
    if (pick && pick.pointer === event.pointerId) {
      pose.current = drag(pick.pose, event.clientX - pick.x, event.clientY - pick.y);
      paint.current?.();
    }
  }

  function stopDrag(event: PointerEvent<HTMLCanvasElement>) {
    if (grab.current?.pointer === event.pointerId) grab.current = undefined;
  }

  function keyboard(event: KeyboardEvent<HTMLCanvasElement>) {
    if (event.altKey || event.metaKey || event.ctrlKey || event.shiftKey) return;
    const next = step(pose.current, event.key);
    if (!next && event.key !== "Home") return;
    event.preventDefault();
    setPlaying(false);
    pose.current = next ?? slide.pose;
    paint.current?.();
  }

  return {
    box, canvas, slide, index, playing, setPlaying, setReading, ready, running, unavailable, choose,
    handlers: {
      onPointerDown: startDrag, onPointerMove: move, onLostPointerCapture: stopDrag,
      onPointerUp: stopDrag, onPointerCancel: stopDrag, onKeyDown: keyboard,
    },
  };
}
