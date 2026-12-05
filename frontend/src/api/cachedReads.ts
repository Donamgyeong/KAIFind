import type { ScopedMutator } from "swr";

export function invalidateCachedReads(mutate: ScopedMutator, path: string) {
  const foundChanged =
    /^\/found-items(?:\/[^/]+(?:\/(?:collection|drop-off|repost))?)?$/.test(
      path,
    ) || /^\/admin\/post-reports\/[^/]+\/review$/.test(path);
  const lostChanged = /^\/lost-reports(?:\/|$)/.test(path);
  const referencesChanged = /^\/admin\/(?:buildings|categories)(?:\/|$)/.test(
    path,
  );
  if (!foundChanged && !lostChanged && !referencesChanged) return;

  void mutate((key) => {
    if (!Array.isArray(key) || typeof key[0] !== "string") return false;
    const [requestPath] = key[0].split("?", 1);
    // Reference names also appear inside cached lists, and collection can resolve a lost report.
    if (referencesChanged) return true;
    if (
      requestPath === "/lost-reports" ||
      requestPath.startsWith("/lost-reports/")
    ) {
      return foundChanged || lostChanged;
    }
    return (
      foundChanged &&
      (requestPath === "/found-items" ||
        key[0] === "/buildings?includePostedCount=true")
    );
  }, undefined);
}
