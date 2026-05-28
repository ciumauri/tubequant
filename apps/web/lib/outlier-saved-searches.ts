import type { OutlierFiltersDraft } from '@/components/dashboard/outlier-discovery-filters-modal';

const STORAGE_KEY = 'tubequant_outlier_saved_searches_v1';

export type SavedOutlierSearch = {
  id: string;
  name: string;
  savedAt: string;
  query: string;
  filters: OutlierFiltersDraft;
};

export function loadSavedOutlierSearches(): SavedOutlierSearch[] {
  if (typeof window === 'undefined') return [];
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(
      (x): x is SavedOutlierSearch =>
        x != null &&
        typeof x === 'object' &&
        typeof (x as SavedOutlierSearch).id === 'string' &&
        typeof (x as SavedOutlierSearch).filters === 'object',
    );
  } catch {
    return [];
  }
}

export function persistSavedOutlierSearches(items: SavedOutlierSearch[]): void {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(0, 30)));
}

export function saveOutlierSearch(entry: Omit<SavedOutlierSearch, 'id' | 'savedAt'>): SavedOutlierSearch {
  const full: SavedOutlierSearch = {
    ...entry,
    id: `s_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    savedAt: new Date().toISOString(),
  };
  const prev = loadSavedOutlierSearches();
  persistSavedOutlierSearches([full, ...prev]);
  return full;
}

export function deleteSavedOutlierSearch(id: string): void {
  persistSavedOutlierSearches(loadSavedOutlierSearches().filter((s) => s.id !== id));
}
