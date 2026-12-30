import { ArrowUpRight } from "lucide-react";
import type { InlineWeatherData } from "../../types";
import { WeatherIcon, formatShortDate, severityStyle } from "../../utils/weatherIcons";

export function InlineWeatherCard({
  data,
  onOpenDashboard,
}: {
  data: InlineWeatherData;
  onOpenDashboard: (city: string) => void;
}) {
  const city = data.location?.name;

  if (data.kind === "current") {
    return (
      <div className="mt-4 pt-4 pb-1 border-t border-hairline max-w-[540px] tabular-nums">
        <div className="flex flex-wrap items-baseline justify-between gap-4">
          <div className="flex items-center gap-3">
            <WeatherIcon iconKey={data.icon_key} className="w-6 h-6" />
            <div className="flex items-baseline gap-2.5">
              <span className="font-display text-3xl font-normal text-ink leading-none">
                {data.temperature_c ?? "--"}°
              </span>
              <span className="text-sm text-ink-secondary">{data.condition}</span>
            </div>
          </div>
          {city && (
            <button
              type="button"
              onClick={() => onOpenDashboard(city)}
              className="inline-flex items-center gap-1 text-xs font-medium text-accent-text hover:underline cursor-pointer"
            >
              Full forecast &amp; charts
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-x-6 gap-y-2 mt-4 text-xs">
          <div>
            <dt className="text-ink-muted">Feels like</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">{data.feels_like_c ?? "--"}°C</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Humidity</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">{data.humidity_pct ?? "--"}%</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Wind</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">{data.wind_speed_kmh ?? "--"} km/h</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Rain chance</dt>
            <dd className="text-sm font-medium text-rain mt-0.5">{data.rain_probability_pct ?? "--"}%</dd>
          </div>
        </dl>
      </div>
    );
  }

  if (data.kind === "forecast") {
    return (
      <div className="mt-4 pt-3 border-t border-hairline max-w-[580px] tabular-nums">
        <div className="flex items-center justify-between gap-2 mb-2.5">
          <span className="text-xs font-medium text-ink-secondary">
            {data.location.name} · {data.days}-day outlook
          </span>
          {city && (
            <button
              type="button"
              onClick={() => onOpenDashboard(city)}
              className="inline-flex items-center gap-1 text-xs font-medium text-accent-text hover:underline cursor-pointer"
            >
              Open charts
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="divide-y divide-hairline">
          {data.daily.slice(0, 5).map((d) => (
            <div key={d.date} className="py-2 flex items-center justify-between gap-3 text-sm">
              <span className="w-28 text-ink font-medium shrink-0">{formatShortDate(d.date)}</span>
              <span className="flex items-center gap-2 text-ink-secondary flex-1 min-w-0 truncate">
                <WeatherIcon iconKey={d.icon_key} className="w-4 h-4" />
                <span className="truncate">{d.condition}</span>
              </span>
              <span className="text-xs text-rain w-12 text-right shrink-0">
                {d.rain_probability_pct ?? 0}%
              </span>
              <span className="w-20 text-right shrink-0">
                <span className="text-ink font-medium">{d.temp_max_c ?? "--"}°</span>
                <span className="text-ink-muted mx-1">/</span>
                <span className="text-ink-muted">{d.temp_min_c ?? "--"}°</span>
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (data.kind === "alerts") {
    const risks = data.risks ?? [];
    return (
      <div className="mt-4 pt-3 border-t border-hairline max-w-[580px] tabular-nums">
        <p className="text-xs font-medium text-ink-secondary mb-2">
          Threshold scan for {data.location.name} (next 5 days)
        </p>
        {risks.length === 0 ? (
          <p className="text-sm text-calm">
            Clear outlook — no heatwave, storm, heavy rain, or high wind thresholds are crossed.
          </p>
        ) : (
          <div className="divide-y divide-hairline">
            {risks.map((r, i) => {
              const sev = severityStyle(r.severity);
              return (
                <div key={i} className="py-2.5 flex items-start justify-between gap-4 text-sm">
                  <div>
                    <span className="font-medium text-ink">{formatShortDate(r.date)}</span>
                    <span className="text-ink-secondary"> — {r.detail}</span>
                  </div>
                  <span className={`inline-flex items-center gap-1.5 text-xs font-medium shrink-0 ${sev.text}`}>
                    <span className={`w-1.5 h-1.5 rounded-full ${sev.dot}`} />
                    {sev.label}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  if (data.kind === "historical") {
    const s = data.summary;
    return (
      <div className="mt-4 pt-3 border-t border-hairline max-w-[580px] tabular-nums">
        <div className="flex items-center justify-between gap-2 mb-3">
          <span className="text-xs font-medium text-ink-secondary">
            {data.location.name} · {data.start_date} to {data.end_date}
          </span>
          {city && (
            <button
              type="button"
              onClick={() => onOpenDashboard(city)}
              className="inline-flex items-center gap-1 text-xs font-medium text-accent-text hover:underline cursor-pointer"
            >
              View trend line
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <dt className="text-ink-muted">Mean temp</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">{s.avg_temp_c ?? "--"}°C</dd>
          </div>
          <div>
            <dt className="text-ink-muted">High / low</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">
              {s.max_temp_c ?? "--"}° / {s.min_temp_c ?? "--"}°
            </dd>
          </div>
          <div>
            <dt className="text-ink-muted">Total rain</dt>
            <dd className="text-sm font-medium text-rain mt-0.5">{s.total_precipitation_mm ?? "--"} mm</dd>
          </div>
          <div>
            <dt className="text-ink-muted">Peak wind</dt>
            <dd className="text-sm font-medium text-ink mt-0.5">{s.max_wind_speed_kmh ?? "--"} km/h</dd>
          </div>
        </dl>
      </div>
    );
  }

  return null;
}
