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

export type CropRiskLevel = 'OPTIMAL' | 'MODERATE_STRESS' | 'HIGH_STRESS';

export interface BenchmarkMetrics {
  cv_strategy?: string;
  model_mae_temp_15m?: number;
  model_rmse_temp_15m?: number;
  model_r2_temp_15m?: number;
  model_mae_temp_30m?: number;
  model_mae_hum_15m?: number;
  persistence_mae_temp_15m?: number;
  persistence_rmse_temp_15m?: number;
  beats_persistence_mae?: boolean;
}

export interface PredictionsPayload {
  temperature_plus_15m: number;
  temperature_plus_30m: number;
  humidity_plus_15m: number;
  humidity_plus_30m: number;
  crop_risk?: CropRiskLevel | null;
  model_version: string;
  trained_on: 'synthetic' | 'real' | 'mixed';
  sample_count: number;
  is_synthetic: boolean;
  benchmark?: BenchmarkMetrics | null;
  generated_at: string;
}

export interface CommandHistoryItem {
  greenhouse_id: string;
  command_id: string;
  type: string;
  target_angle: number;
  status: ActuatorStatus;
  timestamp: string;
  expires_at: string | null;
  applied_angle: number | null;
  acked_at: string | null;
}

export interface SimulationScenarioResponse {
  status: string;
  simulated_state: TwinState;
  hysteresis_decision: {
    would_actuate: boolean;
    target_angle: number;
    reason: string;
  };
  warning: string;
  applied_scenario: {
    temperature_override?: number;
    humidity_override?: number;
    solar_radiation_factor?: number;
  };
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
