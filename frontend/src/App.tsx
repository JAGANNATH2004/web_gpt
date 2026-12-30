import { useCallback, useEffect, useState } from "react";
import { Loader2, LogOut, Menu, Plus, Trash2, X } from "lucide-react";
import { api, ApiError } from "./api/client";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthPage } from "./pages/AuthPage";
import { ChatView } from "./components/chat/ChatView";
import { DashboardView } from "./components/dashboard/DashboardView";
import { AlertsView } from "./components/alerts/AlertsView";
import { ProfileView } from "./components/profile/ProfileView";
import type { ChatMessage, ChatSession, SavedLocation, WeatherAlert } from "./types";

type ActiveTab = "chat" | "dashboard" | "alerts" | "profile";

function Workspace() {
  const { user, logout } = useAuth();
  const [activeTab, setActiveTab] = useState<ActiveTab>("chat");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  // Chat state
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);

  // Locations & alerts state
  const [locations, setLocations] = useState<SavedLocation[]>([]);
  const [alerts, setAlerts] = useState<WeatherAlert[]>([]);
  const [activeCity, setActiveCity] = useState<string>("Tirupati");

  const refreshSidebarData = useCallback(async () => {
    try {
      const [sess, locs, al] = await Promise.all([
        api.chat.sessions(),
        api.locations.list(),
        api.alerts.list(false),
      ]);
      setSessions(sess);
      setLocations(locs);
      setAlerts(al);
      const defaultLoc = locs.find((l) => l.is_default) || locs[0];
      if (defaultLoc) {
        setActiveCity(defaultLoc.city_name);
      }
    } catch {
      // background refresh failure should not block workspace
    }
  }, []);

  useEffect(() => {
    refreshSidebarData();
  }, [refreshSidebarData]);

  const unreadAlerts = alerts.filter((a) => !a.is_read);
  const urgentAlert = unreadAlerts.find(
    (a) => a.severity === "severe" || a.severity === "high"
  );

  const handleNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setChatError(null);
    setActiveTab("chat");
    setSidebarOpen(false);
  };

  const handleSelectSession = async (sessionId: number) => {
    setChatError(null);
    try {
      const detail = await api.chat.sessionDetail(sessionId);
      setActiveSessionId(detail.id);
      setMessages(detail.messages);
      setActiveTab("chat");
      setSidebarOpen(false);
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : "Could not load that conversation.");
    }
  };

  const handleDeleteSession = async (sessionId: number) => {
    try {
      await api.chat.deleteSession(sessionId);
      if (activeSessionId === sessionId) {
        setActiveSessionId(null);
        setMessages([]);
      }
      await refreshSidebarData();
    } catch {
      // ignore delete error
    }
  };

  const handleSendMessage = async (text: string) => {
    setSending(true);
    setChatError(null);

    const tempUserMsg: ChatMessage = {
      id: -Date.now(),
      session_id: activeSessionId ?? 0,
      role: "user",
      content: text,
      intent: null,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    try {
      const res = await api.chat.ask(text, activeSessionId, activeCity);
      setActiveSessionId(res.session_id);
      if (res.location) {
        setActiveCity(res.location);
      }
      const enrichedAssistant: ChatMessage = {
        ...res.assistant_message,
        inline_weather: res.weather_data,
      };
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempUserMsg.id),
        res.user_message,
        enrichedAssistant,
      ]);
      await refreshSidebarData();
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempUserMsg.id));
      setChatError(
        err instanceof ApiError
          ? err.message
          : "Could not reach WeatherGPT. Check that the backend server is running."
      );
    } finally {
      setSending(false);
    }
  };

  const handleOpenDashboard = (city: string) => {
    setActiveCity(city);
    setActiveTab("dashboard");
    setSidebarOpen(false);
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-paper-alt border-r border-hairline">
      {/* Masthead */}
      <div className="h-14 px-5 flex items-center justify-between border-b border-hairline">
        <button
          type="button"
          onClick={handleNewChat}
          className="font-display text-xl font-medium tracking-tight text-ink cursor-pointer"
        >
          WeatherGPT
        </button>
        <button
          type="button"
          onClick={() => setSidebarOpen(false)}
          aria-label="Close navigation"
          className="lg:hidden w-9 h-9 flex items-center justify-center text-ink-secondary hover:text-ink cursor-pointer"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Primary Action & Sections */}
      <div className="p-4 space-y-5">
        <button
          type="button"
          onClick={handleNewChat}
          className="w-full h-11 px-3 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover text-white font-medium text-sm flex items-center justify-center gap-1.5 cursor-pointer"
        >
          <Plus className="w-4 h-4" />
          New question
        </button>

        <nav aria-label="Primary sections" className="space-y-1">
          {[
            { id: "chat" as ActiveTab, label: "Ask WeatherGPT" },
            { id: "dashboard" as ActiveTab, label: "Forecast & climate" },
            { id: "alerts" as ActiveTab, label: "Alerts & cities" },
          ].map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setActiveTab(item.id);
                  setSidebarOpen(false);
                }}
                className={`w-full h-10 px-3 rounded-[var(--radius-sm)] text-sm flex items-center justify-between cursor-pointer ${
                  active
                    ? "bg-paper border border-hairline text-ink font-medium"
                    : "text-ink-secondary hover:text-ink hover:bg-paper-hover/70"
                }`}
              >
                <span>{item.label}</span>
                {item.id === "alerts" && unreadAlerts.length > 0 && (
                  <span className="text-xs font-semibold text-severe tabular-nums">
                    {unreadAlerts.length}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Recent Conversations */}
      <div className="flex-1 overflow-y-auto px-4 pt-2 pb-4 border-t border-hairline">
        <p className="px-2 pt-3 pb-2 text-[11px] font-medium uppercase tracking-wider text-ink-muted">
          Recent chats
        </p>
        {sessions.length === 0 ? (
          <p className="px-2 text-xs text-ink-muted leading-relaxed">
            Past conversations will appear here once you ask a question.
          </p>
        ) : (
          <ul className="space-y-0.5">
            {sessions.map((s) => {
              const selected = activeSessionId === s.id && activeTab === "chat";
              return (
                <li
                  key={s.id}
                  className={`group flex items-center rounded-[var(--radius-sm)] ${
                    selected ? "bg-paper border border-hairline" : "hover:bg-paper-hover/70"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => handleSelectSession(s.id)}
                    className={`flex-1 text-left px-2.5 py-2.5 text-[13px] truncate cursor-pointer ${
                      selected ? "text-ink font-medium" : "text-ink-secondary hover:text-ink"
                    }`}
                  >
                    {s.title}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteSession(s.id)}
                    aria-label={`Delete conversation ${s.title}`}
                    className="opacity-0 group-hover:opacity-100 focus:opacity-100 w-8 h-8 mr-1 flex items-center justify-center text-ink-muted hover:text-severe cursor-pointer shrink-0"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Account Footer (click name to open Profile & Theme) */}
      <div className="px-4 py-3 border-t border-hairline flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => {
            setActiveTab("profile");
            setSidebarOpen(false);
          }}
          className={`flex-1 min-w-0 px-2.5 py-2 rounded-[var(--radius-sm)] text-left cursor-pointer group ${
            activeTab === "profile"
              ? "bg-paper border border-hairline"
              : "hover:bg-paper-hover/70"
          }`}
          title="Open profile and theme settings"
          aria-current={activeTab === "profile" ? "page" : undefined}
        >
          <p className="text-xs font-medium text-ink group-hover:text-accent-text truncate">
            {user?.full_name}
          </p>
          <p className="text-[11px] text-ink-muted truncate">{user?.email}</p>
        </button>
        <button
          type="button"
          onClick={logout}
          title="Sign out"
          aria-label="Sign out"
          className="w-9 h-9 rounded-[var(--radius-sm)] flex items-center justify-center text-ink-muted hover:text-severe hover:bg-paper-hover cursor-pointer shrink-0"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </div>
  );

  return (
    <div className="h-screen flex overflow-hidden bg-paper text-ink">
      {/* Desktop Rail */}
      <aside className="hidden lg:block w-[264px] shrink-0">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 max-w-[85vw] h-full">{sidebarContent}</div>
          <div
            className="flex-1 bg-ink/30"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0 min-h-0">
        {/* Quiet Hairline Header */}
        <header className="h-14 px-5 sm:px-8 border-b border-hairline bg-paper flex items-center justify-between gap-4 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
              className="lg:hidden w-10 h-10 -ml-2 flex items-center justify-center text-ink-secondary hover:text-ink cursor-pointer"
            >
              <Menu className="w-5 h-5" />
            </button>
            <span className="text-sm font-medium text-ink truncate">
              {activeTab === "chat"
                ? "Ask WeatherGPT"
                : activeTab === "dashboard"
                  ? "Forecast & climate"
                  : activeTab === "alerts"
                    ? "Alerts & cities"
                    : "Profile & appearance"}
            </span>
          </div>

          <div className="flex items-center gap-4 text-xs shrink-0">
            <button
              type="button"
              onClick={() => handleOpenDashboard(activeCity)}
              className="text-ink-secondary hover:text-ink border-b border-transparent hover:border-hairline-strong pb-0.5 cursor-pointer"
            >
              {activeCity}
            </button>
            {unreadAlerts.length > 0 && (
              <button
                type="button"
                onClick={() => setActiveTab("alerts")}
                className="text-severe font-medium hover:underline cursor-pointer tabular-nums"
              >
                {unreadAlerts.length} unread {unreadAlerts.length === 1 ? "alert" : "alerts"}
              </button>
            )}
          </div>
        </header>

        {/* Subtle Severe Alert Strip */}
        {urgentAlert && activeTab !== "alerts" && (
          <div className="px-5 sm:px-8 py-2.5 bg-severe-wash border-b border-severe/25 flex items-center justify-between gap-4 text-xs">
            <p className="text-severe truncate">
              <strong className="uppercase">{urgentAlert.severity}:</strong>{" "}
              {urgentAlert.city_name} — {urgentAlert.title}
            </p>
            <button
              type="button"
              onClick={() => setActiveTab("alerts")}
              className="text-severe font-semibold underline shrink-0 cursor-pointer"
            >
              Review alerts
            </button>
          </div>
        )}

        <main className="flex-1 min-h-0">
          {activeTab === "chat" && (
            <ChatView
              messages={messages}
              sending={sending}
              error={chatError}
              activeCity={activeCity}
              onSend={handleSendMessage}
              onOpenDashboard={handleOpenDashboard}
            />
          )}
          {activeTab === "dashboard" && (
            <DashboardView
              initialCity={activeCity}
              savedLocations={locations}
              onLocationSaved={refreshSidebarData}
              onCityChange={setActiveCity}
            />
          )}
          {activeTab === "alerts" && (
            <AlertsView
              alerts={alerts}
              locations={locations}
              onRefresh={refreshSidebarData}
              onOpenDashboard={handleOpenDashboard}
            />
          )}
          {activeTab === "profile" && <ProfileView />}
        </main>
      </div>
    </div>
  );
}

function AppShell() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen bg-paper flex items-center justify-center text-ink-secondary gap-2.5 text-sm">
        <Loader2 className="w-4 h-4 animate-spin text-accent" />
        Loading WeatherGPT…
      </div>
    );
  }
  return user ? <Workspace /> : <AuthPage />;
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </ThemeProvider>
  );
}
