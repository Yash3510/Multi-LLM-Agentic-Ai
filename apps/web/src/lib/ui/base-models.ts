// The base models as a screen takes them: a list the server refuses shows its message and counts as
// empty (api.md, the model list; ADR-0046, point 4).
import type { DataSource, WorkspaceItem } from '$lib/data';
import { toast, toasts } from './toast.svelte';

export const baseModelsFrom = (
  source: Pick<DataSource, 'listBaseModels'>,
): Promise<WorkspaceItem[]> =>
  source.listBaseModels().catch((error: Error) => {
    // Two parts of one screen can both ask; the message shows once.
    if (!toasts.list.some((one) => one.message === error.message)) toast(error.message, 'error');
    return [];
  });
