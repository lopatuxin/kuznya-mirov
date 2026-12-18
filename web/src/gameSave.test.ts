import { describe, expect, it, vi } from "vitest";
import { gameSaveKey, restoreGameSave, saveGameIfChanged, type GameSaveEngine, type SaveStorage } from "./gameSave";

function makeStorage(initial: Record<string, string> = {}): SaveStorage & { data: Map<string, string> } {
  const data = new Map(Object.entries(initial));
  return {
    data,
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => {
      data.set(key, value);
    },
    removeItem: (key) => {
      data.delete(key);
    },
  };
}

function makeEngine(changed: boolean, save: string | null = '{"v":1,"level":2}') {
  return {
    set_game_save: vi.fn(),
    game_save: vi.fn(() => save ?? undefined),
    take_game_save_changed: vi.fn(() => changed),
  } satisfies GameSaveEngine;
}

describe("gameSaveKey", () => {
  it("разделяет сохранения разных игр по имени папки", () => {
    expect(gameSaveKey("three-pigs")).toBe("kuznya:save:three-pigs");
  });
});

describe("restoreGameSave", () => {
  it("передаёт сохранённую строку движку", () => {
    const engine = makeEngine(false);
    const storage = makeStorage({ "kuznya:save:three-pigs": '{"v":1,"level":2}' });
    restoreGameSave(engine, storage, "three-pigs");
    expect(engine.set_game_save).toHaveBeenCalledWith('{"v":1,"level":2}');
  });

  it("не трогает движок без записи или без хранилища", () => {
    const engine = makeEngine(false);
    restoreGameSave(engine, makeStorage(), "three-pigs");
    restoreGameSave(engine, null, "three-pigs");
    expect(engine.set_game_save).not.toHaveBeenCalled();
  });

  it("не берёт сохранение другой игры", () => {
    const engine = makeEngine(false);
    restoreGameSave(engine, makeStorage({ "kuznya:save:platformer": '{"level":3}' }), "three-pigs");
    expect(engine.set_game_save).not.toHaveBeenCalled();
  });

  it("переживает отказ хранилища при чтении", () => {
    const engine = makeEngine(false);
    const storage: SaveStorage = {
      getItem: () => {
        throw new Error("denied");
      },
      setItem: () => {},
      removeItem: () => {},
    };
    expect(() => restoreGameSave(engine, storage, "three-pigs")).not.toThrow();
    expect(engine.set_game_save).not.toHaveBeenCalled();
  });
});

describe("saveGameIfChanged", () => {
  it("записывает JSON под ключом игры, когда сохранение обновилось", () => {
    const storage = makeStorage();
    saveGameIfChanged(makeEngine(true), storage, "three-pigs");
    expect(storage.data.get("kuznya:save:three-pigs")).toBe('{"v":1,"level":2}');
  });

  it("удаляет ключ, когда игра очистила сохранение", () => {
    const storage = makeStorage({ "kuznya:save:three-pigs": '{"v":1,"level":2}' });
    saveGameIfChanged(makeEngine(true, null), storage, "three-pigs");
    expect(storage.data.has("kuznya:save:three-pigs")).toBe(false);
  });

  it("ничего не пишет и не запрашивает данные, пока сохранение не менялось", () => {
    const storage = makeStorage();
    const engine = makeEngine(false);
    saveGameIfChanged(engine, storage, "three-pigs");
    expect(storage.data.size).toBe(0);
    expect(engine.game_save).not.toHaveBeenCalled();
  });

  it("не падает без хранилища и при ошибке записи или удаления", () => {
    expect(() => saveGameIfChanged(makeEngine(true), null, "three-pigs")).not.toThrow();
    const broken: SaveStorage = {
      getItem: () => null,
      setItem: () => {
        throw new Error("quota");
      },
      removeItem: () => {
        throw new Error("denied");
      },
    };
    expect(() => saveGameIfChanged(makeEngine(true), broken, "three-pigs")).not.toThrow();
    expect(() => saveGameIfChanged(makeEngine(true, null), broken, "three-pigs")).not.toThrow();
  });
});
