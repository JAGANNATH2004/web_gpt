import { useEffect, useState, type FormEvent } from "react";
import { Plus, Search, Star, X } from "lucide-react";
import {
  ResponsiveContainer,
  ComposedChart,
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { api, ApiError } from "../../api/client";
import { useTheme } from "../../context/ThemeContext";
import type {
  CurrentWeather,
  ForecastResponse,
  HistoricalWeatherResponse,
  SavedLocation,
} from "../../types";
import { WeatherIcon, formatShortDate } from "../../utils/weatherIcons";

interface DashboardViewProps {
  initialCity: string;
  savedLocations: SavedLocation[];
  onLocationSaved: () => Promise<void>;
  onCityChange: (city: string) => void;
}

function DashboardSkeleton() {
  return (
    <div className="space-y-10" aria-busy="true" aria-label="Loading forecast data">
      <div className="grid lg:grid-cols-[1.2fr_1fr] gap-8 pb-8 border-b border-hairline">
        <div className="space-y-3">
          <div className="h-4 w-44 skeleton-block" />
          <div className="h-20 w-48 skeleton-block" />
          <div className="h-4 w-64 skeleton-block" />
        </div>
        <div className="grid grid-cols-2 gap-6 lg:border-l lg:border-hairline lg:pl-8">
          <div className="space-y-2">
            <div className="h-3 w-16 skeleton-block" />
            <div className="h-7 w-20 skeleton-block" />
          </div>
          <div className="space-y-2">
            <div className="h-3 w-16 skeleton-block" />
            <div className="h-7 w-20 skeleton-block" />
          </div>
          <div className="space-y-2">
            <div className="h-3 w-16 skeleton-block" />
            <div className="h-7 w-20 skeleton-block" />
          </div>
          <div className="space-y-2">
            <div className="h-3 w-16 skeleton-block" />
            <div className="h-7 w-20 skeleton-block" />
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <div className="h-4 w-36 skeleton-block" />
        {[0, 1, 2, 3, 4].map((i) => (
          <div key={i} className="h-11 w-full skeleton-block" />
        ))}
      </div>

      <div className="grid lg:grid-cols-2 gap-8">
        <div className="h-64 skeleton-block" />
        <div className="h-64 skeleton-block" />
      </div>
    </div>
  );
}

export function DashboardView({
  initialCity,
  savedLocations,
  onLocationSaved,
  onCityChange,
}: DashboardViewProps) {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === "dark";

  const CHART_COLORS = isDark
    ? {
        grid: "#312F2A",
        axis: "#9C968B",
        high: "#D8744A",
        mean: "#F2EFE9",
        low: "#75A8C4",
        rain: "#75A8C4",
      }
    : {
        grid: "#DBD5C9",
        axis: "#666258",
        high: "#B44D24",
        mean: "#191918",
        low: "#2F5D78",
        rain: "#2F5D78",
      };

  const TOOLTIP_STYLE = isDark
    ? {
        backgroundColor: "#23221F",
        border: "1px solid #4A463F",
        borderRadius: "4px",
        color: "#F2EFE9",
        fontSize: "12px",
        boxShadow: "none",
      }
    : {
        backgroundColor: "#FCFBF8",
        border: "1px solid #BFB7A8",
        borderRadius: "4px",
        color: "#191918",
        fontSize: "12px",
        boxShadow: "none",
      };

  const [searchInput, setSearchInput] = useState(initialCity);
  const [city, setCity] = useState(initialCity);
  const [histDays, setHistDays] = useState<number>(30);
  const [current, setCurrent] = useState<CurrentWeather | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [historical, setHistorical] = useState<HistoricalWeatherResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savingLoc, setSavingLoc] = useState(false);
  const [saveFeedback, setSaveFeedback] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [addingFav, setAddingFav] = useState(false);
  const [favInput, setFavInput] = useState("");

  useEffect(() => {
    if (initialCity && initialCity !== city) {
      setCity(initialCity);
      setSearchInput(initialCity);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialCity]);

  useEffect(() => {
    if (!city) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setSaveFeedback(null);

    Promise.all([
      api.weather.current(city),
      api.weather.forecast(city, 7),
      api.weather.historical(city, histDays),
    ])
      .then(([cur, fc, hist]) => {
        if (cancelled) return;
        setCurrent(cur);
        setForecast(fc);
        setHistorical(hist);
        onCityChange(cur.location.name);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Could not load weather readings. Verify the city name and try again."
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [city, histDays]);

  const handleSearch = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = searchInput.trim();
    if (!trimmed) {
      setError("Enter a city name, such as Tirupati, Chennai, or Bengaluru.");
      return;
    }
    setCity(trimmed);
  };

  const handleSaveCurrentLocation = async () => {
    if (!current) return;
    setSavingLoc(true);
    setSaveFeedback(null);
    try {
      await api.locations.add(current.location.name, savedLocations.length === 0);
      await onLocationSaved();
      setSaveFeedback({ kind: "ok", text: `Added ${current.location.name} to favourites.` });
    } catch (err) {
      setSaveFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not add this city to favourites.",
      });
    } finally {
      setSavingLoc(false);
    }
  };

  const handleAddFavourite = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = favInput.trim();
    if (trimmed.length < 2) {
      setSaveFeedback({ kind: "error", text: "Enter a city name with at least 2 characters." });
      return;
    }
    setSavingLoc(true);
    setSaveFeedback(null);
    try {
      const created = await api.locations.add(trimmed, savedLocations.length === 0);
      setFavInput("");
      setAddingFav(false);
      await onLocationSaved();
      setCity(created.city_name);
      setSearchInput(created.city_name);
      setSaveFeedback({ kind: "ok", text: `Added ${created.city_name} to favourites.` });
    } catch (err) {
      setSaveFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not save that favourite location.",
      });
    } finally {
      setSavingLoc(false);
    }
  };

  const handleRemoveFavourite = async (loc: SavedLocation) => {
    setSaveFeedback(null);
    try {
      await api.locations.remove(loc.id);
      await onLocationSaved();
      setSaveFeedback({ kind: "ok", text: `Removed ${loc.city_name} from favourites.` });
    } catch (err) {
      setSaveFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not remove favourite location.",
      });
    }
  };

  const handleSetDefaultFavourite = async (loc: SavedLocation) => {
    if (loc.is_default) return;
    setSaveFeedback(null);
    try {
      await api.locations.setDefault(loc.id);
      await onLocationSaved();
      setSaveFeedback({ kind: "ok", text: `${loc.city_name} is now your default city.` });
    } catch (err) {
      setSaveFeedback({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not update default city.",
      });
    }
  };

  const savedMatch = current
    ? savedLocations.find((l) => l.city_name.toLowerCase() === current.location.name.toLowerCase())
    : undefined;

  const hourlyData =
    forecast?.hourly.map((h) => ({
      hour: h.time.slice(11, 16),
      temp: h.temperature_c,
      rainProb: h.rain_probability_pct ?? 0,
    })) ?? [];

  const dailyData =
    forecast?.daily.map((d) => ({
      day: d.date.slice(5),
      max: d.temp_max_c,
      min: d.temp_min_c,
      rainMm: d.precipitation_mm ?? 0,
    })) ?? [];

  const historicalData =
    historical?.daily.map((d) => ({
      day: d.date.slice(5),
      max: d.temp_max_c,
      mean: d.temp_mean_c,
      min: d.temp_min_c,
      rain: d.precipitation_mm ?? 0,
    })) ?? [];

  // Compute week min/max bounds for the inline range bar in the forecast ledger
  const weekTemps = forecast?.daily.flatMap((d) => [d.temp_min_c, d.temp_max_c]).filter(
    (v): v is number => typeof v === "number"
  ) ?? [20, 35];
  const weekMin = Math.min(...weekTemps);
  const weekMax = Math.max(...weekTemps);
  const weekSpan = Math.max(1, weekMax - weekMin);

  return (
    <div className="h-full overflow-y-auto bg-paper px-5 sm:px-8 lg:px-12 py-8">
      <div className="max-w-[1060px] mx-auto space-y-12">
        {/* Search Row & Favourite Locations Bar */}
        <div className="space-y-4">
          <form onSubmit={handleSearch} className="flex items-center gap-2 max-w-md">
            <div className="flex items-center gap-2 flex-1 h-11 px-3.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong focus-within:border-ink">
              <Search className="w-4 h-4 text-ink-muted shrink-0" strokeWidth={1.6} />
              <label htmlFor="city-search" className="sr-only">
                Search city
              </label>
              <input
                id="city-search"
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search any city (e.g., Tirupati, Kochi)"
                className="flex-1 bg-transparent text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none min-w-0"
              />
            </div>
            <button
              type="submit"
              className="h-11 px-5 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover text-white font-medium text-sm cursor-pointer shrink-0"
            >
              Show
            </button>
          </form>

          {/* Favourite Locations Manager */}
          <div className="flex flex-wrap items-center gap-2.5 pt-1 pb-3 border-b border-hairline">
            <span className="text-[11px] font-medium uppercase tracking-wider text-ink-muted mr-1">
              Favourites
            </span>

            {savedLocations.map((loc) => {
              const isActive = city.toLowerCase() === loc.city_name.toLowerCase();
              return (
                <div
                  key={loc.id}
                  className={`inline-flex items-center h-9 rounded-[var(--radius-sm)] border text-xs ${
                    isActive
                      ? "bg-accent-wash border-accent text-ink"
                      : "bg-paper-elevated border-hairline hover:border-hairline-strong text-ink-secondary"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => handleSetDefaultFavourite(loc)}
                    title={loc.is_default ? "Default location" : `Set ${loc.city_name} as default`}
                    aria-label={loc.is_default ? `${loc.city_name} is default` : `Set ${loc.city_name} as default`}
                    className={`pl-2.5 pr-1 h-full flex items-center cursor-pointer ${
                      loc.is_default ? "text-accent" : "text-ink-muted hover:text-ink"
                    }`}
                  >
                    <Star className="w-3.5 h-3.5" fill={loc.is_default ? "currentColor" : "none"} />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCity(loc.city_name);
                      setSearchInput(loc.city_name);
                    }}
                    className={`px-1.5 h-full font-medium cursor-pointer ${
                      isActive ? "text-ink" : "hover:text-ink"
                    }`}
                  >
                    {loc.city_name}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRemoveFavourite(loc)}
                    title={`Remove ${loc.city_name} from favourites`}
                    aria-label={`Remove ${loc.city_name} from favourites`}
                    className="pr-2 pl-1 h-full flex items-center text-ink-muted hover:text-severe cursor-pointer"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </div>
              );
            })}

            {savedLocations.length === 0 && !addingFav && (
              <span className="text-xs text-ink-muted">No favourites saved yet.</span>
            )}

            {addingFav ? (
              <form onSubmit={handleAddFavourite} className="inline-flex items-center gap-1.5">
                <label htmlFor="new-fav-city" className="sr-only">
                  Favourite city name
                </label>
                <input
                  id="new-fav-city"
                  type="text"
                  autoFocus
                  value={favInput}
                  onChange={(e) => setFavInput(e.target.value)}
                  placeholder="City name…"
                  className="h-9 w-40 px-2.5 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong focus:border-ink text-xs text-ink placeholder:text-ink-muted/75 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={savingLoc}
                  className="h-9 px-3 rounded-[var(--radius-sm)] bg-ink hover:bg-ink-secondary disabled:opacity-50 text-paper text-xs font-medium cursor-pointer"
                >
                  Save
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAddingFav(false);
                    setFavInput("");
                  }}
                  aria-label="Cancel adding favourite"
                  className="w-9 h-9 rounded-[var(--radius-sm)] flex items-center justify-center text-ink-muted hover:text-ink cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </form>
            ) : (
              <button
                type="button"
                onClick={() => setAddingFav(true)}
                className="h-9 px-3 rounded-[var(--radius-sm)] border border-dashed border-hairline-strong hover:border-ink text-xs font-medium text-ink-secondary hover:text-ink inline-flex items-center gap-1 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                Add favourite
              </button>
            )}
          </div>

          {saveFeedback && (
            <p
              role={saveFeedback.kind === "error" ? "alert" : "status"}
              className={`text-xs ${
                saveFeedback.kind === "error" ? "text-severe" : "text-calm"
              }`}
            >
              {saveFeedback.text}
            </p>
          )}
        </div>

        {error && (
          <div
            role="alert"
            className="px-4 py-3 bg-severe-wash border-l-2 border-severe text-severe text-sm"
          >
            {error}
          </div>
        )}

        {loading && !current && <DashboardSkeleton />}

        {current && (
          <>
            {/* Asymmetric Editorial Hero Readout */}
            <section className="grid lg:grid-cols-[1.25fr_1fr] gap-8 lg:gap-10 pb-10 border-b border-hairline tabular-nums">
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-ink">
                      {current.location.name}
                      {current.location.region ? `, ${current.location.region}` : ""}
                      {current.location.country ? `, ${current.location.country}` : ""}
                    </p>
                    <p className="text-xs text-ink-muted mt-0.5">
                      Observed {current.observed_at.replace("T", " ")} local time
                    </p>
                  </div>

                  <div>
                    {!savedMatch ? (
                      <button
                        type="button"
                        onClick={handleSaveCurrentLocation}
                        disabled={savingLoc}
                        className="h-10 px-3.5 rounded-[var(--radius-sm)] border border-hairline-strong hover:border-ink text-xs font-medium text-ink inline-flex items-center gap-1.5 cursor-pointer"
                      >
                        <Star className="w-3.5 h-3.5 text-ink-secondary" />
                        Add to favourites
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleRemoveFavourite(savedMatch)}
                        className="h-10 px-3.5 rounded-[var(--radius-sm)] border border-accent/40 bg-accent-wash text-xs font-medium text-accent-text inline-flex items-center gap-1.5 cursor-pointer"
                        title="Remove from favourites"
                      >
                        <Star className="w-3.5 h-3.5" fill="currentColor" />
                        Favourited
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex items-end gap-5 pt-1">
                  <span className="font-display text-7xl sm:text-[5.5rem] font-normal leading-[0.9] tracking-[-0.03em] text-ink">
                    {current.temperature_c ?? "--"}°
                  </span>
                  <div className="pb-2 space-y-1">
                    <div className="flex items-center gap-2">
                      <WeatherIcon iconKey={current.icon_key} className="w-6 h-6" />
                      <span className="text-lg text-ink font-medium">{current.condition}</span>
                    </div>
                    <p className="text-sm text-ink-secondary">
                      Feels like {current.feels_like_c ?? "--"}°C
                    </p>
                  </div>
                </div>
              </div>

              {/* Plain Typographic Metrics separated by vertical hairline */}
              <dl className="grid grid-cols-2 gap-x-8 gap-y-6 lg:border-l lg:border-hairline lg:pl-10 self-center">
                <div>
                  <dt className="text-xs text-ink-muted uppercase tracking-wide">Humidity</dt>
                  <dd className="font-display text-3xl font-normal text-ink mt-1">
                    {current.humidity_pct ?? "--"}
                    <span className="text-base text-ink-muted font-sans ml-0.5">%</span>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-ink-muted uppercase tracking-wide">Wind speed</dt>
                  <dd className="font-display text-3xl font-normal text-ink mt-1">
                    {current.wind_speed_kmh ?? "--"}
                    <span className="text-sm text-ink-muted font-sans ml-1">km/h</span>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-ink-muted uppercase tracking-wide">Rain chance</dt>
                  <dd className="font-display text-3xl font-normal text-rain mt-1">
                    {current.rain_probability_pct ?? "--"}
                    <span className="text-base text-ink-muted font-sans ml-0.5">%</span>
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-ink-muted uppercase tracking-wide">Precipitation</dt>
                  <dd className="font-display text-3xl font-normal text-ink mt-1">
                    {current.precipitation_mm ?? "--"}
                    <span className="text-sm text-ink-muted font-sans ml-1">mm</span>
                  </dd>
                </div>
              </dl>
            </section>

            {/* Printed-Almanac 7-Day Forecast Ledger */}
            {forecast && (
              <section className="space-y-4 tabular-nums">
                <div className="flex items-baseline justify-between gap-4">
                  <h2 className="font-display text-2xl font-normal text-ink">Seven-day outlook</h2>
                  <span className="text-xs text-ink-muted">
                    Week span {weekMin.toFixed(1)}° – {weekMax.toFixed(1)}°C
                  </span>
                </div>

                <div className="border-t border-b border-hairline divide-y divide-hairline">
                  {forecast.daily.map((d) => {
                    const leftPct =
                      d.temp_min_c !== null ? ((d.temp_min_c - weekMin) / weekSpan) * 100 : 0;
                    const widthPct =
                      d.temp_min_c !== null && d.temp_max_c !== null
                        ? Math.max(6, ((d.temp_max_c - d.temp_min_c) / weekSpan) * 100)
                        : 20;

                    return (
                      <div
                        key={d.date}
                        className="py-3 grid grid-cols-[108px_1fr_56px_auto] sm:grid-cols-[130px_1fr_76px_72px_180px] items-center gap-3 sm:gap-5 text-sm"
                      >
                        <span className="font-medium text-ink">{formatShortDate(d.date)}</span>

                        <span className="flex items-center gap-2 text-ink-secondary min-w-0 truncate">
                          <WeatherIcon iconKey={d.icon_key} className="w-4 h-4" />
                          <span className="truncate">{d.condition}</span>
                        </span>

                        <span className="text-xs text-rain text-right">
                          {d.rain_probability_pct ?? 0}%
                        </span>

                        <span className="hidden sm:block text-xs text-ink-muted text-right">
                          {d.precipitation_mm ?? 0} mm
                        </span>

                        {/* Range Bar + Low/High */}
                        <div className="flex items-center gap-2.5 justify-end">
                          <span className="text-xs text-ink-muted w-9 text-right">
                            {d.temp_min_c ?? "--"}°
                          </span>
                          <div className="hidden sm:block relative h-1.5 w-24 rounded-full bg-paper-hover overflow-hidden">
                            <div
                              className="absolute top-0 bottom-0 rounded-full"
                              style={{
                                left: `${leftPct}%`,
                                width: `${widthPct}%`,
                                background: `linear-gradient(90deg, ${CHART_COLORS.low}, ${CHART_COLORS.high})`,
                              }}
                            />
                          </div>
                          <span className="text-xs font-semibold text-ink w-9">
                            {d.temp_max_c ?? "--"}°
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </section>
            )}

            {/* Forecast Charts (open canvas, hairline rules — no nested card boxes) */}
            <section className="grid lg:grid-cols-2 gap-10">
              <div className="space-y-3">
                <div className="border-b border-hairline pb-2">
                  <h3 className="text-sm font-semibold text-ink">Next 24 hours</h3>
                  <p className="text-xs text-ink-muted">Hourly temperature (°C) and rain probability (%)</p>
                </div>
                <div className="h-64 pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={hourlyData} margin={{ left: -12, right: -12 }}>
                      <CartesianGrid strokeDasharray="2 4" stroke={CHART_COLORS.grid} vertical={false} />
                      <XAxis dataKey="hour" stroke={CHART_COLORS.axis} fontSize={11} tickLine={false} />
                      <YAxis yAxisId="temp" stroke={CHART_COLORS.high} fontSize={11} unit="°" tickLine={false} axisLine={false} />
                      <YAxis yAxisId="rain" orientation="right" stroke={CHART_COLORS.rain} fontSize={11} unit="%" domain={[0, 100]} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: "11px", color: CHART_COLORS.axis }} />
                      <Bar
                        yAxisId="rain"
                        dataKey="rainProb"
                        name="Rain chance (%)"
                        fill={CHART_COLORS.rain}
                        fillOpacity={0.3}
                        radius={[2, 2, 0, 0]}
                      />
                      <Line
                        yAxisId="temp"
                        type="monotone"
                        dataKey="temp"
                        name="Temp (°C)"
                        stroke={CHART_COLORS.high}
                        strokeWidth={2}
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="space-y-3">
                <div className="border-b border-hairline pb-2">
                  <h3 className="text-sm font-semibold text-ink">Daily range &amp; rainfall</h3>
                  <p className="text-xs text-ink-muted">High / low temperature (°C) and expected rain (mm)</p>
                </div>
                <div className="h-64 pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={dailyData} margin={{ left: -12, right: -12 }}>
                      <CartesianGrid strokeDasharray="2 4" stroke={CHART_COLORS.grid} vertical={false} />
                      <XAxis dataKey="day" stroke={CHART_COLORS.axis} fontSize={11} tickLine={false} />
                      <YAxis yAxisId="temp" stroke={CHART_COLORS.axis} fontSize={11} unit="°" tickLine={false} axisLine={false} />
                      <YAxis yAxisId="rain" orientation="right" stroke={CHART_COLORS.rain} fontSize={11} unit="mm" tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={TOOLTIP_STYLE} />
                      <Legend wrapperStyle={{ fontSize: "11px", color: CHART_COLORS.axis }} />
                      <Bar
                        yAxisId="rain"
                        dataKey="rainMm"
                        name="Rainfall (mm)"
                        fill={CHART_COLORS.rain}
                        fillOpacity={0.35}
                        radius={[2, 2, 0, 0]}
                      />
                      <Line yAxisId="temp" type="monotone" dataKey="max" name="High (°C)" stroke={CHART_COLORS.high} strokeWidth={2} />
                      <Line yAxisId="temp" type="monotone" dataKey="min" name="Low (°C)" stroke={CHART_COLORS.low} strokeWidth={2} />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            {/* Historical Archive Section */}
            {historical && (
              <section className="pt-8 border-t border-hairline space-y-8 tabular-nums">
                <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                  <div>
                    <h2 className="font-display text-2xl font-normal text-ink">
                      Historical record
                    </h2>
                    <p className="text-xs text-ink-muted mt-1">
                      {historical.start_date} through {historical.end_date} · {historical.days_count}{" "}
                      days via Open-Meteo Archive
                    </p>
                  </div>

                  {/* Underlined range switcher */}
                  <div className="flex gap-5 border-b border-hairline">
                    {[7, 14, 30, 90].map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => setHistDays(d)}
                        className={`pb-2 text-xs font-medium border-b-2 -mb-[1px] cursor-pointer ${
                          histDays === d
                            ? "border-accent text-ink"
                            : "border-transparent text-ink-muted hover:text-ink"
                        }`}
                      >
                        {d} days
                      </button>
                    ))}
                  </div>
                </div>

                {/* Plain hairline summary strip */}
                <dl className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-y-5 gap-x-6 pb-6 border-b border-hairline">
                  <div>
                    <dt className="text-xs text-ink-muted">Mean temp</dt>
                    <dd className="font-display text-2xl text-ink mt-0.5">
                      {historical.summary.avg_temp_c ?? "--"}°
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-ink-muted">Peak high</dt>
                    <dd className="font-display text-2xl text-accent-text mt-0.5">
                      {historical.summary.max_temp_c ?? "--"}°
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-ink-muted">Lowest low</dt>
                    <dd className="font-display text-2xl text-rain mt-0.5">
                      {historical.summary.min_temp_c ?? "--"}°
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-ink-muted">Total rain</dt>
                    <dd className="font-display text-2xl text-rain mt-0.5">
                      {historical.summary.total_precipitation_mm ?? "--"}
                      <span className="text-xs font-sans text-ink-muted ml-1">mm</span>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-ink-muted">Max wind</dt>
                    <dd className="font-display text-2xl text-ink mt-0.5">
                      {historical.summary.max_wind_speed_kmh ?? "--"}
                      <span className="text-xs font-sans text-ink-muted ml-1">km/h</span>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-ink-muted">Avg humidity</dt>
                    <dd className="font-display text-2xl text-ink mt-0.5">
                      {historical.summary.avg_humidity_pct ?? "--"}%
                    </dd>
                  </div>
                </dl>

                <div className="grid lg:grid-cols-2 gap-10">
                  <div className="space-y-2">
                    <p className="text-xs font-medium text-ink-secondary">
                      Daily temperature trend (°C)
                    </p>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={historicalData} margin={{ left: -16, right: 4 }}>
                          <CartesianGrid strokeDasharray="2 4" stroke={CHART_COLORS.grid} vertical={false} />
                          <XAxis dataKey="day" stroke={CHART_COLORS.axis} fontSize={11} tickLine={false} />
                          <YAxis stroke={CHART_COLORS.axis} fontSize={11} unit="°" tickLine={false} axisLine={false} />
                          <Tooltip contentStyle={TOOLTIP_STYLE} />
                          <Legend wrapperStyle={{ fontSize: "11px", color: CHART_COLORS.axis }} />
                          <Line type="monotone" dataKey="max" name="Max" stroke={CHART_COLORS.high} dot={false} strokeWidth={1.75} />
                          <Line type="monotone" dataKey="mean" name="Mean" stroke={CHART_COLORS.mean} dot={false} strokeWidth={1.75} />
                          <Line type="monotone" dataKey="min" name="Min" stroke={CHART_COLORS.low} dot={false} strokeWidth={1.75} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="space-y-2">
                    <p className="text-xs font-medium text-ink-secondary">
                      Daily rainfall totals (mm)
                    </p>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={historicalData} margin={{ left: -16, right: 4 }}>
                          <CartesianGrid strokeDasharray="2 4" stroke={CHART_COLORS.grid} vertical={false} />
                          <XAxis dataKey="day" stroke={CHART_COLORS.axis} fontSize={11} tickLine={false} />
                          <YAxis stroke={CHART_COLORS.axis} fontSize={11} unit="mm" tickLine={false} axisLine={false} />
                          <Tooltip contentStyle={TOOLTIP_STYLE} />
                          <Bar dataKey="rain" name="Rainfall (mm)" fill={CHART_COLORS.rain} radius={[2, 2, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>
              </section>
            )}
          </>
        )}
      </div>
    </div>
  );
}
