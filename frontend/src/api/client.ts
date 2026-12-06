import axios from "axios";

import type {
  Credentials,
  APIError,
} from "../types/api";

let credentials: Credentials | null = null;

export function setCredentials(
  value: Credentials,
): void {
  credentials = value;
}

export function clearCredentials(): void {
  credentials = null;
}

const apiClient = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL || "/api/",

  timeout: 10000,

  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

apiClient.interceptors.request.use(
  (config) => {
    if (credentials) {
      config.auth = {
        username: credentials.username,
        password: credentials.password,
      };
    }

    return config;
  },
);

export function normalizeAPIError(
  error: unknown,
): APIError {

  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? null;
    const data = error.response?.data;

    let message = "API request failed.";

    switch (status) {
      case 400:
        message = "Invalid request.";
        break;

      case 401:
        message = "Authentication required.";
        break;

      case 403:
        message = "Permission denied.";
        break;

      case 404:
        message = "Requested resource not found.";
        break;

      case 409:
        message =
          "State conflict. Refresh before retrying.";
        break;

      case 503:
        message =
          "Backend or controller unavailable.";
        break;

      default:
        if (!error.response) {
          message = "Cannot connect to backend.";
        }
    }

    if (typeof data?.detail === "string") {
      message = data.detail;
    }

    return {
      status,
      message,
      details: data,
    };
  }

  return {
    status: null,
    message:
      error instanceof Error
        ? error.message
        : "Unexpected error.",
  };
}

export default apiClient;
