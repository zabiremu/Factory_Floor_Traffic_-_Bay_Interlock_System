export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface APIHealthResponse {
  status: string;
  message: string;
  version: string;
}

export interface APIError {
  status: number | null;
  message: string;
  details?: unknown;
}

export interface Credentials {
  username: string;
  password: string;
}
