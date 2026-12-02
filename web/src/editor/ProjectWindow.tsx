import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { formatError } from "../engineErrors";
import { fillLessObjectAt } from "./fillLessObjectAt";
import type { CanvasRect } from "./selectionDrawing";
import { parseGameDisplayName } from "../gamesIndex";
import { liveObjectListEmptyLabel } from "./battleSelection";
import { isBattleTransportShortcut, isCopyShortcut, isPlayStopShortcut, isReplaySeekShortcut, isStepShortcut, isUndoShortcut } from "./battleShortcuts";
import { withCodeErrorLine, type EngineEditResult } from "./battleTypes";
import type { ProjectModelRig } from "../projectLoader";
import { EditorIcon } from "./EditorIcon";
import { ImprintPropertiesPanel } from "./ImprintPropertiesPanel";
import { parseStampShape } from "./imprintGeometry";
import { createModelObject, readModelSizes } from "./projectModels";
import { withErrorLabels } from "./errorLabels";
import { ObjectList } from "./ObjectList";
import { canCarryParticles, particleCarrierAt } from "./particleCarrierAt";
import { particleEffectById } from "./particleEffects";
import { ParticlesPanel } from "./ParticlesPanel";
import { PanelResizeHandle } from "./PanelResizeHandle";
import { ProblemsTabs } from "./ProblemsTabs";
import { parsePropertyDeclarations } from "./propertiesDeclarations";
import { parseSceneWind } from "./sceneWind";
import { readTerrainCovers, readTerrainImprints, readTerrainTint, readTerrainWater } from "./terrainFile";
import { parseProjectCellPixels, parseProjectCloudImageNames, parseProjectFilePaths, parseProjectImageDescriptions, parseProjectImageNames, parseProjectMaterialNames, parseProjectRoadKindNames } from "./projectFiles";
import { buildImageTiles, createImageObject, createParticlesObject, imageFrameSize, newObjectParallax, newObjectSize } from "./projectImages";
import { ProjectTopBar } from "./ProjectTopBar";
import { PropertiesPanel } from "./PropertiesPanel";
import { SceneCanvas, type BrushFields } from "./SceneCanvas";
import { StandMotionList } from "./StandMotionList";
import { StandSidePanel } from "./StandSidePanel";
import { StandViewport } from "./StandViewport";
import { stampPreviewOf, type StampPreview } from "./stampPreview";
import { toVec2, toVec3 } from "./terrainReadings";
import { fallbackDisplayName, type ProjectSource } from "./projectSource";
import {
  buildObjectPropertiesView,
  getObjectProperties,
  parseSceneIsThreeDimensional,
  parseSceneObjects,
  parseSceneSize,
  summarizeSceneObjects,
} from "./sceneObjects";
import { useAnimationStand } from "./useAnimationStand";
import { useBattleSession } from "./useBattleSession";
import { useSceneEditing } from "./useSceneEditing";
import { useStoredPanelWidth } from "./useStoredPanelWidth";

type ProjectWindowProps = { source: ProjectSource; onBackToProjects: () => void; brushFields: BrushFields };

const PANEL_MIN_SHRUNK_WIDTH = 170;
const SCENE_MIN_WIDTH = 320;

function displayNameFor(source: ProjectSource, gameJsonText: string | null): string {
  if (gameJsonText !== null) {
    try {
      return parseGameDisplayName(gameJsonText);
    } catch {
      // падает на своё — имя проекта из списка или папки, требование 9.
    }
  }
  return fallbackDisplayName(source);
}

type ScenePlaceholderProps = {
  isLoading: boolean;
  /** Движок не запустился — слежения за файлами нет, и обещать подхват правок нельзя. */
  hasEngineFailed: boolean;
};

function ScenePlaceholder({ isLoading, hasEngineFailed }: ScenePlaceholderProps): React.JSX.Element {
  if (isLoading) {
    return (
      <div className="scene-placeholder">
        <span className="editor-spinner editor-spinner--large" />
        Загрузка…
      </div>
    );
  }
  return (
    <div className="scene-placeholder scene-placeholder--error">
      <EditorIcon name="error" size={28} />
      <span className="scene-placeholder__title">Сцены нет — в проекте ошибки</span>
      {!hasEngineFailed && (
        <span className="scene-placeholder__hint">Исправьте файлы проекта — редактор подхватит сохранённые изменения сам.</span>
      )}
    </div>
  );
}

/**
 * Поле ввода в фокусе — «Редактор», требование 19: глобальные клавиши там ведут себя как обычно у
 * поля. Галочка, выпадающий список и палитра цвета своих клавиш для Ctrl+D/Delete/Ctrl+Z не держат
 * — фокус на них глобальные клавиши не гасит, иначе кнопка сразу после щелчка по галочке не отвечала бы.
 * Партия идёт и фокус на холсте — клавиши тоже принадлежат игре, не редактору («Редактор», требование 4).
 */
