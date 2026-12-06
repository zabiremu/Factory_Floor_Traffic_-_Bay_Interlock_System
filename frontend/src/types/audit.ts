export type AuditSeverity =
  | "INFO"
  | "WARNING"
  | "ERROR"
  | "CRITICAL";

export interface AuditLog {
  id: number;
  junction: number | null;
  junction_code: string | null;
  event_type: string;
  source: string;
  severity: AuditSeverity;
  description: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface AuditFilters {
  junction?: number;
  severity?: AuditSeverity;
  event_type?: string;
  source?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
}
