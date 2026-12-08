import { useQuery, useQueryClient } from "@tanstack/react-query";

const KEY = ["avatar-version"] as const;

/** Shared cache-buster so every copy of the profile picture reloads after an upload. */
export function useAvatarVersion(): number {
  return useQuery({ queryKey: KEY, queryFn: () => Date.now(), staleTime: Infinity, gcTime: Infinity }).data ?? 0;
}

export function useBumpAvatar(): () => void {
  const client = useQueryClient();
  return () => client.setQueryData(KEY, Date.now());
}
