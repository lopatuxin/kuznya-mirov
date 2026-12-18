export type SaveStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export type GameSaveEngine = {
  set_game_save(json?: string | null): void;
  game_save(): string | undefined;
  take_game_save_changed(): boolean;
};

export function gameSaveKey(gameName: string): string {
  return `kuznya:save:${gameName}`;
}

export function browserSaveStorage(): SaveStorage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function restoreGameSave(engine: GameSaveEngine, storage: SaveStorage | null, gameName: string): void {
  let stored: string | null = null;
  try {
    stored = storage?.getItem(gameSaveKey(gameName)) ?? null;
  } catch {
    return;
  }
  if (stored !== null) engine.set_game_save(stored);
}

export function saveGameIfChanged(engine: GameSaveEngine, storage: SaveStorage | null, gameName: string): void {
  if (!engine.take_game_save_changed()) return;
  const key = gameSaveKey(gameName);
  const data = engine.game_save();
  try {
    if (data === undefined || data === null) {
      storage?.removeItem(key);
    } else {
      storage?.setItem(key, data);
    }
  } catch {
  }
}
