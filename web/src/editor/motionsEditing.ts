import { beginAction, beginMotionsCreation, type EditSessionState, type EditSnapshot } from "./editSession";
import { EMPTY_MOTIONS_TEXT, motionsTextWithNewMotion, motionsTextWithoutMotion, readMotionSettings } from "./motionsFile";
import { chooseMotionsFilePath, parseProjectFilePaths } from "./projectFiles";
import { addMotionsFilePath, removeMotionReferencesFromGameJson } from "./sceneTextEditing";

/** Что правка списка движений делает с сессией: новое состояние и `game.json` (создание дописывает `files.motions`, удаление снимает ссылки `idle`/`walk`/`run`/`climb`). */
export type MotionCreationPlan = { state: EditSessionState; gameJsonText: string };

/**
 * Новое движение — «Анимация», требование 5: дописывается в `motions.json`. У игры без файла движений первое движение заводит
 * его: имя `motions.json` (или `motions-2.json` и дальше, если занято), ключ `files.motions` дописан в `game.json`, а отмена вернёт
 * пустую таблицу, не «файла нет». `null` — действия нет: имя пустое или занято.
 */
export async function planMotionCreation(
  session: EditSessionState,
  gameJsonText: string,
  isFilePresent: (relativePath: string) => Promise<boolean>,
  motion: { name: string; model: string; clip: string },
): Promise<MotionCreationPlan | null> {
  const paths = parseProjectFilePaths(gameJsonText);
  if (paths === null) return null;
  const motionsText = motionsTextWithNewMotion(session.displayed.motionsText, motion.name, motion.model, motion.clip);
  if (motionsText === null) return null;
  if (session.displayed.motionsText !== null) {
    const candidate: EditSnapshot = { ...session.displayed, motionsText };
    return { state: beginAction(session, candidate), gameJsonText };
  }
  const motionsPath = paths.motions === null ? await chooseMotionsFilePath(isFilePresent) : null;
  const addPath =
    motionsPath === null
      ? undefined
      : (text: string): string => (parseProjectFilePaths(text)?.motions === null ? addMotionsFilePath(text, motionsPath) : text);
  const nextGameJsonText = addPath === undefined ? gameJsonText : addPath(gameJsonText);
  const candidate: EditSnapshot = {
    ...session.displayed,
    motionsText,
    ...(session.displayed.gameJsonText !== undefined ? { gameJsonText: nextGameJsonText } : {}),
  };
  const state = beginMotionsCreation(session, candidate, EMPTY_MOTIONS_TEXT, addPath);
  return { state, gameJsonText: nextGameJsonText };
}

/**
 * Удаление движения на стенде: убирает запись и ссылки `upper` той же модели из `motions.json`, а также привязки
 * `idle`/`walk`/`run`/`climb` на это движение у его модели в `game.json`, одним действием с откатом обоих файлов. `null` — такого движения нет.
 */
export function planMotionDeletion(session: EditSessionState, gameJsonText: string, name: string): MotionCreationPlan | null {
  const removedModel = readMotionSettings(session.displayed.motionsText, name)?.model;
  const motionsText = motionsTextWithoutMotion(session.displayed.motionsText, name);
  if (motionsText === null) return null;
  const nextGameJsonText = removedModel === undefined ? gameJsonText : removeMotionReferencesFromGameJson(gameJsonText, name, removedModel);
  const baseSession: EditSessionState =
    nextGameJsonText !== gameJsonText && session.displayed.gameJsonText === undefined
      ? { ...session, displayed: { ...session.displayed, gameJsonText } }
      : session;
  const candidate: EditSnapshot = {
    ...baseSession.displayed,
    motionsText,
    ...(baseSession.displayed.gameJsonText !== undefined || nextGameJsonText !== gameJsonText ? { gameJsonText: nextGameJsonText } : {}),
  };
  return { state: beginAction(baseSession, candidate), gameJsonText: nextGameJsonText };
}
