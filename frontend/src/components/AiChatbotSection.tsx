import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import type { AiMessage, ApprovedGeminiModel, CropId } from "../types/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

interface ModelOption {
  id: ApprovedGeminiModel;
  displayName: string;
  badge: string;
  description: string;
}

const GEMINI_MODEL_OPTIONS: ModelOption[] = [
  {
    id: "gemini-3.8-flash",
    displayName: "Gemini 3.8 Flash",
    badge: "Advanced",
    description:
      "Detailed reasoning & complex analysis: multi-sensor reasoning, historical trends, comparing diseases, and water balance.",
  },
  {
    id: "gemini-3.5-flash-lite",
    displayName: "Gemini 3.5 Flash-Lite",
    badge: "Fast & Efficient",
    description:
      "Everyday questions & simpler tasks: individual sensor readings, weather summaries, single disease checks, and routine chat.",
  },
];

interface AiChatbotSectionProps {
  cropId: string;
  growthStage: string;
  locationName?: string;
  fieldId?: string;
}

export function AiChatbotSection({
  cropId,
  growthStage,
  locationName = "Default Field",
  fieldId = "default",
}: AiChatbotSectionProps) {
  const queryClient = useQueryClient();
  const [selectedConvId, setSelectedConvId] = useState<number | null>(null);
  const [selectedModel, setSelectedModel] = useState<ApprovedGeminiModel | "">("");
  const [modelSelectionError, setModelSelectionError] = useState<string | null>(null);
  const [lastQuotaAlert, setLastQuotaAlert] = useState<{ model: string; message: string } | null>(null);
  const [inputText, setInputText] = useState("");
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [expandedTransparencyIds, setExpandedTransparencyIds] = useState<Record<number, boolean>>({});
  const [pendingUserEcho, setPendingUserEcho] = useState<string | null>(null);

  const suggestedPrompts = useMemo(() => {
    const cropLabel = cropId.charAt(0).toUpperCase() + cropId.slice(1);
    return [
      `How has my ${cropId} crop's temperature changed over the last seven days?`,
      `What is the current environmental suitability of ${cropLabel} diseases?`,
      `Compare today's sensor readings with yesterday's readings.`,
      `Explain my current ET0 and ETc values for the ${growthStage.replace(/_/g, " ")} stage.`,
      `What possible risks should I monitor over the next 72 hours?`,
      `What is the relationship between recent rainfall and my estimated water balance?`,
      `Explain the current alerts and recommendations.`,
    ];
  }, [cropId, growthStage]);

  const { data: aiStatus } = useQuery({
    queryKey: ["ai", "status"],
    queryFn: ({ signal }) => api.getAiStatus(signal),
    staleTime: 60_000,
  });

  const {
    data: conversations = [],
    isLoading: convsLoading,
    isError: convsError,
  } = useQuery({
    queryKey: ["ai", "conversations"],
    queryFn: ({ signal }) => api.listAiConversations(30, signal),
  });

  useEffect(() => {
    const firstConv = conversations[0];
    if (selectedConvId === null && firstConv) {
      setSelectedConvId(firstConv.id);
    }
  }, [conversations, selectedConvId]);

  const {
    data: convDetail,
    isLoading: detailLoading,
    isError: detailError,
  } = useQuery({
    queryKey: ["ai", "conversation", selectedConvId],
    queryFn: ({ signal }) => api.getAiConversation(selectedConvId as number, signal),
    enabled: selectedConvId !== null,
  });

  const createConvMutation = useMutation({
    mutationFn: () =>
      api.createAiConversation({
        crop_id: cropId as CropId,
        growth_stage: growthStage,
        field_id: fieldId,
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["ai", "conversations"] });
      setSelectedConvId(created.id);
    },
  });

  const deleteConvMutation = useMutation({
    mutationFn: (id: number) => api.deleteAiConversation(id),
    onSuccess: (_data, deletedId) => {
      queryClient.invalidateQueries({ queryKey: ["ai", "conversations"] });
      if (selectedConvId === deletedId) {
        setSelectedConvId(null);
      }
    },
  });

  const sendMessageMutation = useMutation({
    mutationFn: async ({
      promptText,
      model,
    }: {
      promptText: string;
      model: ApprovedGeminiModel;
    }) => {
      let targetConvId = selectedConvId;
      if (targetConvId === null) {
        const created = await api.createAiConversation({
          crop_id: cropId as CropId,
          growth_stage: growthStage,
          field_id: fieldId,
        });
        targetConvId = created.id;
        setSelectedConvId(targetConvId);
      }
      return api.sendAiChatMessage(targetConvId, {
        message: promptText,
        model,
        crop_id: cropId as CropId,
        growth_stage: growthStage,
        from_date: fromDate ? new Date(`${fromDate}T00:00:00Z`).toISOString() : undefined,
        to_date: toDate ? new Date(`${toDate}T23:59:59Z`).toISOString() : undefined,
      });
    },
    onMutate: ({ promptText }) => {
      setPendingUserEcho(promptText);
      setModelSelectionError(null);
      setLastQuotaAlert(null);
    },
    onSuccess: (turn) => {
      setPendingUserEcho(null);
      setInputText("");
      setSelectedConvId(turn.conversation.id);
      const trans = turn.assistant_message.transparency;
      if (trans?.error_code === "quota_exceeded") {
        setLastQuotaAlert({
          model: trans.model,
          message:
            trans.error ||
            `Selected model (${trans.model}) is temporarily unavailable because of its usage limit.`,
        });
      }
      queryClient.invalidateQueries({ queryKey: ["ai", "status"] });
      queryClient.invalidateQueries({ queryKey: ["ai", "conversations"] });
      queryClient.invalidateQueries({ queryKey: ["ai", "conversation", turn.conversation.id] });
    },
    onError: () => {
      setPendingUserEcho(null);
    },
  });

  const handleSelectModel = (modelId: ApprovedGeminiModel) => {
    setSelectedModel(modelId);
    setModelSelectionError(null);
    setLastQuotaAlert(null);
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || sendMessageMutation.isPending) return;
    if (!selectedModel) {
      setModelSelectionError(
        "Please manually select a Gemini model (Gemini 3.8 Flash or Gemini 3.5 Flash-Lite) before sending a message.",
      );
      return;
    }
    sendMessageMutation.mutate({ promptText: trimmed, model: selectedModel });
  };

  const handleSuggestedClick = (promptText: string) => {
    if (sendMessageMutation.isPending) return;
    setInputText(promptText);
    if (!selectedModel) {
      setModelSelectionError(
        "Please manually select a Gemini model (Gemini 3.8 Flash or Gemini 3.5 Flash-Lite) before sending this query.",
      );
      return;
    }
    sendMessageMutation.mutate({ promptText, model: selectedModel });
  };

  const toggleTransparency = (msgId: number) => {
    setExpandedTransparencyIds((prev) => ({ ...prev, [msgId]: !prev[msgId] }));
  };

  const messages: AiMessage[] = convDetail?.messages ?? [];

  return (
    <Card
      title="AgroPredict AI Advisor & Historical Analytics Chat"
      subtitle="Grounded in live ESP32 sensors, historical SQL telemetry, Open-Meteo forecasts, 16 disease profiles, and FAO-56 water balance."
      action={
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`px-2.5 py-1 rounded-xs font-mono text-mono-sm ${
              aiStatus?.available
                ? "bg-success-container text-on-success-container"
                : "bg-warning-container text-on-warning-container"
            }`}
          >
            {aiStatus?.available
              ? `Provider: ${aiStatus.provider} / ${aiStatus.model}`
              : "AI Offline (DB Evidence Mode)"}
          </span>
          <Button
            type="button"
            variant="primary"
            onClick={() => createConvMutation.mutate()}
            disabled={createConvMutation.isPending}
          >
            <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
              add_comment
            </span>
            <span>+ New Conversation</span>
          </Button>
        </div>
      }
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
        {/* Conversation History Sidebar */}
        <aside className="lg:col-span-4 xl:col-span-3 rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3 flex flex-col gap-3 max-h-[680px]">
          <div className="flex items-center justify-between border-b border-light-border dark:border-dark-border pb-2">
            <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
              Conversations ({conversations.length})
            </span>
          </div>

          {convsLoading && (
            <div className="font-mono text-mono-sm text-light-text-secondary py-4 text-center">
              Loading history...
            </div>
          )}

          {convsError && (
            <div className="font-mono text-mono-sm text-critical py-2">
              Unable to load saved conversations.
            </div>
          )}

          {!convsLoading && !convsError && conversations.length === 0 && (
            <div className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary py-3 leading-relaxed">
              No saved conversations yet. Click <strong>+ New Conversation</strong> or choose a suggested query to start.
            </div>
          )}

          <div className="space-y-1.5 overflow-y-auto pr-1 flex-1">
            {conversations.map((conv) => {
              const isActive = conv.id === selectedConvId;
              return (
                <div
                  key={conv.id}
                  className={`rounded border p-2.5 transition-colors ${
                    isActive
                      ? "bg-light-primary-container dark:bg-dark-primary-container border-light-primary dark:border-dark-primary text-light-on-primary-container dark:text-dark-on-primary-container"
                      : "bg-light-surface dark:bg-dark-surface border-light-border dark:border-dark-border hover:bg-light-surface-subtle dark:hover:bg-dark-surface-subtle"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => setSelectedConvId(conv.id)}
                      className="text-left flex-1 min-w-0 cursor-pointer"
                    >
                      <div className="font-label text-label-md truncate">{conv.title}</div>
                      <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 capitalize">
                        {conv.crop_id} · {conv.growth_stage.replace(/_/g, " ")}
                      </div>
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteConvMutation.mutate(conv.id)}
                      title="Delete conversation"
                      aria-label={`Delete ${conv.title}`}
                      className="text-light-text-secondary hover:text-critical p-1 rounded cursor-pointer"
                    >
                      <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                        delete
                      </span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {aiStatus?.quota_disclaimer && (
            <div className="mt-auto p-3 rounded bg-light-surface dark:bg-dark-surface border border-light-border dark:border-dark-border space-y-1">
              <div className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                Usage Tracking Notice
              </div>
              <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                {aiStatus.quota_disclaimer}
              </p>
            </div>
          )}
        </aside>

        {/* Main Chat Surface */}
        <div className="lg:col-span-8 xl:col-span-9 flex flex-col rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface overflow-hidden min-h-[620px] max-h-[820px]">
          {/* Context & Date-Range Header */}
          <div className="flex flex-wrap items-center justify-between gap-2 bg-light-surface-section dark:bg-dark-surface-section border-b border-light-border dark:border-dark-border px-4 py-2.5">
            <div className="flex flex-wrap items-center gap-2 font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface">
              <span>
                Farm: <strong>{locationName}</strong>
              </span>
              <span>·</span>
              <span className="capitalize">
                Crop: <strong>{cropId}</strong> ({growthStage.replace(/_/g, " ")})
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
              <label htmlFor="ai-chat-from" className="uppercase">
                Range:
              </label>
              <input
                id="ai-chat-from"
                type="date"
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                aria-label="Analysis start date"
                className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-2 py-1 text-mono-sm text-light-on-surface dark:text-dark-on-surface"
              />
              <span>to</span>
              <input
                id="ai-chat-to"
                type="date"
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                aria-label="Analysis end date"
                className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-2 py-1 text-mono-sm text-light-on-surface dark:text-dark-on-surface"
              />
              {(fromDate || toDate) && (
                <button
                  type="button"
                  onClick={() => {
                    setFromDate("");
                    setToDate("");
                  }}
                  className="text-light-primary dark:text-dark-primary underline cursor-pointer"
                >
                  Clear
                </button>
              )}
            </div>
          </div>

          {/* Suggested Queries */}
          <div className="border-b border-light-border dark:border-dark-border bg-light-background dark:bg-dark-background px-4 py-2.5">
            <div className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-1.5">
              Suggested Agricultural Queries
            </div>
            <div className="flex flex-wrap gap-1.5">
              {suggestedPrompts.map((promptText, idx) => (
                <button
                  key={idx}
                  type="button"
                  disabled={sendMessageMutation.isPending}
                  onClick={() => handleSuggestedClick(promptText)}
                  className="text-left font-body text-body-sm px-3 py-1 rounded-full border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface text-light-primary dark:text-dark-primary hover:bg-light-primary-container/50 transition-colors cursor-pointer disabled:opacity-50"
                >
                  {promptText}
                </button>
              ))}
            </div>
          </div>

          {/* Messages Stream */}
          <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-light-background/60 dark:bg-dark-background/60">
            {detailLoading && (
              <div className="font-mono text-mono-sm text-light-text-secondary py-6 text-center">
                Loading conversation messages...
              </div>
            )}

            {detailError && (
              <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm">
                Failed to load conversation history.
              </div>
            )}

            {!detailLoading && messages.length === 0 && !pendingUserEcho && (
              <div className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary py-8 text-center max-w-lg mx-auto space-y-2">
                <p className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                  Ask questions grounded in live sensors, historical SQL telemetry, forecasts, disease rules, and irrigation calculations.
                </p>
                <p className="font-body text-body-sm">
                  Switch manually between Gemini 3.8 Flash and Gemini 3.5 Flash-Lite at any time without losing conversation history.
                </p>
              </div>
            )}

            {messages.map((msg) => {
              const isUser = msg.role === "user";
              const trans = msg.transparency;
              const isExpanded = !!expandedTransparencyIds[msg.id];
              return (
                <div
                  key={msg.id}
                  className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
                >
                  <div
                    className={`max-w-[90%] rounded-lg px-4 py-3 text-body-md leading-relaxed border ${
                      isUser
                        ? "bg-light-primary text-light-on-primary border-transparent"
                        : trans && !trans.ai_available
                          ? "bg-warning-container/60 text-light-on-surface dark:bg-warning/15 dark:text-dark-on-surface border-warning/40"
                          : "bg-light-surface-section dark:bg-dark-surface-section text-light-on-surface dark:text-dark-on-surface border-light-border dark:border-dark-border"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-4 mb-1.5 font-mono text-mono-sm opacity-85">
                      <span className="font-semibold">
                        {isUser
                          ? "You"
                          : trans?.ai_available
                            ? `AgroPredict AI • ${trans.model_display_name || trans.model}`
                            : trans?.error_code === "quota_exceeded"
                              ? `Quota Limit Reached • ${trans.model}`
                              : `Platform Evidence Fallback${trans?.model ? ` (${trans.model})` : ""}`}
                      </span>
                      <span className="tabular-nums">
                        {new Date(msg.created_at).toLocaleTimeString()}
                      </span>
                    </div>

                    <div className="whitespace-pre-wrap text-pretty">{msg.content}</div>

                    {!isUser && trans && (
                      <div className="mt-2.5 pt-2 border-t border-light-border dark:border-dark-border">
                        <button
                          type="button"
                          onClick={() => toggleTransparency(msg.id)}
                          className="font-label text-label-sm text-light-primary dark:text-dark-primary hover:underline cursor-pointer"
                        >
                          {isExpanded
                            ? "Hide Data Sources & Transparency"
                            : "View Data Sources & Transparency"}
                        </button>

                        {isExpanded && (
                          <div className="mt-2 rounded bg-light-surface dark:bg-dark-surface p-2.5 font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface space-y-1 border border-light-border dark:border-dark-border">
                            <div>
                              <strong>Time Period:</strong> {trans.time_period || "Current"}
                            </div>
                            <div>
                              <strong>Sources Used:</strong>{" "}
                              {trans.sources_used.join("; ") || "None"}
                            </div>
                            <div>
                              <strong>Classifications:</strong>{" "}
                              {trans.data_classifications.join(", ")}
                            </div>
                            {trans.assumptions_and_missing.length > 0 && (
                              <div className="text-warning">
                                <strong>Assumptions / Gaps:</strong>{" "}
                                {trans.assumptions_and_missing.join(" • ")}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}

            {pendingUserEcho && (
              <div className="flex flex-col items-end">
                <div className="max-w-[90%] rounded-lg px-4 py-3 text-body-md bg-light-primary text-light-on-primary">
                  <div className="font-mono text-mono-sm uppercase font-semibold opacity-85 mb-1">
                    You
                  </div>
                  <div className="whitespace-pre-wrap">{pendingUserEcho}</div>
                </div>
              </div>
            )}

            {sendMessageMutation.isPending && (
              <div className="flex items-start">
                <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-4 py-2.5 font-mono text-mono-sm text-light-primary dark:text-dark-primary">
                  Querying telemetry history &amp; generating grounded answer...
                </div>
              </div>
            )}

            {sendMessageMutation.isError && (
              <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm">
                <strong>Message Error:</strong>{" "}
                {sendMessageMutation.error instanceof Error
                  ? sendMessageMutation.error.message
                  : "Failed to process chat message."}
              </div>
            )}
          </div>

          {/* Manual Two-Model Selector & Input Composer */}
          <div className="border-t border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                Manual Gemini Model Selection (No Automatic Switching)
              </div>
              <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                Active Model:{" "}
                <strong
                  className={
                    selectedModel ? "text-light-primary dark:text-dark-primary" : "text-warning"
                  }
                >
                  {selectedModel
                    ? `${GEMINI_MODEL_OPTIONS.find((m) => m.id === selectedModel)?.displayName} (${selectedModel})`
                    : "None selected — choose below"}
                </strong>
              </div>
            </div>

            <div
              className="grid grid-cols-1 sm:grid-cols-2 gap-2"
              role="radiogroup"
              aria-label="Select Gemini Model"
            >
              {GEMINI_MODEL_OPTIONS.map((opt) => {
                const isSelected = selectedModel === opt.id;
                const usageInfo = aiStatus?.approved_models?.find((m) => m.id === opt.id);
                return (
                  <button
                    key={opt.id}
                    type="button"
                    role="radio"
                    aria-checked={isSelected}
                    onClick={() => handleSelectModel(opt.id)}
                    disabled={sendMessageMutation.isPending}
                    className={`text-left rounded-lg border p-3 transition-colors cursor-pointer ${
                      isSelected
                        ? "border-light-primary dark:border-dark-primary bg-light-primary-container dark:bg-dark-primary-container"
                        : "border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface hover:bg-light-surface-subtle"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface">
                        {opt.displayName}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-xs font-mono text-mono-sm ${
                          opt.id === "gemini-3.8-flash"
                            ? "bg-warning-container text-on-warning-container"
                            : "bg-success-container text-on-success-container"
                        }`}
                      >
                        {opt.badge}
                      </span>
                    </div>
                    <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-1">
                      {opt.description}
                    </p>
                    <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                      <span>ID: {opt.id}</span>
                      {usageInfo && (
                        <span>
                          App-tracked today: <strong>{usageInfo.usage_today}</strong>
                          {usageInfo.quota_errors_today > 0
                            ? ` (${usageInfo.quota_errors_today} limit hit)`
                            : ""}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>

            {modelSelectionError && (
              <div
                role="alert"
                className="rounded border border-warning/40 bg-warning-container text-on-warning-container px-3 py-2 text-body-sm"
              >
                {modelSelectionError}
              </div>
            )}

            {lastQuotaAlert && (
              <div
                role="alert"
                className="rounded border border-critical/40 bg-critical-container text-on-critical-container px-3 py-2 text-body-sm"
              >
                <strong>Quota Limit Reached ({lastQuotaAlert.model}):</strong>{" "}
                {lastQuotaAlert.message} Your selected model remains unchanged; you may manually select the other model above if needed.
              </div>
            )}

            <form onSubmit={handleSubmit} className="flex gap-2 items-center pt-1">
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={
                  selectedModel
                    ? `Ask ${GEMINI_MODEL_OPTIONS.find((m) => m.id === selectedModel)?.displayName} about ${cropId} sensors, history, diseases, or irrigation...`
                    : `Select a Gemini model above, then ask about ${cropId}...`
                }
                aria-label="Ask agricultural AI assistant"
                disabled={sendMessageMutation.isPending}
                className="flex-1 rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-3.5 py-2.5 text-body-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
              />
              <Button
                type="submit"
                variant="primary"
                disabled={sendMessageMutation.isPending || !inputText.trim()}
                className="py-2.5 px-4"
              >
                <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                  send
                </span>
                <span>{sendMessageMutation.isPending ? "Sending..." : "Ask AI"}</span>
              </Button>
            </form>
          </div>
        </div>
      </div>
    </Card>
  );
}
