import type {
  AlertCheckResponse,
  AlertPreference,
  ChatAskResponse,
  ChatSession,
  ChatSessionDetail,
  CurrentWeather,
  ForecastResponse,
  HistoricalWeatherResponse,
  LocationResult,
  SavedLocation,
  TokenResponse,
  User,
  WeatherAlert,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://localhost:8000/api";
export const TOKEN_KEY = "weathergpt_access_token";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body?.detail) && body.detail[0]?.msg) {
        detail = body.detail[0].msg;
      }
    } catch {
      // keep fallback detail
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  auth: {
    register: (full_name: string, email: string, password: string) =>
      request<User>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name, email, password }),
      }),
    login: (email: string, password: string) =>
      request<TokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      }),
    me: () => request<User>("/auth/me"),
    updateMe: (full_name: string) =>
      request<User>("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name }),
      }),
    changePassword: (current_password: string, new_password: string) =>
      request<{ detail: string }>("/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password, new_password }),
      }),
  },

  weather: {
    search: (q: string, limit = 5) =>
      request<LocationResult[]>(`/weather/search?q=${encodeURIComponent(q)}&limit=${limit}`),
    current: (city: string) =>
      request<CurrentWeather>(`/weather/current?city=${encodeURIComponent(city)}`),
    forecast: (city: string, days = 7) =>
      request<ForecastResponse>(`/weather/forecast?city=${encodeURIComponent(city)}&days=${days}`),
    historical: (city: string, days = 30) =>
      request<HistoricalWeatherResponse>(
        `/weather/historical?city=${encodeURIComponent(city)}&days=${days}`
      ),
  },

  chat: {
    ask: (message: string, session_id?: number | null, default_city?: string | null) =>
      request<ChatAskResponse>("/chat/ask", {
        method: "POST",
        body: JSON.stringify({
          message,
          session_id: session_id ?? undefined,
          default_city: default_city ?? undefined,
        }),
      }),
    sessions: () => request<ChatSession[]>("/chat/sessions"),
    sessionDetail: (id: number) => request<ChatSessionDetail>(`/chat/sessions/${id}`),
    deleteSession: (id: number) =>
      request<void>(`/chat/sessions/${id}`, { method: "DELETE" }),
  },

  locations: {
    list: () => request<SavedLocation[]>("/locations"),
    add: (city_name: string, is_default = false) =>
      request<SavedLocation>("/locations", {
        method: "POST",
        body: JSON.stringify({ city_name, is_default }),
      }),
    setDefault: (id: number) =>
      request<SavedLocation>(`/locations/${id}/default`, { method: "PATCH" }),
    remove: (id: number) =>
      request<void>(`/locations/${id}`, { method: "DELETE" }),
  },

  alerts: {
    list: (unreadOnly = false) =>
      request<WeatherAlert[]>(`/alerts/active?unread_only=${unreadOnly}`),
    checkNow: () => request<AlertCheckResponse>("/alerts/check", { method: "POST" }),
    markRead: (id: number) =>
      request<WeatherAlert>(`/alerts/${id}/read`, { method: "PATCH" }),
    markAllRead: () =>
      request<{ marked_read: number }>("/alerts/read-all", { method: "POST" }),
    getPreferences: () => request<AlertPreference>("/alerts/preferences"),
    updatePreferences: (pref: Omit<AlertPreference, "updated_at">) =>
      request<AlertPreference>("/alerts/preferences", {
        method: "PUT",
        body: JSON.stringify(pref),
      }),
  },
};
