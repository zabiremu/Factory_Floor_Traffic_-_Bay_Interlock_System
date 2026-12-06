import apiClient from "./client";

import type {
  AuditLog,
  AuditFilters,
} from "../types/audit";

import type {
  PaginatedResponse,
} from "../types/api";

export async function getAuditLogs(
  filters: AuditFilters = {},
  signal?: AbortSignal,
): Promise<PaginatedResponse<AuditLog>> {

  const response = await apiClient.get<
    PaginatedResponse<AuditLog>
  >("audit-logs/", {
    params: filters,
    signal,
  });

  return response.data;
}
