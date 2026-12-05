import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';
import { TwinState, OperatingMode } from '../types/greenhouse';
import { greenhouseApi } from '../services/api';

export type StreamMode = 'SSE' | 'POLLING' | 'DISCONNECTED';

const DEFAULT_STATE: TwinState = {
  greenhouse_id: 'GH_001',
  temperature: 28.5,
  air_humidity: 64.2,
  soil_moisture: 55.0,
  light_intensity: 850.0,
  ventilation: {
    requested_angle: 0,
    confirmed_angle: 0,
    status: 'IDLE',
  },
  mode: 'AUTOMATIC',
  connection_status: 'OFFLINE',
  last_sync: new Date().toISOString(),
  active_alerts: [],
  predictions: null,
};

interface TwinContextType {
  state: TwinState;
  isBackendConnected: boolean;
  streamMode: StreamMode;
  secondsSinceLastSync: number;
  isLoading: boolean;
  error: string | null;
  clearError: () => void;
  setMode: (mode: OperatingMode) => Promise<void>;
  sendControlCommand: (angle: number) => Promise<void>;
  acknowledgeAlert: (alertId: string) => Promise<void>;
  refresh: () => Promise<void>;
}

const TwinContext = createContext<TwinContextType | undefined>(undefined);

function extractErrorMessage(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: string } | undefined)?.detail;
    return detail || err.message || fallback;
  }
  return err instanceof Error ? err.message : fallback;
}

export const TwinProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState<TwinState>(DEFAULT_STATE);
  const [isBackendConnected, setIsBackendConnected] = useState<boolean>(false);
  const [streamMode, setStreamMode] = useState<StreamMode>('DISCONNECTED');
  const [secondsSinceLastSync, setSecondsSinceLastSync] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const eventSourceRef = useRef<EventSource | null>(null);
  const sseConnectedRef = useRef<boolean>(false);

  const syncState = useCallback(async () => {
    try {
      const data = await greenhouseApi.getTwinState();
      setState(data);
      setIsBackendConnected(true);
      if (!sseConnectedRef.current) {
        setStreamMode('POLLING');
      }
      setError(null);
    } catch {
      setIsBackendConnected(false);
      setStreamMode('DISCONNECTED');
      setState((prev) => ({
        ...prev,
        connection_status: 'OFFLINE',
      }));
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Primary SSE stream with automatic polling fallback when EventSource drops or is unavailable
  useEffect(() => {
    syncState();

    const connectSSE = () => {
      if (typeof EventSource === 'undefined') {
        setStreamMode('POLLING');
        return;
      }

      const es = new EventSource('/api/v1/greenhouse/stream');
      eventSourceRef.current = es;

      es.addEventListener('twin_state', (event: MessageEvent<string>) => {
        try {
          const parsed = JSON.parse(event.data) as TwinState;
          sseConnectedRef.current = true;
          setState(parsed);
          setIsBackendConnected(true);
          setStreamMode('SSE');
          setIsLoading(false);
          setError(null);
        } catch {
          // Ignore malformed SSE frame
        }
      });

      es.onerror = () => {
        sseConnectedRef.current = false;
        setIsBackendConnected(false);
        setStreamMode('DISCONNECTED');
        setState((prev) => ({
          ...prev,
          connection_status: 'OFFLINE',
        }));
      };
    };

    connectSSE();

    const pollInterval = setInterval(() => {
      if (!sseConnectedRef.current) {
        syncState();
      }
    }, 3000);

    return () => {
      clearInterval(pollInterval);
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
        eventSourceRef.current = null;
      }
      sseConnectedRef.current = false;
    };
  }, [syncState]);

  useEffect(() => {
    const timer = setInterval(() => {
      if (state.last_sync) {
        const diff = Math.floor((Date.now() - new Date(state.last_sync).getTime()) / 1000);
        setSecondsSinceLastSync(Math.max(0, diff));
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [state.last_sync]);

  const handleSetMode = async (newMode: OperatingMode) => {
    try {
      setError(null);
      await greenhouseApi.setMode(newMode);
      setState((prev) => ({ ...prev, mode: newMode }));
    } catch (err: unknown) {
      setError(extractErrorMessage(err, 'Failed to switch operating mode'));
    }
  };

  const handleSendControl = async (angle: number) => {
    try {
      setError(null);
      await greenhouseApi.sendControlCommand(angle);
      await syncState();
    } catch (err: unknown) {
      setError(extractErrorMessage(err, 'Command dispatch failed'));
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      setError(null);
      await greenhouseApi.acknowledgeAlert(alertId);
      setState((prev) => ({
        ...prev,
        active_alerts: prev.active_alerts.filter((a) => a.alert_id !== alertId),
      }));
    } catch (err: unknown) {
      setError(extractErrorMessage(err, 'Failed to acknowledge alert'));
    }
  };

  return (
    <TwinContext.Provider
      value={{
        state,
        isBackendConnected,
        streamMode,
        secondsSinceLastSync,
        isLoading,
        error,
        clearError: () => setError(null),
        setMode: handleSetMode,
        sendControlCommand: handleSendControl,
        acknowledgeAlert: handleAcknowledgeAlert,
        refresh: syncState,
      }}
    >
      {children}
    </TwinContext.Provider>
  );
};

export const useTwin = () => {
  const context = useContext(TwinContext);
  if (!context) {
    throw new Error('useTwin must be used within a TwinProvider');
  }
  return context;
};
