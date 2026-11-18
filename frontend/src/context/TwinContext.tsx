import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import {
  TwinState,
  OperatingMode,
} from '../types/greenhouse';
import { greenhouseApi } from '../services/api';

// Initial realistic baseline state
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
  connection_status: 'ONLINE',
  last_sync: new Date().toISOString(),
  active_alerts: [],
  predictions: {
    temperature_plus_15m: 29.8,
    temperature_plus_30m: 31.4,
    humidity_plus_15m: 62.0,
    humidity_plus_30m: 59.5,
    model_version: 'rf_microclimate_v1.2.0',
    trained_on: 'synthetic',
    sample_count: 8640,
    is_synthetic: true,
    generated_at: new Date().toISOString(),
  },
};

interface TwinContextType {
  state: TwinState;
  isBackendConnected: boolean;
  secondsSinceLastSync: number;
  isLoading: boolean;
  error: string | null;
  setMode: (mode: OperatingMode) => Promise<void>;
  sendControlCommand: (angle: number) => Promise<void>;
  acknowledgeAlert: (alertId: string) => Promise<void>;
  refresh: () => Promise<void>;
}

const TwinContext = createContext<TwinContextType | undefined>(undefined);

export const TwinProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState<TwinState>(DEFAULT_STATE);
  const [isBackendConnected, setIsBackendConnected] = useState<boolean>(false);
  const [secondsSinceLastSync, setSecondsSinceLastSync] = useState<number>(0);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Synchronization routine
  const syncState = useCallback(async () => {
    try {
      const data = await greenhouseApi.getTwinState();
      setState(data);
      setIsBackendConnected(true);
      setError(null);
    } catch {
      // Backend not reached or offline
      setIsBackendConnected(false);
      setState((prev) => ({
        ...prev,
        connection_status: 'OFFLINE',
      }));
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Polling timer (3 seconds)
  useEffect(() => {
    syncState();
    const pollInterval = setInterval(syncState, 3000);
    return () => clearInterval(pollInterval);
  }, [syncState]);

  // Update seconds counter since last successful timestamp
  useEffect(() => {
    const timer = setInterval(() => {
      if (state.last_sync) {
        const diff = Math.floor((Date.now() - new Date(state.last_sync).getTime()) / 1000);
        setSecondsSinceLastSync(Math.max(0, diff));
      }
    }, 1000);
    return () => clearInterval(timer);
  }, [state.last_sync]);

  // Actions
  const handleSetMode = async (newMode: OperatingMode) => {
    try {
      if (isBackendConnected) {
        await greenhouseApi.setMode(newMode);
      }
      setState((prev) => ({ ...prev, mode: newMode }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to switch mode');
    }
  };

  const handleSendControl = async (angle: number) => {
    try {
      if (isBackendConnected) {
        await greenhouseApi.sendControlCommand(angle);
      }
      setState((prev) => ({
        ...prev,
        ventilation: {
          requested_angle: angle,
          confirmed_angle: prev.ventilation.confirmed_angle,
          status: 'PENDING',
        },
      }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Command dispatch failed');
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      if (isBackendConnected) {
        await greenhouseApi.acknowledgeAlert(alertId);
      }
      setState((prev) => ({
        ...prev,
        active_alerts: prev.active_alerts.filter((a) => a.alert_id !== alertId),
      }));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to acknowledge alert');
    }
  };

  return (
    <TwinContext.Provider
      value={{
        state,
        isBackendConnected,
        secondsSinceLastSync,
        isLoading,
        error,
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
