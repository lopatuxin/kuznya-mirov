import { describe, expect, it } from "vitest";
import { beginAction, beginUndo, createEditSessionState, type EditSnapshot } from "./editSession";
import { NO_MASKS } from "./maskBytes";
import { planMotionCreation, planMotionDeletion } from "./motionsEditing";
import { readMotionNames } from "./motionsFile";
import { chooseMotionsFilePath, parseProjectFilePaths } from "./projectFiles";

const GAME_JSON = `{
  "name": "Тест",
  "files": {
    "scene": "scene.json",
    "properties": "properties.json"
  }
}`;
const WITHOUT_FILE: EditSnapshot = { sceneText: "scene", propertiesText: "props", terrainText: null, motionsText: null, masks: NO_MASKS };
const NO_FILES = async (): Promise<boolean> => false;
const JOG = { name: "hero_jog", model: "hero", clip: "Jog" };

describe("планируемое новое движение", () => {
  it("в игре без motions.json заводит файл и дописывает files.motions в game.json", async () => {
    const plan = await planMotionCreation(createEditSessionState(WITHOUT_FILE), GAME_JSON, NO_FILES, JOG);

    expect(parseProjectFilePaths(plan?.gameJsonText ?? null)?.motions).toBe("motions.json");
    expect(readMotionNames(plan?.state.displayed.motionsText ?? null)).toEqual(["hero_jog"]);
    expect(JSON.parse(plan?.gameJsonText ?? "").files).toEqual({ scene: "scene.json", properties: "properties.json", motions: "motions.json" });
  });

  it("отмена первого движения возвращает пустую таблицу, а не «файла нет»", async () => {
    const plan = await planMotionCreation(createEditSessionState(WITHOUT_FILE), GAME_JSON, NO_FILES, JOG);

    const undone = beginUndo(plan?.state as NonNullable<typeof plan>["state"]);

    expect(undone?.candidate.motionsText).toBe("{}\n");
  });

  it("отмена первого движения и более ранних правок сохраняет files.motions в game.json", async () => {
    const initial = createEditSessionState({ ...WITHOUT_FILE, gameJsonText: GAME_JSON });
    const afterSceneEdit = beginAction(initial, { ...initial.displayed, sceneText: "scene-2" });
    const plan = await planMotionCreation(afterSceneEdit, GAME_JSON, NO_FILES, JOG);

    const undoMotion = beginUndo(plan?.state as NonNullable<typeof plan>["state"]);
    expect(undoMotion?.candidate.motionsText).toBe("{}\n");
    expect(parseProjectFilePaths(undoMotion?.candidate.gameJsonText ?? null)?.motions).toBe("motions.json");

    const undoScene = beginUndo(undoMotion?.state as NonNullable<typeof undoMotion>["state"]);
    expect(undoScene?.candidate.sceneText).toBe("scene");
    expect(undoScene?.candidate.motionsText).toBe("{}\n");
    expect(parseProjectFilePaths(undoScene?.candidate.gameJsonText ?? null)?.motions).toBe("motions.json");
  });

  it("занятое имя файла не затирается: берётся motions-2.json", async () => {
    const plan = await planMotionCreation(createEditSessionState(WITHOUT_FILE), GAME_JSON, async (path) => path === "motions.json", JOG);

    expect(parseProjectFilePaths(plan?.gameJsonText ?? null)?.motions).toBe("motions-2.json");
  });

  it("в игре, что уже назвала файл, game.json не меняется; следующее движение — обычное действие с отменой", async () => {
    const named = GAME_JSON.replace('"scene": "scene.json",', '"scene": "scene.json",\n    "motions": "anim/motions.json",');
    const first = await planMotionCreation(createEditSessionState(WITHOUT_FILE), named, NO_FILES, JOG);
    expect(first?.gameJsonText).toBe(named);

    const second = await planMotionCreation(first?.state as NonNullable<typeof first>["state"], named, NO_FILES, { name: "hero_roll", model: "hero", clip: "Roll" });
    expect(readMotionNames(second?.state.displayed.motionsText ?? null)).toEqual(["hero_jog", "hero_roll"]);
    expect(beginUndo(second?.state as NonNullable<typeof second>["state"])?.candidate.motionsText).toBe(first?.state.displayed.motionsText);
  });

  it("занятое или пустое имя — действия нет", async () => {
    const first = await planMotionCreation(createEditSessionState(WITHOUT_FILE), GAME_JSON, NO_FILES, JOG);

    expect(await planMotionCreation(first?.state as NonNullable<typeof first>["state"], first?.gameJsonText ?? "", NO_FILES, JOG)).toBeNull();
    expect(await planMotionCreation(createEditSessionState(WITHOUT_FILE), GAME_JSON, NO_FILES, { ...JOG, name: "" })).toBeNull();
    expect(await planMotionCreation(createEditSessionState(WITHOUT_FILE), "{", NO_FILES, JOG)).toBeNull();
  });
});

