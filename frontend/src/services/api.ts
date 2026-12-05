import axios from 'axios';
import {
  TwinState,
  HistoricalReading,
  OperatingMode,
  AlertItem,
  PredictionsPayload,
  AnomalyItem,
  CommandHistoryItem,
  SimulationScenarioResponse,
} from '../types/greenhouse';

const API_BASE = '/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 5000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const greenhouseApi = {
  // Fetch current Digital Twin state
  async getTwinState(): Promise<TwinState> {
    const response = await apiClient.get<TwinState>('/greenhouse/state');
    return response.data;
  },

  // Fetch historical time series
  async getHistory(timeRange: string = '24h'): Promise<HistoricalReading[]> {
    const response = await apiClient.get<HistoricalReading[]>('/greenhouse/history', {
      params: { range: timeRange },
    });
    return response.data;
  },

  // Dispatch manual actuator command
  async sendControlCommand(targetAngle: number): Promise<{ command_id: string; status: string }> {
    const response = await apiClient.post('/greenhouse/control', { target_angle: targetAngle });
    return response.data;
  },

  // Command lifecycle history
  async getCommandHistory(limit: number = 25): Promise<CommandHistoryItem[]> {
    const response = await apiClient.get<CommandHistoryItem[]>('/greenhouse/commands', {
      params: { limit },
    });
    return response.data;
  },

  // Switch operating mode
  async setMode(mode: OperatingMode): Promise<{ mode: OperatingMode; status: string }> {
    const response = await apiClient.post('/greenhouse/mode', { mode });
    return response.data;
  },

  // Alerts
  async getAlerts(): Promise<AlertItem[]> {
    const response = await apiClient.get<AlertItem[]>('/greenhouse/alerts');
    return response.data;
  },

  async acknowledgeAlert(alertId: string): Promise<void> {
    await apiClient.post(`/greenhouse/alerts/${alertId}/acknowledge`);
  },

  // AI Inference & Forecasts
  async getPredictions(): Promise<PredictionsPayload> {
    const response = await apiClient.get<PredictionsPayload>('/ai/predictions');
    return response.data;
  },

  async getAnomalies(): Promise<AnomalyItem[]> {
    const response = await apiClient.get<AnomalyItem[]>('/ai/anomalies');
    return response.data;
  },

  // Simulation Scenario Injection
  async injectSimulationScenario(scenario: {
    temperature_override?: number;
    humidity_override?: number;
    solar_radiation_factor?: number;
  }): Promise<SimulationScenarioResponse> {
    const response = await apiClient.post<SimulationScenarioResponse>('/simulation/scenario', scenario);
    return response.data;
  },
};
