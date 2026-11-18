/**
 * TypeScript Data Contracts for Smart Greenhouse Digital Twin
 * Strictly synchronised with backend Pydantic schemas and Firebase contracts.
 */

export type OperatingMode = 'AUTOMATIC' | 'MANUAL' | 'SIMULATION';
export type ConnectionStatus = 'ONLINE' | 'STALE' | 'OFFLINE';
export type ActuatorStatus = 'IDLE' | 'PENDING' | 'ACKNOWLEDGED' | 'FAILED' | 'EXPIRED';
export type AlertSeverity = 'INFO' | 'WARNING' | 'CRITICAL';
export type AlertStatus = 'ACTIVE' | 'RESOLVED';

export interface VentilationState {
  requested_angle: number;
  confirmed_angle: number;
  status: ActuatorStatus;
}

export interface AlertItem {
  alert_id: string;
  type: string;
  severity: AlertSeverity;
  sensor: string;
  description: string;
  created_at: string;
  resolved_at: string | null;
  status: AlertStatus;
}

export interface PredictionsPayload {
  temperature_plus_15m: number;
  temperature_plus_30m: number;
  humidity_plus_15m: number;
  humidity_plus_30m: number;
  model_version: string;
  trained_on: 'synthetic' | 'real' | 'mixed';
  sample_count: number;
  is_synthetic: boolean;
  generated_at: string;
}

export interface TwinState {
  greenhouse_id: string;
  temperature: number;
  air_humidity: number;
  soil_moisture: number;
  light_intensity: number;
  ventilation: VentilationState;
  mode: OperatingMode;
  connection_status: ConnectionStatus;
  last_sync: string;
  active_alerts: AlertItem[];
  predictions: PredictionsPayload | null;
}

export interface HistoricalReading {
  timestamp: string;
  temperature: number;
  air_humidity: number;
  soil_moisture: number;
  light_intensity: number;
  ventilation_angle: number;
}

export interface AnomalyItem {
  id: string;
  timestamp: string;
  sensor: string;
  value: number;
  score: number;
  type: string;
  description: string;
}
