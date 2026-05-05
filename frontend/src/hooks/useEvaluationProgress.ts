/**
 * useEvaluationProgress — WebSocket hook with reconnection and cache invalidation.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "../store/auth";

interface ProgressPayload {
  decisions_done: number;
  decisions_total: number;
  current_bidder: string;
  current_criterion?: string;
  fraud_alerts_count: number;
  progress_pct: number;
}

interface CompletePayload {
  tender_id: string;
  decisions_created: number;
  eligible_count: number;
  not_eligible_count: number;
  review_count: number;
  report_url?: string;
}

interface AlertPayload {
  doc_id: string;
  fraud_score: number;
  risk_level: string;
}

interface EvalProgress {
  progress: ProgressPayload | null;
  isComplete: boolean;
  isFailed: boolean;
  fraudAlerts: AlertPayload[];
  reportUrl: string | null;
  reconnecting: boolean;
}

export function useEvaluationProgress(tenderId: string): EvalProgress {
  const [progress, setProgress] = useState<ProgressPayload | null>(null);
  const [isComplete, setIsComplete] = useState(false);
  const [isFailed, setIsFailed] = useState(false);
  const [fraudAlerts, setFraudAlerts] = useState<AlertPayload[]>([]);
  const [reportUrl, setReportUrl] = useState<string | null>(null);
  const [reconnecting, setReconnecting] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const retriesRef = useRef(0);
  const maxRetries = 10;
  const queryClient = useQueryClient();
  const { token } = useAuthStore();

  const connect = useCallback(() => {
    if (!tenderId || isComplete) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = token
      ? `${protocol}//${window.location.host}/ws/tenders/${tenderId}/progress?token=${token}`
      : `${protocol}//${window.location.host}/ws/tenders/${tenderId}/progress`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      retriesRef.current = 0;
      setReconnecting(false);
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);

        switch (msg.type) {
          case "progress":
            setProgress(msg.payload as ProgressPayload);
            break;
          case "complete": {
            const cp = msg.payload as CompletePayload;
            setIsComplete(true);
            if (cp.report_url) setReportUrl(cp.report_url);
            queryClient.invalidateQueries({ queryKey: ["tender-detail", tenderId] });
            queryClient.invalidateQueries({ queryKey: ["review-queue"] });
            break;
          }
          case "error":
            setIsFailed(true);
            break;
          case "alert":
            setFraudAlerts((prev) => [...prev, msg.payload as AlertPayload]);
            break;
          case "ping":
            // Heartbeat acknowledged
            break;
        }
      } catch {
        // Skip malformed messages
      }
    };

    ws.onclose = () => {
      if (!isComplete && retriesRef.current < maxRetries) {
        setReconnecting(true);
        const delay = Math.min(1000 * 2 ** retriesRef.current, 30000);
        retriesRef.current += 1;
        setTimeout(connect, delay);
      }
    };

    ws.onerror = () => {
      ws.close();
    };
  }, [tenderId, token, isComplete, queryClient]);

  // Handle visibility change
  useEffect(() => {
    const handler = () => {
      if (document.visibilityState === "visible" && !wsRef.current && !isComplete) {
        connect();
      }
    };
    document.addEventListener("visibilitychange", handler);
    return () => document.removeEventListener("visibilitychange", handler);
  }, [connect, isComplete]);

  // Connect on mount
  useEffect(() => {
    connect();
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [connect]);

  return { progress, isComplete, isFailed, fraudAlerts, reportUrl, reconnecting };
}

export default useEvaluationProgress;
