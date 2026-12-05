import type { Building, Category } from "./types";
import { useCachedRemote } from "./useCachedRemote";

export function useBuildings(includePostedCount = false) {
  return useCachedRemote<{ items: Building[] }>(
    includePostedCount ? "/buildings?includePostedCount=true" : "/buildings",
    true,
  );
}

export function useCategories() {
  return useCachedRemote<{ items: Category[] }>("/categories", true);
}
