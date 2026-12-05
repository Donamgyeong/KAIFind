import { useCallback } from "react";
import useSWR from "swr";
import { ApiError } from "./client";
import { useSession } from "./session-context";

export function useCachedRemote<T>(path: string | null, anonymous = false) {
  const { api, checking, lang, revision, user } = useSession();
  const key =
    path && !checking
      ? ([path, lang, revision, user?.userId, user?.role, anonymous] as const)
      : null;
  const { data, error, isLoading, mutate } = useSWR<T, unknown>(
    key,
    ([requestPath]) => api.request<T>(requestPath, { anonymous }),
  );
  const reload = useCallback(() => {
    void mutate();
  }, [mutate]);
  const unavailable =
    error instanceof ApiError && [401, 403, 404].includes(error.status);

  return {
    data: unavailable ? undefined : data,
    error,
    loading: path !== null && (checking || isLoading),
    reload,
  };
}
