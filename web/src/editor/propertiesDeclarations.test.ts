import { describe, expect, it } from "vitest";
import { defaultValueForPropertyKind, parsePropertyDeclarations, suggestPropertyNames } from "./propertiesDeclarations";

describe("parsePropertyDeclarations", () => {
  it("разбирает виды свойств автора", () => {
    expect(parsePropertyDeclarations('{"properties":{"score":"number","falling":"flag"}}')).toEqual({
      score: "number",
      falling: "flag",
    });
  });

  it("разбирает вид text", () => {
    expect(parsePropertyDeclarations('{"properties":{"catalogRow":"text"}}')).toEqual({ catalogRow: "text" });
  });

  it("отбрасывает неизвестный вид", () => {
    expect(parsePropertyDeclarations('{"properties":{"score":"string"}}')).toEqual({});
  });

  it("не разбирается — пустой список", () => {
    expect(parsePropertyDeclarations("не json")).toEqual({});
    expect(parsePropertyDeclarations(null)).toEqual({});
  });
});

describe("suggestPropertyNames", () => {
  it("даёт свойства движка и автора, которых нет у объекта", () => {
    const suggestions = suggestPropertyNames(["position", "size", "score"], { score: "number", hp: "flag" }, false);
    expect(suggestions).toContain("collides");
    expect(suggestions).toContain("deck");
    expect(suggestions).toContain("hp");
    expect(suggestions).not.toContain("position");
    expect(suggestions).not.toContain("score");
  });

  it("новые свойства движка Фазы 11 — среди подсказок, «+ свойство» не объявляет их автору", () => {
    const suggestions = suggestPropertyNames([], {}, false);
    expect(suggestions).toContain("camera_follows");
    expect(suggestions).toContain("walk_to");
    expect(suggestions).toContain("walk_speed");
    expect(suggestions).toContain("on_click");
  });

  it("flip_x Фазы 14 — среди подсказок", () => {
    expect(suggestPropertyNames([], {}, false)).toContain("flip_x");
  });

  it("parallax и repeat_x Фазы 28 — среди подсказок, пока их нет у объекта", () => {
    const suggestions = suggestPropertyNames([], {}, false);
    expect(suggestions).toContain("parallax");
    expect(suggestions).toContain("repeat_x");
    expect(suggestPropertyNames(["parallax", "repeat_x"], {}, false)).not.toContain("parallax");
    expect(suggestPropertyNames(["parallax", "repeat_x"], {}, false)).not.toContain("repeat_x");
  });

  it("sway — среди подсказок и в плоской, и в трёхмерной сцене", () => {
    expect(suggestPropertyNames([], {}, false)).toContain("sway");
    expect(suggestPropertyNames([], {}, true)).toContain("sway");
    expect(suggestPropertyNames([], {}, true)).toContain("parallax");
    expect(suggestPropertyNames(["sway"], {}, false)).not.toContain("sway");
    expect(suggestPropertyNames(["sway"], {}, true)).not.toContain("sway");
  });

  it("свойства частиц Фазы 32 и огня Фазы 35 — среди подсказок плоской сцены, в трёхмерной их нет", () => {
    expect(suggestPropertyNames([], {}, false)).toEqual(expect.arrayContaining(["smoke", "smoke_height", "smoke_color", "sparks", "sparks_reach", "sparks_direction", "sparks_spread", "leaf_fall", "leaf_color", "fluff", "fluff_color", "butterflies", "butterfly_color", "fire", "fire_color", "fire_glow"]));
    expect(suggestPropertyNames([], {}, true)).not.toContain("smoke");
    expect(suggestPropertyNames([], {}, true)).not.toContain("fire");
    expect(suggestPropertyNames(["leaf_fall"], {}, false)).not.toContain("leaf_fall");
  });

  it("бег и прыжок Фазы 37 — среди подсказок плоской сцены, `on_ground` нет нигде, в трёхмерной сцене их нет", () => {
    const names = ["run_speed", "jump_height", "jump_time", "hold_left", "hold_right", "hold_jump"];
    expect(suggestPropertyNames([], {}, false)).toEqual(expect.arrayContaining(names));
    expect(suggestPropertyNames([], {}, false)).not.toContain("on_ground");
    expect(suggestPropertyNames([], {}, true)).not.toContain("hold_left");
    expect(suggestPropertyNames(["hold_left"], {}, false)).not.toContain("hold_left");
    expect(suggestPropertyNames([], {}, false)).toContain("hold_jump");
  });

  it("дороги и езда Фазы 38 — среди подсказок обеих сцен, пока их нет у объекта", () => {
    const names = ["road", "road_speed", "drive_to", "drive_speed", "bend"];
    expect(suggestPropertyNames([], {}, true)).toEqual(expect.arrayContaining(names));
    expect(suggestPropertyNames(["road", "drive_speed"], {}, true)).not.toContain("road");
    expect(suggestPropertyNames(["road", "drive_speed"], {}, true)).not.toContain("drive_speed");
    expect(suggestPropertyNames(["road", "drive_speed"], {}, true)).toContain("road_speed");
    expect(suggestPropertyNames(["road", "bend"], {}, true)).not.toContain("bend");
  });

  it("model Фазы 25 — среди подсказок, пока её нет у объекта", () => {
    expect(suggestPropertyNames([], {}, true)).toContain("model");
    expect(suggestPropertyNames(["model"], {}, true)).not.toContain("model");
  });

  it("road_kind Фазы 43 — среди подсказок, пока её нет у объекта", () => {
    expect(suggestPropertyNames([], {}, true)).toContain("road_kind");
    expect(suggestPropertyNames(["road_kind"], {}, true)).not.toContain("road_kind");
  });

  it("clouds и cloud_images не предлагаются: их ставит группа «Облака» колонки «Свойства»", () => {
    const suggestions = suggestPropertyNames([], {}, false);
    expect(suggestions).not.toContain("clouds");
    expect(suggestions).not.toContain("cloud_images");
  });

  it("shape и height Фазы 15 — среди подсказок", () => {
    const suggestions = suggestPropertyNames([], {}, false);
    expect(suggestions).toContain("shape");
    expect(suggestions).toContain("height");
  });
});

describe("defaultValueForPropertyKind", () => {
  it("text — пустая строка (Таблицы данных, требование 39)", () => {
    expect(defaultValueForPropertyKind("text")).toBe("");
  });

  it("flag — true", () => {
    expect(defaultValueForPropertyKind("flag")).toBe(true);
  });
});
