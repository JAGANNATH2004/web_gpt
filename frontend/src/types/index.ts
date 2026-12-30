export interface User {
  id: number;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface LocationResult {
  name: string;
  region?: string | null;
  country?: string | null;
  latitude: number;
  longitude: number;
  timezone?: string | null;
}

export interface CurrentWeather {
  location: LocationResult;
  observed_at: string;
  temperature_c: number | null;
  feels_like_c: number | null;
  humidity_pct: number | null;
  wind_speed_kmh: number | null;
  precipitation_mm: number | null;
  rain_probability_pct: number | null;
  weather_code: number | null;
  condition: string;
  icon_key: string;
  source?: string;
  kind?: "current";
}

export interface DailyForecastItem {
  date: string;
  temp_max_c: number | null;
  temp_min_c: number | null;
  rain_probability_pct: number | null;
  precipitation_mm: number | null;
  wind_speed_max_kmh: number | null;
  weather_code: number | null;
  condition: string;
  icon_key: string;
}

export interface HourlyForecastItem {
  time: string;
  temperature_c: number | null;
  humidity_pct: number | null;
  rain_probability_pct: number | null;
  wind_speed_kmh: number | null;
  weather_code: number | null;
  condition: string;
}

export interface ForecastResponse {
  location: LocationResult;
  days: number;
  daily: DailyForecastItem[];
  hourly: HourlyForecastItem[];
  source?: string;
  kind?: "forecast" | "alerts";
  risks?: Array<{
    date: string;
    type: string;
    severity: string;
    detail: string;
  }>;
}

export interface HistoricalDayItem {
  date: string;
  temp_max_c: number | null;
  temp_min_c: number | null;
  temp_mean_c: number | null;
  precipitation_mm: number | null;
  wind_speed_max_kmh: number | null;
  humidity_mean_pct: number | null;
}

export interface HistoricalSummary {
  avg_temp_c: number | null;
  max_temp_c: number | null;
  min_temp_c: number | null;
  total_precipitation_mm: number | null;
  max_wind_speed_kmh: number | null;
  avg_humidity_pct: number | null;
}

export interface HistoricalWeatherResponse {
  location: LocationResult;
  start_date: string;
  end_date: string;
  days_count: number;
  summary: HistoricalSummary;
  daily: HistoricalDayItem[];
  source?: string;
  kind?: "historical";
}

export type InlineWeatherData =
  | (CurrentWeather & { kind: "current" })
  | (ForecastResponse & { kind: "forecast" | "alerts" })
  | (HistoricalWeatherResponse & { kind: "historical" });

export interface ChatMessage {
  id: number;
  session_id: number;
  role: "user" | "assistant" | "system";
  content: string;
  intent: string | null;
  metadata?: {
    location?: string | null;
    ai_provider?: string;
    model_used?: string | null;
    weather_kind?: string | null;
  } | null;
  created_at: string;
  inline_weather?: InlineWeatherData | null;
}

export interface ChatSession {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatSessionDetail {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface ChatAskResponse {
  session_id: number;
  session_title: string;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  intent: string;
  location: string | null;
  weather_data: InlineWeatherData | null;
  ai_provider: string;
  model_used: string | null;
}

export interface SavedLocation {
  id: number;
  city_name: string;
  region: string | null;
  country: string | null;
  latitude: number;
  longitude: number;
  is_default: boolean;
  created_at: string;
}

export interface AlertPreference {
  alerts_enabled: boolean;
  heatwave_temp_c: number;
  heavy_rain_mm: number;
  high_wind_kmh: number;
  updated_at?: string;
}

export interface WeatherAlert {
  id: number;
  location_id: number | null;
  city_name: string;
  alert_type: string;
  severity: "low" | "moderate" | "high" | "severe" | string;
  title: string;
  description: string;
  threshold_value: number | null;
  is_read: boolean;
  triggered_at: string;
}

export interface AlertCheckResponse {
  checked_locations: number;
  new_alerts_count: number;
  external_alerts_checked: boolean;
  alerts: WeatherAlert[];
}