describe("planMotionDeletion", () => {
  const GAME_WITH_SLOTS = [
    "{",
    '  "name": "За Калиновым мостом",',
    '  "files": {',
    '    "scene": "scene.json",',
    '    "properties": "properties.json",',
    '    "models": {',
    '      "hero": {',
    '        "path": "models/dobrynya.glb",',
    '        "walk": "ходьба_героя",',
    '        "run": "бег_героя"',
    "      },",
    '      "hero_base": {',
    '        "path": "models/dobrynya_base.glb",',
    '        "walk": "ходьба_нового_героя"',
    "      }",
    "    },",
    '    "motions": "motions.json"',
    "  }",
    "}",
  ].join("\r\n");
  const MOTIONS = JSON.stringify({
    ходьба_героя: { model: "hero", clip: "Ходьба" },
    бег_героя: { model: "hero", clip: "Бег" },
    ходьба_нового_героя: { model: "hero_base", clip: "Ходьба" },
  });

  it("снимает привязку walk/run удалённого движения в game.json, сохраняя оформление и отмену обоих файлов", () => {
    const initial = createEditSessionState({ ...WITHOUT_FILE, motionsText: MOTIONS, gameJsonText: GAME_WITH_SLOTS });

    const plan = planMotionDeletion(initial, GAME_WITH_SLOTS, "ходьба_героя");
    expect(plan).not.toBeNull();
    expect(readMotionNames(plan?.state.displayed.motionsText ?? null)).toEqual(["бег_героя", "ходьба_нового_героя"]);
    expect(JSON.parse(plan?.gameJsonText ?? "").files.models.hero).toEqual({ path: "models/dobrynya.glb", run: "бег_героя" });
    expect(JSON.parse(plan?.gameJsonText ?? "").files.models.hero_base.walk).toBe("ходьба_нового_героя");
    expect(plan?.gameJsonText).toContain("\r\n");

    const second = planMotionDeletion(plan?.state as NonNullable<typeof plan>["state"], plan?.gameJsonText ?? "", "бег_героя");
    expect(JSON.parse(second?.gameJsonText ?? "").files.models.hero).toEqual({ path: "models/dobrynya.glb" });

    const undoneSecond = beginUndo(second?.state as NonNullable<typeof second>["state"]);
    expect(undoneSecond?.candidate.gameJsonText).toBe(plan?.gameJsonText);
    const undoneFirst = beginUndo(undoneSecond?.state as NonNullable<typeof undoneSecond>["state"]);
    expect(undoneFirst?.candidate.gameJsonText).toBe(GAME_WITH_SLOTS);
    expect(readMotionNames(undoneFirst?.candidate.motionsText ?? null)).toEqual(["ходьба_героя", "бег_героя", "ходьба_нового_героя"]);
  });

  it("для несуществующего движения действия нет, для непривязанного game.json не меняется", () => {
    const initial = createEditSessionState({ ...WITHOUT_FILE, motionsText: '{ "extra": { "model": "hero", "clip": "Ходьба" } }', gameJsonText: GAME_WITH_SLOTS });

    expect(planMotionDeletion(initial, GAME_WITH_SLOTS, "missing")).toBeNull();
    const plan = planMotionDeletion(initial, GAME_WITH_SLOTS, "extra");
    expect(plan?.gameJsonText).toBe(GAME_WITH_SLOTS);
    expect(readMotionNames(plan?.state.displayed.motionsText ?? null)).toEqual([]);
  });
  it("не трогает одноимённую привязку у другой модели в game.json", () => {
    const sharedClipGameJson = JSON.stringify({
      name: "Тест",
      files: {
        scene: "scene.json",
        properties: "properties.json",
        models: {
          hero: { path: "hero.glb", walk: "shared_walk" },
          other: { path: "other.glb", walk: "shared_walk" },
        },
        motions: "motions.json",
      },
    });
    const motions = '{ "shared_walk": { "model": "hero", "clip": "Walk" } }';
    const initial = createEditSessionState({ ...WITHOUT_FILE, motionsText: motions, gameJsonText: sharedClipGameJson });

    const plan = planMotionDeletion(initial, sharedClipGameJson, "shared_walk");
    expect(JSON.parse(plan?.gameJsonText ?? "").files.models.hero).toEqual({ path: "hero.glb" });
    expect(JSON.parse(plan?.gameJsonText ?? "").files.models.other).toEqual({ path: "other.glb", walk: "shared_walk" });
  });
});

describe("chooseMotionsFilePath", () => {
  it("motions.json, а занятое имя — со следующим номером", async () => {
    expect(await chooseMotionsFilePath(NO_FILES)).toBe("motions.json");
    expect(await chooseMotionsFilePath(async (path) => path !== "motions-3.json")).toBe("motions-3.json");
  });
});
