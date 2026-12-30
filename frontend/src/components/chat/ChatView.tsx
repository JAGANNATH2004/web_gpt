import { useEffect, useRef, useState, type FormEvent } from "react";
import { ArrowUp, ArrowUpRight } from "lucide-react";
import type { ChatMessage } from "../../types";
import { FormattedMessage } from "../../utils/formatText";
import { InlineWeatherCard } from "./InlineWeatherCard";

const EXAMPLE_QUESTIONS = [
  "Is it going to rain in Tirupati this evening?",
  "Seven-day forecast for Chennai",
  "Any heatwave or storm risk in Hyderabad this week?",
  "How has rainfall changed in Bengaluru over the last 30 days?",
];

interface ChatViewProps {
  messages: ChatMessage[];
  sending: boolean;
  error: string | null;
  activeCity: string | null;
  onSend: (text: string) => Promise<void>;
  onOpenDashboard: (city: string) => void;
}

export function ChatView({
  messages,
  sending,
  error,
  activeCity,
  onSend,
  onOpenDashboard,
}: ChatViewProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;
    setInput("");
    await onSend(trimmed);
  };

  return (
    <div className="flex flex-col h-full min-h-0 bg-paper">
      <div className="flex-1 overflow-y-auto px-5 sm:px-8 lg:px-12 py-8">
        <div className="max-w-[740px] mx-auto">
          {messages.length === 0 && !sending && (
            <div className="pt-8 sm:pt-14 pb-6 space-y-10">
              <div className="space-y-3 max-w-xl">
                <h2 className="font-display text-4xl sm:text-[2.75rem] font-normal leading-[1.1] tracking-[-0.02em] text-ink">
                  What would you like to know about the weather?
                </h2>
                <p className="text-[15px] leading-relaxed text-ink-secondary">
                  Ask in plain language about current conditions, upcoming rain, multi-week
                  averages, or local advisories. Follow-up questions remember the city you named.
                </p>
              </div>

              {/* Ruled question list — asymmetric editorial rhythm, no boxy grid */}
              <div className="border-t border-hairline">
                {EXAMPLE_QUESTIONS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => onSend(prompt)}
                    className="w-full py-3.5 px-1 border-b border-hairline flex items-center justify-between gap-4 text-left text-[15px] text-ink-secondary hover:text-ink hover:bg-paper-alt/60 cursor-pointer group"
                  >
                    <span>{prompt}</span>
                    <ArrowUpRight className="w-4 h-4 text-ink-muted group-hover:text-accent shrink-0" />
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Conversation entries separated cleanly by whitespace & subtle rules */}
          <div className="space-y-8">
            {messages.map((msg) => {
              const isUser = msg.role === "user";
              if (isUser) {
                return (
                  <div key={msg.id} className="flex justify-end">
                    <div className="max-w-[85%] sm:max-w-[70%] px-4 py-3 rounded-[var(--radius-md)] bg-paper-alt border border-hairline text-[15px] leading-relaxed text-ink">
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    </div>
                  </div>
                );
              }

              return (
                <article key={msg.id} className="pl-0 sm:pl-4 sm:border-l border-hairline space-y-2">
                  <div className="flex items-center gap-2 text-xs text-ink-muted">
                    <span className="font-medium text-ink">WeatherGPT</span>
                    {msg.metadata?.location && <span>· {msg.metadata.location}</span>}
                    {msg.metadata?.ai_provider && (
                      <span>
                        ·{" "}
                        {msg.metadata.ai_provider === "gemini"
                          ? msg.metadata.model_used || "Gemini"
                          : "Direct summary"}
                      </span>
                    )}
                  </div>

                  <FormattedMessage content={msg.content} />

                  {msg.inline_weather && (
                    <InlineWeatherCard
                      data={msg.inline_weather}
                      onOpenDashboard={onOpenDashboard}
                    />
                  )}
                </article>
              );
            })}

            {sending && (
              <div className="pl-0 sm:pl-4 sm:border-l border-hairline space-y-2.5 max-w-md">
                <div className="text-xs text-ink-muted">Checking readings and drafting reply…</div>
                <div className="h-3.5 w-4/5 skeleton-block" />
                <div className="h-3.5 w-3/5 skeleton-block" />
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="px-4 py-3 bg-severe-wash border-l-2 border-severe text-severe text-sm leading-snug"
              >
                {error}
              </div>
            )}
          </div>

          <div ref={endRef} />
        </div>
      </div>

      {/* Bottom Composer */}
      <div className="border-t border-hairline bg-paper px-5 sm:px-8 lg:px-12 py-4">
        <form onSubmit={handleSubmit} className="max-w-[740px] mx-auto">
          <div className="flex items-center gap-2 min-h-[52px] pl-4 pr-2 py-1.5 rounded-[var(--radius-md)] bg-paper-elevated border border-hairline-strong focus-within:border-ink">
            <label htmlFor="chat-composer" className="sr-only">
              Ask a weather question
            </label>
            <input
              id="chat-composer"
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                activeCity
                  ? `Ask about ${activeCity} or another city…`
                  : "Ask about rain, temperature, alerts, or trends…"
              }
              className="flex-1 bg-transparent text-[15px] text-ink placeholder:text-ink-muted/80 focus:outline-none min-w-0"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send question"
              className="w-10 h-10 rounded-[var(--radius-sm)] bg-accent hover:bg-accent-hover disabled:bg-paper-hover disabled:text-ink-muted text-white flex items-center justify-center cursor-pointer shrink-0"
            >
              <ArrowUp className="w-4 h-4" strokeWidth={2} />
            </button>
          </div>
          <p className="mt-2 text-[11px] text-ink-muted">
            Readings are pulled live from Open-Meteo and checked against WeatherAPI advisories.
          </p>
        </form>
      </div>
    </div>
  );
}