function isEditableElementFocused(): boolean {
  const active = document.activeElement;
  if (active === null) return false;
  if (active instanceof HTMLTextAreaElement) return true;
  if (active instanceof HTMLInputElement) {
    return active.type !== "checkbox" && active.type !== "color";
  }
  if (active instanceof HTMLElement && active.dataset.gameInput === "true") return true;
  return (active as HTMLElement).isContentEditable;
}

/**
 * Окно открытого проекта — «Редактор», требование 8: полоса сверху, список/сцена/свойства в
 * три колонки, ошибки во всю ширину снизу; каждая панель прокручивается сама по себе. Боковые
 * панели автор растягивает мышью за их внутренний край. Партия, пауза и повтор («Редактор», фаза 10)
 * подменяют живыми данными из движка то, что вне них список и свойства берут из текста файлов.
 */
export function ProjectWindow({ source, onBackToProjects, brushFields }: ProjectWindowProps): React.JSX.Element {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const sceneEditing = useSceneEditing(canvasRef, source);
  const { engine, memory, result, loadedAt, headerNotice, engineError, sceneText, propertiesText, terrainText, saveState, canUndo, selectedIndex, setSelectedIndex, selectedImprintIndex } = sceneEditing;
  const [objectsWidth, setObjectsWidth] = useStoredPanelWidth("kuznya-editor.objects-width", 260);
  const [propertiesWidth, setPropertiesWidth] = useStoredPanelWidth("kuznya-editor.properties-width", 320);
  // Колбэк-реф вместо обычного — «Редактор», партия: элемент нужен движку звука сразу после
  // монтирования, а обычный `useRef` не даёт для этого своего рендера.
  const [audioElement, setAudioElement] = useState<HTMLAudioElement | null>(null);
  // Место в верхней полосе для инструментов сцены — колбэк-реф по той же причине: сцене оно нужно сразу после монтирования полосы.
  const [toolbarSlot, setToolbarSlot] = useState<HTMLElement | null>(null);
  // Чем снять пробный отпечаток со сцены: игра и повтор собирают мир из рельефа, что стоит в движке, а пробного нет в файле.
  const clearScenePreviewRef = useRef<() => void>(() => {});

  const gameJsonText = result && result.status !== "entry-missing" ? result.gameJsonText : null;
  const projectName = displayNameFor(source, gameJsonText);
  const sceneAvailable = result?.status === "ok";
  // Ни результата загрузки, ни отказа движка ещё нет — самая первая загрузка проекта ещё идёт
  // («Редактор», требование про «Загрузка…» вместо «Сцены нет» и «Ошибок и предупреждений нет»).
  const isLoading = result === null && engineError === null;
  // Текст сцены известен (правка держит его в памяти) — панель свойств и перенос мышью доступны, даже
  // если сама игра не запускается из-за ошибки в другом файле (крайний случай: сломан rules.json).
  const canEdit = sceneText !== null && propertiesText !== null;

  const objects = useMemo(() => parseSceneObjects(sceneText), [sceneText]);
  const objectSummaries = useMemo(() => summarizeSceneObjects(objects), [objects]);
  const propertiesView = useMemo(() => buildObjectPropertiesView(objects, selectedIndex), [objects, selectedIndex]);
  const sceneWind = useMemo(() => parseSceneWind(sceneText), [sceneText]);
  const sceneSize = useMemo(() => parseSceneSize(gameJsonText), [gameJsonText]);
  const isThreeDimensionalScene = useMemo(() => parseSceneIsThreeDimensional(gameJsonText), [gameJsonText]);
  const imageNames = useMemo(() => parseProjectImageNames(gameJsonText), [gameJsonText]);
  const imageDescriptions = useMemo(() => parseProjectImageDescriptions(gameJsonText), [gameJsonText]);
  const cellPixels = useMemo(() => parseProjectCellPixels(gameJsonText), [gameJsonText]);
  const cloudImageNames = useMemo(() => parseProjectCloudImageNames(gameJsonText), [gameJsonText]);
  const imageTiles = useMemo(() => buildImageTiles(imageDescriptions, result?.status === "ok" ? result.images : []), [imageDescriptions, result]);
  // Модели знает движок после загрузки: каждая загрузка даёт новый `result`, и список читается заново.
  const projectModels = useMemo(() => readModelSizes(engine?.model_sizes()), [engine, result]);
  const modelNames = useMemo(() => projectModels.map(({ name }) => name), [projectModels]);
  const roadKindNames = useMemo(() => parseProjectRoadKindNames(gameJsonText), [gameJsonText]);
  const declaredProperties = useMemo(() => parsePropertyDeclarations(propertiesText), [propertiesText]);
  const terrainWater = useMemo(() => readTerrainWater(terrainText), [terrainText]);
  const imprints = useMemo(() => readTerrainImprints(terrainText), [terrainText]);
  const terrainCovers = useMemo(() => readTerrainCovers(terrainText), [terrainText]);
  const terrainTintPath = useMemo(() => readTerrainTint(terrainText), [terrainText]);
  const materialNames = useMemo(() => parseProjectMaterialNames(gameJsonText), [gameJsonText]);
  const stampShapes = useMemo(() => (result?.status === "ok" ? result.stamps.flatMap(({ name, text }) => parseStampShape(name, text) ?? []) : []), [result]);
  const stampPreviews = useMemo(
    () =>
      new Map<string, StampPreview>(
        result?.status === "ok" ? result.stamps.flatMap(({ name, text }): [string, StampPreview][] => {
          const preview = stampPreviewOf(text);
          return preview === null ? [] : [[name, preview]];
        }) : [],
      ),
    [result],
  );
  const selectedObject = selectedIndex !== null ? (objectSummaries[selectedIndex] ?? null) : null;

  const battle = useBattleSession({
    engine,
    memory,
    source,
    sceneAvailable,
    loadedSounds: result?.status === "ok" ? result.loadedSounds : [],
    musicTracks: result?.status === "ok" ? result.musicTracks : [],
    audioContext: result?.status === "ok" ? result.audioContext : null,
    audioElement,
    sceneObjectCount: objects.length,
    editSelectedIndex: selectedIndex,
    onEditSelectionChange: setSelectedIndex,
    hasQueuedReload: sceneEditing.hasQueuedReload,
    setReloadGateOpen: sceneEditing.setReloadGateOpen,
  });

  const isLive = battle.mode !== "edit";

  // Экран «Анимация» — «Редактор», «Анимация»: открывается кнопкой в полосе, только в трёхмерной сцене и вне партии. Модели со
  // скелетом запоминаются с последней загрузки без ошибок: правка, из-за которой проект не собрался, экран не закрывает.
  const [isStandRequested, setStandRequested] = useState(false);
  const skeletonRigsRef = useRef<ProjectModelRig[]>([]);
  if (result?.status === "ok") skeletonRigsRef.current = result.modelRigs.filter((rig) => rig.hasSkeleton);
  const skeletonRigs = skeletonRigsRef.current;
  const isStandOpen = isStandRequested && isThreeDimensionalScene && !isLive;
  const stand = useAnimationStand({
    engine,
    isOpen: isStandOpen,
    isProjectLoaded: sceneAvailable,
    motionsText: sceneEditing.motionsText,
    editMotions: sceneEditing.editMotions,
    createMotion: sceneEditing.createMotion,
    deleteMotion: sceneEditing.deleteMotion,
    setReloadGateOpen: sceneEditing.setReloadGateOpen,
    loadVersion: result,
  });
  const standBoneName = stand.selectedBone === null ? undefined : stand.info?.bones[stand.selectedBone]?.name;
  const motionsPath = parseProjectFilePaths(gameJsonText)?.motions ?? null;
  const motionsErrorLines = result?.status === "rejected" ? result.errors.filter((error) => error.file === motionsPath).map(formatError) : [];
  const standDisabledReason = isStandOpen ? null : isLive ? "Анимация недоступна в партии и повторе" : skeletonRigs.length === 0 ? "В игре нет моделей со скелетом" : null;
  const standButton = isThreeDimensionalScene ? { isOpen: isStandOpen, disabledReason: standDisabledReason, onToggle: () => setStandRequested(!isStandRequested) } : null;
  const displayedObjectSummaries = isLive ? battle.liveObjectSummaries : objectSummaries;
  const displayedSelectedIndex = isLive ? (battle.liveSelection?.id ?? null) : selectedIndex;
  const displayedSelectedObject = isLive ? battle.liveSelectedSummary : selectedObject;
  const displayedPropertiesView = isLive ? battle.livePropertiesView : propertiesView;
  const displayedCanEdit = isLive ? battle.canLiveEdit : canEdit;
  const displayedOnSelect = isLive ? battle.setLiveSelectedId : setSelectedIndex;
  // Свойства выбранного объекта для вкладки «Эффекты»: из текста сцены вне партии, из живого мира в ней («Редактор», требование 33).
  const selectedProperties = useMemo(
    () => (displayedPropertiesView.status === "object" ? Object.fromEntries(displayedPropertiesView.properties.map(({ key, value }) => [key, value])) : null),
    [displayedPropertiesView],
  );
  // Отпечаток выбирается только вне партии, паузы и повтора («Лепка рельефа», «Редактор», требование 26).
  const selectedImprint = !isLive && selectedImprintIndex !== null ? imprints[selectedImprintIndex] : undefined;

  // Свойства для ручек: место, размер, `parallax`, у трёхмерной сцены ещё высота, поворот и `shape` — из текста сцены
  // вне партии, из живого мира на паузе внутри неё («Редактор», требование 20).
  const liveObjectProperties = useCallback((id: number) => (engine?.object_properties(id) as Record<string, unknown> | undefined) ?? null, [engine]);
  const sceneObjectProperties = useCallback((id: number) => getObjectProperties(objects, id), [objects]);

  // Последний selectedIndex и действия правки — в ref, чтобы не переставлять слушатель на каждый рендер.
  const shortcutState = {
    isStandOpen,
    selectedIndex,
    selectedImprintIndex,
    undo: sceneEditing.undo,
    copyObject: sceneEditing.copyObject,
    deleteObject: sceneEditing.deleteObject,
    copyImprint: sceneEditing.copyImprint,
    deleteImprint: sceneEditing.deleteImprint,
  };
  const shortcutStateRef = useRef(shortcutState);
  shortcutStateRef.current = shortcutState;
  const battleRef = useRef(battle);
  battleRef.current = battle;
  const sceneEditingRef = useRef(sceneEditing);
  sceneEditingRef.current = sceneEditing;

  // Мазок кисти держит перезагрузку файлов, пока кнопка нажата («Кисти рельефа», крайние случаи); партия держит её сама.
  // Сочетания, которые пересобирают мир или начинают партию, до конца мазка не срабатывают: иначе мазок
  // бросился бы, а его рельеф остался бы в движке без файла.
  const isStrokeActiveRef = useRef(false);
  const handleStrokeActiveChange = (isActive: boolean): void => {
    isStrokeActiveRef.current = isActive;
    if (battleRef.current.mode === "edit") sceneEditing.setReloadGateOpen(!isActive);
  };
  // Жест ползунка, круга или числа вкладки «Эффекты» держит перезагрузку так же — «Редактор», фаза 32, крайние случаи; сочетаний не блокирует.
  const handleParticleGestureChange = (isActive: boolean): void => {
    if (battleRef.current.mode === "edit") sceneEditingRef.current.setReloadGateOpen(!isActive);
  };

  /**
   * «Запуск» после правок сцены, уже поставленных в очередь: записанное поле или жест перезагружают мир загрузкой
   * по правке, и партия, начатая раньше неё, шла бы на мире, который загрузка тут же подменит. Пока запуск ждёт,
   * второе нажатие ничего не делает.
   */
  const isPlayPendingRef = useRef(false);
  function playAfterSceneEdits(): void {
    if (isPlayPendingRef.current) return;
    isPlayPendingRef.current = true;
    void sceneEditingRef.current.whenIdle().then(() => {
      isPlayPendingRef.current = false;
      // Рендер после загрузки правки ещё не случился, и `sceneAvailable` в нём прежний: неудачную загрузку видно только по движку — мира нет.
      const engine = sceneEditingRef.current.engine;
      if (battleRef.current.mode !== "edit" || isStrokeActiveRef.current || engine === null || !engine.has_world()) return;
      battleRef.current.play();
    });
  }

  // Ctrl+P/Ctrl+Shift+P/Ctrl+Alt+P — «Редактор», требование 1: перехватываются раньше остальных
  // сочетаний и раньше печати браузера, при любом фокусе — фаза перехвата на `window`. Дальше
  // сочетание не идёт: иначе при фокусе на холсте его P дошла бы до игры нажатием клавиши.
  useEffect(() => {
    function handleTransportShortcut(event: KeyboardEvent): void {
      if (!isBattleTransportShortcut(event)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      // Запуск партии с экрана стенда недоступен («Анимация», требование 4).
      if (isStrokeActiveRef.current || shortcutStateRef.current.isStandOpen) return;
      clearScenePreviewRef.current();
      // Открытое поле свойства записывается раньше «Запуска», «Стопа» и паузы, как при нажатии кнопки мышью: на «Запуске»
      // панель свойств пересоздаётся под живой мир, и поле в фокусе пропало бы вместе с черновиком. «Шаг» фокус не трогает.
      const active = document.activeElement;
      const isFieldFocused = active instanceof HTMLInputElement || active instanceof HTMLTextAreaElement || active instanceof HTMLSelectElement;
      if (isFieldFocused && !isStepShortcut(event)) active.blur();
      if (isPlayStopShortcut(event) && battleRef.current.mode === "edit") {
        playAfterSceneEdits();
        return;
      }
      battleRef.current.handleShortcut(event);
    }
    window.addEventListener("keydown", handleTransportShortcut, true);
    return () => window.removeEventListener("keydown", handleTransportShortcut, true);
  }, []);

  // Ctrl+D, Delete, Ctrl+Z — «Редактор», требование 19 (правка сцены) и требование 21 (правка на
  // ходу партии, вместо файловой); ← и → — шкала повтора, требование 29. Ни то ни другое не тогда,
  // когда фокус в поле ввода или, во время идущей партии, на холсте.
  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent): void {
      if (isEditableElementFocused()) return;
      const battleNow = battleRef.current;

      if (battleNow.mode === "replay") {
        const seekDirection = isReplaySeekShortcut(event);
        if (seekDirection === "back") {
          event.preventDefault();
          battleNow.stepBack();
          return;
        }
        if (seekDirection === "forward") {
          // «Редактор», требование 30: шаг вперёд — тот же `step()`, что и кнопка «Шаг» (применяет
          // ввод следующего шага и шагает), не `seek(currentStep + 1)` — пересчёт с начала ради
          // одного шага вперёд стоил бы секунды на длинной записи (нефункциональное требование).
          // Неактивно по той же причине, что «Шаг»: `step_blocked()` не undefined (требование 12) —
          // «Шаг назад» этим не связано, требование 33, он работает и на заблокированном шаге.
          if (battleNow.stepBlockedReason !== undefined) return;
          event.preventDefault();
          battleNow.step();
          return;
        }
      }

      const current = shortcutStateRef.current;
      if (battleNow.mode === "battle") {
        if (isUndoShortcut(event)) {
          event.preventDefault();
          battleNow.undoLiveEdit();
        } else if (isCopyShortcut(event) && battleNow.liveSelection !== null) {
          event.preventDefault();
          battleNow.copyLiveObject(battleNow.liveSelection.id);
        } else if (event.key === "Delete" && battleNow.liveSelection !== null) {
          event.preventDefault();
          battleNow.deleteLiveObject(battleNow.liveSelection.id);
        }
        return;
      }
      if (battleNow.mode === "replay" || isStrokeActiveRef.current) return;

      if (isUndoShortcut(event)) {
        event.preventDefault();
        current.undo();
      } else if (current.isStandOpen) {
        // Объектов сцены на экране стенда нет: Ctrl+D и Delete их не касаются.
        return;
      } else if (isCopyShortcut(event)) {
        if (current.selectedImprintIndex !== null) {
          event.preventDefault();
          current.copyImprint(current.selectedImprintIndex);
        } else if (current.selectedIndex !== null) {
          event.preventDefault();
          current.copyObject(current.selectedIndex);
        }
      } else if (event.key === "Delete") {
        if (current.selectedImprintIndex !== null) {
          event.preventDefault();
          current.deleteImprint(current.selectedImprintIndex);
        } else if (current.selectedIndex !== null) {
          event.preventDefault();
          current.deleteObject(current.selectedIndex);
        }
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Картинку отпустили на плоскую сцену — «Редактор», «Правка сцены», требования 25–30: новый объект встаёт серединой под
  // указателем, на том же слое, что выбранный; вне партии он дописывается в `scene.json`, на паузе — в живой мир.
  function handleDropImage(imageName: string, x: number, y: number): void {
    const tile = imageTiles.find(({ description }) => description.name === imageName);
    if (engine === null || tile === undefined || tile.image === null) return;
    const selected = displayedSelectedIndex === null ? null : (isLive ? liveObjectProperties : sceneObjectProperties)(displayedSelectedIndex);
    const middle = toVec2(engine.scene_point(x, y, newObjectParallax(selected)));
    if (middle === undefined) return;
    const size = newObjectSize(imageFrameSize(tile.image, tile.description), tile.description, cellPixels);
    const object = createImageObject(imageName, size, middle, selected);
    if (isLive) battle.addLiveObject(object);
    else sceneEditing.addObject(object);
  }

  // Имя модели отпустили на трёхмерную сцену — «Редактор», «Правка сцены», требование 23 фазы 25: новый объект встаёт серединой
  // на землю под указателем; вне партии он дописывается в `scene.json`, на паузе — в живой мир.
  function handleDropModel(modelName: string, x: number, y: number): void {
    const model = projectModels.find(({ name }) => name === modelName);
    if (engine === null || model === undefined) return;
    const ground = toVec3(engine.ground_at(x, y));
    if (ground === undefined) return;
    const object = createModelObject(model, [ground[0], ground[1]]);
    if (isLive) battle.addLiveObject(object);
    else sceneEditing.addObject(object);
  }

  // Цель листьев — самый верхний объект под указателем, которому можно дописать свойства частиц («Проверка перед запуском»,
  // требование 27): небо и дальние холмы с `repeat_x` пропускаются, будто их нет. Верхний по порядку движка берётся как есть,
  // а если он не годится, ниже ищем сами — `object_at` движка отдаёт только один объект.
  function leavesTargetAt(x: number, y: number): number | undefined {
    if (engine === null) return undefined;
    const objectProperties = isLive ? liveObjectProperties : sceneObjectProperties;
    const topmost = engine.object_at(x, y) as number | undefined;
    const topmostProperties = topmost === undefined ? null : objectProperties(topmost);
    if (topmost !== undefined && topmostProperties !== null && canCarryParticles(topmostProperties)) return topmost;
    return particleCarrierAt(x, y, displayedObjectSummaries.map(({ index }) => index), objectProperties, (id) => engine.object_rect(id) as CanvasRect | undefined);
  }

  // Карточку частиц отпустили на плоскую сцену — «Редактор», требования 34–35. Дым и искры над объектом без картинки и цвета
  // дописываются ему, иначе встаёт новый источник 1×1 с слоем и глубиной объекта под указателем, мимо объектов — выбранного.
  // Листья, пух и бабочки достаются объекту, которому их можно дописать, мимо таких объектов ничего не происходит. Получивший эффект объект становится выбранным.
  function handleDropParticles(effectId: string, x: number, y: number): void {
    const effect = particleEffectById(effectId);
    if (engine === null || effect === undefined) return;
    const objectProperties = isLive ? liveObjectProperties : sceneObjectProperties;
    // Источник без картинки и цвета `object_at` не видит — его ищем сами, иначе дым над ним всегда рождал бы новый объект.
    const underPointer =
      effect.isDroppedOnObject
        ? leavesTargetAt(x, y)
        : (fillLessObjectAt(x, y, displayedObjectSummaries.map(({ index }) => index), objectProperties, (id) => engine.object_rect(id) as CanvasRect | undefined) ??
          (engine.object_at(x, y) as number | undefined));
    const under = underPointer === undefined ? null : objectProperties(underPointer);
    if (underPointer !== undefined && under !== null && (effect.isDroppedOnObject || (under.image === undefined && under.color === undefined))) {
      if (effect.mainKey in under) return;
      if (isLive) {
        battle.setLiveSelectedId(underPointer);
        battle.setLiveProperty(underPointer, effect.mainKey, effect.dropValue);
      } else {
        sceneEditing.setSelectedIndex(underPointer);
        sceneEditing.addProperty(underPointer, effect.mainKey, effect.dropValue);
      }
      return;
    }
    if (effect.isDroppedOnObject) return;
    const target = under ?? (displayedSelectedIndex === null ? null : objectProperties(displayedSelectedIndex));
    const middle = toVec2(engine.scene_point(x, y, newObjectParallax(target)));
    if (middle === undefined) return;
    const object = createParticlesObject(effect.mainKey, effect.dropValue, middle, target);
    if (isLive) battle.addLiveObject(object);
    else sceneEditing.addObject(object);
  }

  // Ползунок, число и круг ставят значение сцене на лету; без загруженной игры ставить некуда — ошибки «игра не загружена» не нужно.
  function previewParticleProperty(key: string, value: number | readonly string[] | undefined): string | undefined {
    if (engine === null || displayedSelectedIndex === null || !engine.has_world()) return undefined;
    const result = (value === undefined ? engine.remove_property(displayedSelectedIndex, key) : engine.set_property(displayedSelectedIndex, key, value)) as EngineEditResult;
    return result.ok || value === undefined ? undefined : result.error;
  }

  // Принятое значение: вне партии оно пишется в `scene.json`, в партии остаётся в живом мире с записью отмены прежнего.
  function commitParticleProperty(key: string, value: unknown, original: unknown): void {
    if (displayedSelectedIndex === null) return;
    if (isLive) battle.setLiveProperty(displayedSelectedIndex, key, value, { hadKey: original !== undefined, previous: original });
    else sceneEditing.setPropertyValue(displayedSelectedIndex, key, value);
  }

  function removeParticleProperties(keys: readonly string[]): void {
    if (displayedSelectedIndex === null) return;
    if (isLive) battle.removeLiveProperties(displayedSelectedIndex, keys);
    else sceneEditing.removeProperties(displayedSelectedIndex, keys);
  }

  const particlesPanel = isThreeDimensionalScene ? null : (
    <ParticlesPanel
      // Смена объекта и партии пересоздаёт поля: отказ и недописанное число не переходят на другой объект.
      key={`${battle.mode}-${displayedSelectedIndex ?? "none"}`}
      properties={selectedProperties}
      isEditable={displayedCanEdit}
      onPreview={previewParticleProperty}
      onCommit={commitParticleProperty}
      onRemove={removeParticleProperties}
      onGestureActiveChange={handleParticleGestureChange}
    />
  );

  const errorLines = withCodeErrorLine(battle.codeError === null ? null : withErrorLabels(battle.codeError), [
    ...(engineError !== null ? [engineError] : []),
    ...(result === null
      ? []
      : result.status === "entry-missing"
        ? [`Нет файла game.json в проекте «${fallbackDisplayName(source)}»`]
        : result.status === "rejected"
          ? result.errors.map((error) => formatError(withErrorLabels(error)))
          : []),
  ]);
  const warningLines = result && result.status !== "entry-missing" ? result.warnings.map(formatError) : [];
  // Кнопки полосы запускают игру и повтор так же, как сочетания: пробный отпечаток сначала снимается.
  const topBarBattle = {
    ...battle,
    canPlay: battle.canPlay && !isStandOpen,
    canStartReplay: battle.canStartReplay && !isStandOpen,
    play: () => {
      clearScenePreviewRef.current();
      playAfterSceneEdits();
    },
    startReplay: () => {
      clearScenePreviewRef.current();
      battle.startReplay();
    },
    openReplayFile: (text: string) => {
      clearScenePreviewRef.current();
      return battle.openReplayFile(text);
    },
  };

  return (
    <div
      className={`project-window${isLive ? ` project-window--${battle.mode}` : ""}${isStandOpen ? " project-window--stand" : ""}`}
      // Панели держат свою ширину, пока сцене хватает места; в узком окне первыми сжимаются они, а не сцена.
      style={{
        gridTemplateColumns: `minmax(${PANEL_MIN_SHRUNK_WIDTH}px, ${objectsWidth}px) minmax(${SCENE_MIN_WIDTH}px, 1fr) minmax(${PANEL_MIN_SHRUNK_WIDTH}px, ${propertiesWidth}px)`,
      }}
    >
      <ProjectTopBar
        projectName={projectName}
        source={source}
        headerNotice={headerNotice}
        loadedAt={loadedAt}
        saveState={saveState}
        // «Отменить» откатывает правку на ходу партии, если она идёт, иначе — правку файлов
        // («Редактор», требование 21: у партии своя, отдельная история).
        canUndo={isLive ? battle.canUndoLiveEdit : canUndo}
        onUndo={isLive ? battle.undoLiveEdit : sceneEditing.undo}
        onBackToProjects={onBackToProjects}
        battle={topBarBattle}
        onToolbarSlotChange={setToolbarSlot}
        stand={standButton}
      />

      <aside className="project-window__objects">
        {isStandOpen ? (
          <StandMotionList
            motionsText={sceneEditing.motionsText}
            motionNames={stand.motionNames}
            selectedName={stand.selectedName}
            rigs={skeletonRigs}
            canEdit={canEdit}
            onSelect={stand.selectMotion}
            onCreate={stand.createMotion}
            onDelete={stand.deleteMotion}
          />
        ) : (
          <ObjectList
            objects={displayedObjectSummaries}
            selectedIndex={displayedSelectedIndex}
            onSelect={displayedOnSelect}
            emptyLabel={isLive ? liveObjectListEmptyLabel(battle.hasWorld) : undefined}
          />
        )}
        <PanelResizeHandle edge="right" width={objectsWidth} onWidthChange={setObjectsWidth} label="Ширина списка объектов" />
      </aside>

      <main className="project-window__scene">
        <SceneCanvas
          canvasRef={canvasRef}
          engine={engine}
          sceneSize={sceneSize}
          objectsVersion={isLive ? battle.liveObjectSummaries : objects}
          canEditScene={displayedCanEdit && !isStandOpen}
          isSceneShown={(sceneAvailable || isLive) && !isStandOpen}
          areOutlinesShown={!isStandOpen && (battle.mode === "edit" || (battle.mode === "battle" && !battle.isRunning))}
          isGameInputActive={battle.mode === "battle" && battle.isRunning}
          isThreeDimensionalScene={isThreeDimensionalScene}
          isEditorCameraActive={battle.mode === "edit" && !isStandOpen}
          editorCameraStore={sceneEditing.editorCameraStore}
          flatCameraStore={sceneEditing.flatCameraStore}
          getObjectProperties={isLive ? liveObjectProperties : sceneObjectProperties}
          selectedIndex={isStandOpen ? null : displayedSelectedIndex}
          selectedLabel={displayedSelectedObject === null ? null : (displayedSelectedObject.name ?? `№ ${displayedSelectedObject.index}`)}
          onSelect={displayedOnSelect}
          onCommitPlacement={isLive ? battle.commitLiveTransform : sceneEditing.transformObject}
          onDropImage={handleDropImage}
          onDropModel={handleDropModel}
          onDropParticles={handleDropParticles}
          leavesTargetAt={leavesTargetAt}
          terrainWater={terrainWater}
          onCommitTerrain={sceneEditing.paintTerrain}
          onWaterChange={sceneEditing.setTerrainWater}
          wind={isLive ? battle.liveWind : sceneWind}
          onWindChange={isLive ? battle.setLiveWind : sceneEditing.setSceneWind}
          onStrokeActiveChange={handleStrokeActiveChange}
          brushFields={brushFields}
          imprints={imprints}
          stampShapes={stampShapes}
          stampPreviews={stampPreviews}
          selectedImprintIndex={isLive ? null : selectedImprintIndex}
          onSelectImprint={sceneEditing.setSelectedImprintIndex}
          onPlaceImprint={sceneEditing.placeImprint}
          onCommitImprint={sceneEditing.replaceImprint}
          materialNames={materialNames}
          terrainCovers={terrainCovers}
          terrainMasks={sceneEditing.masks}
          hasTerrainFile={terrainText !== null}
          terrainTintPath={terrainTintPath}
          onCommitPaint={sceneEditing.paintCovers}
          onRestorePaint={sceneEditing.reloadDisplayed}
          toolbarSlot={toolbarSlot}
          clearPreviewRef={clearScenePreviewRef}
        />
        {!sceneAvailable && !isLive && !isStandOpen && <ScenePlaceholder isLoading={isLoading} hasEngineFailed={engineError !== null} />}
        {isStandOpen && <StandViewport stand={stand} worldCanvasRef={canvasRef} boneName={standBoneName} projectErrorLines={motionsErrorLines} isEditable={sceneEditing.motionsText !== null} />}
      </main>

      <aside className="project-window__properties">
        <PanelResizeHandle edge="left" width={propertiesWidth} onWidthChange={setPropertiesWidth} label="Ширина панели свойств" />
        {isStandOpen ? (
          <StandSidePanel
            stand={stand}
            fileClips={skeletonRigs.find((rig) => rig.name === stand.settings?.model)?.clips ?? []}
            isEditable={sceneEditing.motionsText !== null}
          />
        ) : selectedImprint !== undefined && selectedImprintIndex !== null ? (
          <ImprintPropertiesPanel
            key={`imprint-${selectedImprintIndex}`}
            index={selectedImprintIndex}
            entry={selectedImprint}
            stampNames={stampShapes.map((shape) => shape.name)}
            canEdit={canEdit}
            onSetValue={(key, value) => sceneEditing.setImprintValue(selectedImprintIndex, key, value)}
            onCopy={() => sceneEditing.copyImprint(selectedImprintIndex)}
            onDelete={() => sceneEditing.deleteImprint(selectedImprintIndex)}
          />
        ) : (
          <PropertiesPanel
            key={isLive ? `live-${displayedSelectedIndex ?? "none"}` : (selectedIndex ?? "none")}
            view={displayedPropertiesView}
            selectedObject={displayedSelectedObject}
            canEdit={displayedCanEdit}
            imageNames={imageNames}
            modelNames={modelNames}
            roadKindNames={roadKindNames}
            declaredProperties={declaredProperties}
            isThreeDimensionalScene={isThreeDimensionalScene}
            cloudImages={{ tiles: imageTiles, cloudNames: cloudImageNames }}
            cloudHandlers={{ onPreview: previewParticleProperty, onCommit: commitParticleProperty, onRemove: removeParticleProperties, onGestureActiveChange: handleParticleGestureChange }}
            disallowDeclare={isLive}
            onSetValue={(key, value) =>
              isLive
                ? battle.liveSelection !== null && battle.setLiveProperty(battle.liveSelection.id, key, value)
                : selectedIndex !== null && sceneEditing.setPropertyValue(selectedIndex, key, value)
            }
            onRemove={(key) =>
              isLive
                ? battle.liveSelection !== null && battle.removeLiveProperty(battle.liveSelection.id, key)
                : selectedIndex !== null && sceneEditing.removeProperty(selectedIndex, key)
            }
            onAdd={(key, value) => {
              if (isLive) return battle.liveSelection !== null ? battle.setLiveProperty(battle.liveSelection.id, key, value) : undefined;
              if (selectedIndex !== null) sceneEditing.addProperty(selectedIndex, key, value);
              return undefined;
            }}
            onDeclare={(key, kind, value) => selectedIndex !== null && sceneEditing.declareProperty(selectedIndex, key, kind, value)}
            onCopy={() => (isLive ? battle.liveSelection !== null && battle.copyLiveObject(battle.liveSelection.id) : selectedIndex !== null && sceneEditing.copyObject(selectedIndex))}
            onDelete={() =>
              isLive ? battle.liveSelection !== null && battle.deleteLiveObject(battle.liveSelection.id) : selectedIndex !== null && sceneEditing.deleteObject(selectedIndex)
            }
          />
        )}
      </aside>

      <footer className="project-window__problems">
        <ProblemsTabs
          errorLines={errorLines}
          warningLines={warningLines}
          isLoading={isLoading}
          stepReport={battle.stepReport}
          messages={battle.messages}
          imageTiles={imageTiles}
          particlesPanel={particlesPanel}
          models={isThreeDimensionalScene ? projectModels : null}
          onSelectObject={battle.setLiveSelectedId}
        />
      </footer>

      {/* Музыка партии и повтора — «Редактор», требование 1: теми же модулями `web/src/sound`, что у страницы игры. */}
      <audio ref={setAudioElement} hidden />
    </div>
  );
}
