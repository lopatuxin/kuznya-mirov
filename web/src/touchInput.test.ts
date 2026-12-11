// @vitest-environment jsdom
import { afterEach, describe, expect, it } from "vitest";
import { attachTouchMouse, type TouchMouseEngine } from "./touchInput";

type FakeTouch = { identifier: number; clientX: number; clientY: number };

function fakeTouchList(touches: FakeTouch[]): TouchList {
  const list = touches as unknown as TouchList & { item: (index: number) => Touch | null };
  list.item = (index: number) => (touches[index] as unknown as Touch) ?? null;
  return list;
}

function touchEvent(type: string, changedTouches: FakeTouch[], touches: FakeTouch[] = changedTouches): TouchEvent {
  const event = new Event(type, { bubbles: true, cancelable: true }) as TouchEvent;
  Object.defineProperty(event, "changedTouches", { value: fakeTouchList(changedTouches) });
  Object.defineProperty(event, "touches", { value: fakeTouchList(touches) });
  return event;
}

describe("attachTouchMouse", () => {
  const calls: string[] = [];
  const engine: TouchMouseEngine = {
    mouse_move: (x, y) => void calls.push(`move ${x} ${y}`),
    mouse_down: () => void calls.push("down"),
    mouse_up: () => void calls.push("up"),
    mouse_leave: () => void calls.push("leave"),
  };
  const canvas = document.createElement("canvas");
  document.body.append(canvas);
  attachTouchMouse(engine, canvas);

  afterEach(() => {
    window.dispatchEvent(new Event("blur"));
    calls.length = 0;
  });

  it("передаёт касание, перетаскивание и отпускание одного пальца в мышь движка и снимает наведение", () => {
    const start = touchEvent("touchstart", [{ identifier: 1, clientX: 100, clientY: 200 }]);
    canvas.dispatchEvent(start);
    expect(start.defaultPrevented).toBe(true);

    const move = touchEvent("touchmove", [{ identifier: 1, clientX: 160, clientY: 240 }]);
    window.dispatchEvent(move);
    expect(move.defaultPrevented).toBe(true);

    window.dispatchEvent(touchEvent("touchend", [{ identifier: 1, clientX: 160, clientY: 240 }], []));

    expect(calls).toEqual(["move 100 200", "down", "move 160 240", "move 160 240", "up", "leave"]);
  });

  it("отменяет перетаскивание и глушит системный жест, если коснулся второй палец", () => {
    const first = { identifier: 2, clientX: 50, clientY: 60 };
    const second = { identifier: 3, clientX: 300, clientY: 400 };
    canvas.dispatchEvent(touchEvent("touchstart", [first], [first]));
    const multiStart = touchEvent("touchstart", [second], [first, second]);
    canvas.dispatchEvent(multiStart);
    expect(multiStart.defaultPrevented).toBe(true);

    window.dispatchEvent(touchEvent("touchmove", [{ identifier: 2, clientX: 80, clientY: 90 }], [first, second]));
    window.dispatchEvent(touchEvent("touchend", [second], [first]));
    window.dispatchEvent(touchEvent("touchend", [first], []));

    expect(calls).toEqual(["move 50 60", "down", "leave", "up"]);
  });

  it("восстанавливается после потерянного touchend, если активного пальца уже нет в event.touches", () => {
    const lost = { identifier: 5, clientX: 20, clientY: 30 };
    const next = { identifier: 6, clientX: 120, clientY: 140 };
    canvas.dispatchEvent(touchEvent("touchstart", [lost], [lost]));
    canvas.dispatchEvent(touchEvent("touchstart", [next], [next]));

    expect(calls).toEqual(["move 20 30", "down", "leave", "up", "move 120 140", "down"]);
  });

  it("сбрасывает активное касание без случайного клика при blur, touchcancel и скрытии вкладки", () => {
    const first = { identifier: 4, clientX: 10, clientY: 20 };
    canvas.dispatchEvent(touchEvent("touchstart", [first], [first]));
    window.dispatchEvent(new Event("blur"));
    expect(calls).toEqual(["move 10 20", "down", "leave", "up"]);

    calls.length = 0;
    const second = { identifier: 7, clientX: 30, clientY: 40 };
    canvas.dispatchEvent(touchEvent("touchstart", [second], [second]));
    window.dispatchEvent(touchEvent("touchcancel", [{ identifier: 7, clientX: 35, clientY: 45 }], []));
    expect(calls).toEqual(["move 30 40", "down", "leave", "up"]);

    calls.length = 0;
    const third = { identifier: 8, clientX: 70, clientY: 80 };
    canvas.dispatchEvent(touchEvent("touchstart", [third], [third]));
    Object.defineProperty(document, "hidden", { value: true, configurable: true });
    document.dispatchEvent(new Event("visibilitychange"));
    Object.defineProperty(document, "hidden", { value: false, configurable: true });
    expect(calls).toEqual(["move 70 80", "down", "leave", "up"]);
  });
});
