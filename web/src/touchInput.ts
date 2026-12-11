import type { Engine } from "engine";

export type TouchMouseEngine = Pick<Engine, "mouse_move" | "mouse_down" | "mouse_up" | "mouse_leave">;

function findTouch(list: TouchList, identifier: number): Touch | null {
  for (let index = 0; index < list.length; index += 1) {
    const touch = list.item(index);
    if (touch && touch.identifier === identifier) return touch;
  }
  return null;
}

export function attachTouchMouse(engine: TouchMouseEngine, canvas: HTMLCanvasElement): void {
  let activeTouchId: number | null = null;

  const cancelActiveTouch = (): void => {
    if (activeTouchId === null) return;
    activeTouchId = null;
    engine.mouse_leave();
    engine.mouse_up();
  };

  canvas.addEventListener(
    "touchstart",
    (event) => {
      if (activeTouchId !== null && !findTouch(event.touches, activeTouchId)) {
        cancelActiveTouch();
      }
      if (event.touches.length > 1) {
        event.preventDefault();
        cancelActiveTouch();
        return;
      }
      if (activeTouchId !== null) {
        event.preventDefault();
        return;
      }
      const touch = event.changedTouches.item(0);
      if (!touch) return;
      event.preventDefault();
      activeTouchId = touch.identifier;
      engine.mouse_move(touch.clientX, touch.clientY);
      engine.mouse_down();
    },
    { passive: false },
  );

  window.addEventListener(
    "touchmove",
    (event) => {
      if (activeTouchId === null) return;
      const touch = findTouch(event.changedTouches, activeTouchId);
      if (!touch) return;
      event.preventDefault();
      engine.mouse_move(touch.clientX, touch.clientY);
    },
    { passive: false },
  );

  const finishTouch = (event: TouchEvent): void => {
    if (activeTouchId === null) return;
    const touch = findTouch(event.changedTouches, activeTouchId);
    if (!touch) return;
    activeTouchId = null;
    engine.mouse_move(touch.clientX, touch.clientY);
    engine.mouse_up();
    engine.mouse_leave();
  };

  const onTouchCancel = (event: TouchEvent): void => {
    if (activeTouchId === null) return;
    if (!findTouch(event.changedTouches, activeTouchId)) return;
    cancelActiveTouch();
  };

  window.addEventListener("touchend", finishTouch);
  window.addEventListener("touchcancel", onTouchCancel);
  window.addEventListener("blur", cancelActiveTouch);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) cancelActiveTouch();
  });
}
