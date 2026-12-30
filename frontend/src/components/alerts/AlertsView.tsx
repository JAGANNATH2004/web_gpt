import { useEffect, useState, type FormEvent } from "react";
import { Bell, CheckCheck, Loader2, Plus, RefreshCw, Star, Trash2 } from "lucide-react";
import { api, ApiError } from "../../api/client";
import type { AlertPreference, SavedLocation, WeatherAlert } from "../../types";
import { severityStyle } from "../../utils/weatherIcons";

interface AlertsViewProps {
  alerts: WeatherAlert[];
  locations: SavedLocation[];
  onRefresh: () => Promise<void>;
  onOpenDashboard: (city: string) => void;
}

export function AlertsView({ alerts, locations, onRefresh, onOpenDashboard }: AlertsViewProps) {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [checking, setChecking] = useState(false);
  const [notice, setNotice] = useState<{ kind: "info" | "error"; text: string } | null>(null);

  const [newCity, setNewCity] = useState("");
  const [addingCity, setAddingCity] = useState(false);

  const [pref, setPref] = useState<AlertPreference>({
    alerts_enabled: true,
    heatwave_temp_c: 40,
    heavy_rain_mm: 20,
    high_wind_kmh: 50,
  });
  const [savingPref, setSavingPref] = useState(false);

  useEffect(() => {
    api.alerts
      .getPreferences()
      .then(setPref)
      .catch(() => {});
  }, []);

  const visibleAlerts = unreadOnly ? alerts.filter((a) => !a.is_read) : alerts;

  const handleCheckNow = async () => {
    setChecking(true);
    setNotice(null);
    try {
      const res = await api.alerts.checkNow();
      await onRefresh();
      const sourceNote = res.external_alerts_checked ? " including WeatherAPI advisories" : "";
      setNotice({
        kind: "info",
        text: `Checked ${res.checked_locations} saved ${res.checked_locations === 1 ? "city" : "cities"}${sourceNote}. ${res.new_alerts_count} new ${res.new_alerts_count === 1 ? "alert" : "alerts"} recorded.`,
      });
      if (
        res.new_alerts_count > 0 &&
        "Notification" in window &&
        Notification.permission === "granted"
      ) {
        new Notification("WeatherGPT alert", {
          body: `${res.new_alerts_count} new weather alert(s) for your watched cities.`,
        });
      }
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not run alert check right now.",
      });
    } finally {
      setChecking(false);
    }
  };

  const handleEnableBrowserNotifications = async () => {
    if (!("Notification" in window)) {
      setNotice({ kind: "error", text: "This browser does not support desktop notifications." });
      return;
    }
    const permission = await Notification.requestPermission();
    setNotice({
      kind: permission === "granted" ? "info" : "error",
      text:
        permission === "granted"
          ? "Browser notifications are on for new severe alerts."
          : `Browser notifications are ${permission}. You can change this in your browser site settings.`,
    });
  };

  const handleAddLocation = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = newCity.trim();
    if (trimmed.length < 2) {
      setNotice({ kind: "error", text: "Enter a city name with at least 2 characters." });
      return;
    }
    setAddingCity(true);
    setNotice(null);
    try {
      await api.locations.add(trimmed, locations.length === 0);
      setNewCity("");
      await onRefresh();
      setNotice({ kind: "info", text: `Added ${trimmed} to your watched cities.` });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not add that city.",
      });
    } finally {
      setAddingCity(false);
    }
  };

  const handleSavePreferences = async (e: FormEvent) => {
    e.preventDefault();
    if (pref.heatwave_temp_c < 25 || pref.heatwave_temp_c > 55) {
      setNotice({ kind: "error", text: "Heatwave threshold must be between 25°C and 55°C." });
      return;
    }
    if (pref.heavy_rain_mm < 1 || pref.heavy_rain_mm > 300) {
      setNotice({ kind: "error", text: "Heavy rain threshold must be between 1 and 300 mm/day." });
      return;
    }
    if (pref.high_wind_kmh < 15 || pref.high_wind_kmh > 200) {
      setNotice({ kind: "error", text: "Wind threshold must be between 15 and 200 km/h." });
      return;
    }

    setSavingPref(true);
    setNotice(null);
    try {
      const updated = await api.alerts.updatePreferences({
        alerts_enabled: pref.alerts_enabled,
        heatwave_temp_c: Number(pref.heatwave_temp_c),
        heavy_rain_mm: Number(pref.heavy_rain_mm),
        high_wind_kmh: Number(pref.high_wind_kmh),
      });
      setPref(updated);
      setNotice({ kind: "info", text: "Saved alert thresholds." });
    } catch (err) {
      setNotice({
        kind: "error",
        text: err instanceof ApiError ? err.message : "Could not save threshold changes.",
      });
    } finally {
      setSavingPref(false);
    }
  };

  return (
    <div className="h-full overflow-y-auto bg-paper px-5 sm:px-8 lg:px-12 py-8">
      <div className="max-w-[1060px] mx-auto space-y-10">
        {/* Header Row */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 pb-6 border-b border-hairline">
          <div className="space-y-1">
            <h2 className="font-display text-3xl font-normal text-ink">
              Alerts &amp; watched cities
            </h2>
            <p className="text-sm text-ink-secondary">
              Background checks run every 30 minutes against your thresholds and WeatherAPI
              advisories.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              type="button"
              onClick={handleEnableBrowserNotifications}
              className="h-11 px-4 rounded-[var(--radius-sm)] border border-hairline-strong hover:border-ink text-xs font-medium text-ink inline-flex items-center gap-1.5 cursor-pointer"
            >
              <Bell className="w-3.5 h-3.5 text-ink-secondary" />
              Browser alerts
            </button>
            <button
              type="button"
              onClick={handleCheckNow}
              disabled={checking}
              className="h-11 px-4 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover disabled:opacity-60 text-white text-xs font-medium inline-flex items-center gap-1.5 cursor-pointer"
            >
              {checking ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <RefreshCw className="w-3.5 h-3.5" />
              )}
              Check now
            </button>
          </div>
        </div>

        {notice && (
          <div
            role={notice.kind === "error" ? "alert" : "status"}
            className={`px-4 py-3 border-l-2 text-sm ${
              notice.kind === "error"
                ? "bg-severe-wash border-severe text-severe"
                : "bg-paper-alt border-ink text-ink"
            }`}
          >
            {notice.text}
          </div>
        )}

        <div className="grid lg:grid-cols-[1.6fr_1fr] gap-12 items-start">
          {/* Left: Ruled Alerts Ledger */}
          <section className="space-y-4">
            <div className="flex items-center justify-between gap-4 border-b border-hairline pb-3">
              <div className="flex items-baseline gap-2.5">
                <h3 className="text-sm font-semibold text-ink">Recorded alerts</h3>
                <span className="text-xs text-ink-muted tabular-nums">{visibleAlerts.length}</span>
              </div>

              <div className="flex items-center gap-4 text-xs">
                <button
                  type="button"
                  onClick={() => setUnreadOnly((v) => !v)}
                  className={`pb-0.5 border-b cursor-pointer ${
                    unreadOnly
                      ? "border-accent text-ink font-medium"
                      : "border-transparent text-ink-muted hover:text-ink"
                  }`}
                >
                  {unreadOnly ? "Showing unread" : "Unread only"}
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await api.alerts.markAllRead();
                    await onRefresh();
                  }}
                  className="inline-flex items-center gap-1 text-ink-secondary hover:text-ink cursor-pointer"
                >
                  <CheckCheck className="w-3.5 h-3.5" />
                  Mark all read
                </button>
              </div>
            </div>

            {visibleAlerts.length === 0 ? (
              <div className="py-12 space-y-2 border-b border-hairline">
                <p className="font-display text-xl text-ink">Nothing flagged right now.</p>
                <p className="text-sm text-ink-secondary max-w-md">
                  {locations.length === 0
                    ? "Add a city on the right so WeatherGPT knows where to watch for storms, heavy rain, or heat."
                    : "Run a manual check above or adjust your thresholds if you want earlier warnings."}
                </p>
              </div>
            ) : (
              <div className="divide-y divide-hairline border-b border-hairline">
                {visibleAlerts.map((alert) => {
                  const sev = severityStyle(alert.severity);
                  return (
                    <article
                      key={alert.id}
                      className={`py-5 flex flex-col sm:flex-row sm:items-start justify-between gap-4 ${
                        alert.is_read ? "opacity-65" : ""
                      }`}
                    >
                      <div className="space-y-1.5 max-w-[60ch]">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
                          <span className={`inline-flex items-center gap-1.5 font-medium ${sev.text}`}>
                            <span className={`w-1.5 h-1.5 rounded-full ${sev.dot}`} />
                            {sev.label}
                          </span>
                          <span className="font-medium text-ink">{alert.city_name}</span>
                          <span className="text-ink-muted capitalize">
                            {alert.alert_type.replace("_", " ")}
                          </span>
                        </div>
                        <h4 className="text-[15px] font-semibold text-ink">{alert.title}</h4>
                        <p className="text-sm text-ink-secondary leading-relaxed">
                          {alert.description}
                        </p>
                      </div>

                      {!alert.is_read && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.alerts.markRead(alert.id);
                            await onRefresh();
                          }}
                          className="h-9 px-3 rounded-[var(--radius-sm)] border border-hairline-strong hover:border-ink text-xs text-ink shrink-0 self-start cursor-pointer"
                        >
                          Mark read
                        </button>
                      )}
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {/* Right: Locations + Thresholds */}
          <aside className="space-y-10 lg:border-l lg:border-hairline lg:pl-10">
            {/* Saved Cities */}
            <section className="space-y-4">
              <h3 className="text-sm font-semibold text-ink border-b border-hairline pb-3">
                Watched cities
              </h3>

              <form onSubmit={handleAddLocation} className="flex gap-2">
                <label htmlFor="watch-city" className="sr-only">
                  City to watch
                </label>
                <input
                  id="watch-city"
                  type="text"
                  value={newCity}
                  onChange={(e) => setNewCity(e.target.value)}
                  placeholder="Add city (e.g., Nellore)"
                  className="flex-1 h-11 px-3 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink placeholder:text-ink-muted/75 focus:outline-none focus:border-ink min-w-0"
                />
                <button
                  type="submit"
                  disabled={addingCity}
                  className="h-11 px-3.5 rounded-[var(--radius-sm)] bg-ink hover:bg-ink-secondary disabled:opacity-50 text-paper text-xs font-medium inline-flex items-center gap-1 cursor-pointer shrink-0"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Add
                </button>
              </form>

              {locations.length === 0 ? (
                <p className="text-sm text-ink-muted">No cities saved yet.</p>
              ) : (
                <ul className="divide-y divide-hairline border-b border-hairline">
                  {locations.map((loc) => (
                    <li
                      key={loc.id}
                      className="py-3 flex items-center justify-between gap-2 min-h-[48px]"
                    >
                      <button
                        type="button"
                        onClick={() => onOpenDashboard(loc.city_name)}
                        className="text-left min-w-0 cursor-pointer group"
                      >
                        <p className="text-sm font-medium text-ink group-hover:text-accent-text truncate">
                          {loc.city_name}
                        </p>
                        <p className="text-xs text-ink-muted truncate">
                          {[loc.region, loc.country].filter(Boolean).join(", ")}
                        </p>
                      </button>

                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={async () => {
                            await api.locations.setDefault(loc.id);
                            await onRefresh();
                          }}
                          title={loc.is_default ? "Default city" : "Set as default city"}
                          aria-label={loc.is_default ? "Default city" : `Set ${loc.city_name} as default`}
                          className={`w-9 h-9 rounded-[var(--radius-sm)] flex items-center justify-center cursor-pointer ${
                            loc.is_default
                              ? "text-accent"
                              : "text-ink-muted hover:text-ink"
                          }`}
                        >
                          <Star className="w-4 h-4" fill={loc.is_default ? "currentColor" : "none"} />
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            await api.locations.remove(loc.id);
                            await onRefresh();
                          }}
                          title={`Remove ${loc.city_name}`}
                          aria-label={`Remove ${loc.city_name}`}
                          className="w-9 h-9 rounded-[var(--radius-sm)] flex items-center justify-center text-ink-muted hover:text-severe cursor-pointer"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            {/* Threshold Form */}
            <form onSubmit={handleSavePreferences} className="space-y-4">
              <div className="flex items-center justify-between border-b border-hairline pb-3">
                <h3 className="text-sm font-semibold text-ink">Alert thresholds</h3>
                <label className="inline-flex items-center gap-2 text-xs text-ink-secondary cursor-pointer">
                  <input
                    type="checkbox"
                    checked={pref.alerts_enabled}
                    onChange={(e) => setPref({ ...pref, alerts_enabled: e.target.checked })}
                    className="w-4 h-4 accent-[#B44D24]"
                  />
                  Active
                </label>
              </div>

              <div className="space-y-4 tabular-nums">
                <div>
                  <label htmlFor="pref-heat" className="block text-xs text-ink-secondary mb-1.5">
                    Heatwave max temperature (°C)
                  </label>
                  <input
                    id="pref-heat"
                    type="number"
                    min={25}
                    max={55}
                    step={0.5}
                    value={pref.heatwave_temp_c}
                    onChange={(e) =>
                      setPref({ ...pref, heatwave_temp_c: Number(e.target.value) })
                    }
                    className="w-full h-11 px-3 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink focus:outline-none focus:border-ink"
                  />
                </div>
                <div>
                  <label htmlFor="pref-rain" className="block text-xs text-ink-secondary mb-1.5">
                    Heavy rainfall (mm / day)
                  </label>
                  <input
                    id="pref-rain"
                    type="number"
                    min={1}
                    max={300}
                    step={1}
                    value={pref.heavy_rain_mm}
                    onChange={(e) =>
                      setPref({ ...pref, heavy_rain_mm: Number(e.target.value) })
                    }
                    className="w-full h-11 px-3 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink focus:outline-none focus:border-ink"
                  />
                </div>
                <div>
                  <label htmlFor="pref-wind" className="block text-xs text-ink-secondary mb-1.5">
                    High wind speed (km/h)
                  </label>
                  <input
                    id="pref-wind"
                    type="number"
                    min={15}
                    max={200}
                    step={1}
                    value={pref.high_wind_kmh}
                    onChange={(e) =>
                      setPref({ ...pref, high_wind_kmh: Number(e.target.value) })
                    }
                    className="w-full h-11 px-3 rounded-[var(--radius-sm)] bg-paper-elevated border border-hairline-strong text-sm text-ink focus:outline-none focus:border-ink"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={savingPref}
                className="w-full h-11 rounded-[var(--radius-sm)] bg-ink hover:bg-ink-secondary disabled:opacity-60 text-paper text-sm font-medium cursor-pointer"
              >
                {savingPref ? "Saving…" : "Save thresholds"}
              </button>
            </form>
          </aside>
        </div>
      </div>
    </div>
  );
}
