import React, { useEffect, useState, useCallback } from 'react';
import axios from 'axios';
import { useTwin } from '../context/TwinContext';
import { greenhouseApi } from '../services/api';
import { AnomalyItem, HistoricalReading, PredictionsPayload } from '../types/greenhouse';
import { Brain, Sparkles, CheckCircle, AlertTriangle, RefreshCw } from 'lucide-react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';

interface InsufficientStatus {
  reason?: string;
  required_samples?: number;
  available_samples?: number;
}

export const AIPredictions: React.FC = () => {
  const { state } = useTwin();
  const [preds, setPreds] = useState<PredictionsPayload | null>(state.predictions);
  const [predStatus, setPredStatus] = useState<InsufficientStatus | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyItem[]>([]);
  const [anomStatus, setAnomStatus] = useState<InsufficientStatus | null>(null);
  const [history, setHistory] = useState<HistoricalReading[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const loadAiData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [predRes, anomRes, histRes] = await Promise.allSettled([
        greenhouseApi.getPredictions(),
        greenhouseApi.getAnomalies(),
        greenhouseApi.getHistory('1h'),
      ]);

      if (predRes.status === 'fulfilled') {
        setPreds(predRes.value);
        setPredStatus(null);
      } else {
        setPreds(state.predictions);
        if (axios.isAxiosError(predRes.reason) && predRes.reason.response?.status === 503) {
          setPredStatus(predRes.reason.response.data as InsufficientStatus);
        } else {
          setPredStatus({ reason: 'backend_unreachable' });
        }
      }

      if (anomRes.status === 'fulfilled') {
        setAnomalies(anomRes.value);
        setAnomStatus(null);
      } else {
        setAnomalies([]);
        if (axios.isAxiosError(anomRes.reason) && anomRes.reason.response?.status === 503) {
          setAnomStatus(anomRes.reason.response.data as InsufficientStatus);
        } else {
          setAnomStatus({ reason: 'backend_unreachable' });
        }
      }

      if (histRes.status === 'fulfilled') {
        setHistory(histRes.value.slice(-4));
      }
    } finally {
      setIsLoading(false);
    }
  }, [state.predictions]);

  useEffect(() => {
    loadAiData();
  }, [loadAiData]);

  const pastPoints = history.map((item) => ({
    time: item.timestamp,
    actual: item.temperature,
    forecast: null as number | null,
  }));

  const forecastData = [
    ...pastPoints,
    {
      time: 'NOW',
      actual: state.temperature,
      forecast: preds ? state.temperature : null,
    },
    ...(preds
      ? [
          {
            time: '+15m',
            actual: null,
            forecast: preds.temperature_plus_15m,
          },
          {
            time: '+30m',
            actual: null,
            forecast: preds.temperature_plus_30m,
          },
        ]
      : []),
  ];

  const bench = preds?.benchmark;
  const modelMae = bench?.model_mae_temp_15m;
  const baseMae = bench?.persistence_mae_temp_15m;
  const improvementPct =
    typeof modelMae === 'number' && typeof baseMae === 'number' && baseMae > 0
      ? (((baseMae - modelMae) / baseMae) * 100).toFixed(1)
      : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-100 tracking-tight">
            AI Microclimate Predictions & Outlier Detection
          </h2>
          <p className="text-sm text-slate-400">
            Multi-step RandomForest regressor, Crop Risk classifier & IsolationForest anomaly stream.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          {preds ? (
            <span className="inline-flex items-center px-3 py-1.5 rounded-full text-xs font-mono font-bold bg-purple-500/10 text-purple-300 border border-purple-500/30">
              <Sparkles className="w-3.5 h-3.5 mr-1.5" />
              PROVENANCE: {preds.trained_on.toUpperCase()} ({preds.sample_count} SAMPLES)
            </span>
          ) : (
            <span className="inline-flex items-center px-3 py-1.5 rounded-full text-xs font-mono font-bold bg-amber-500/10 text-amber-300 border border-amber-500/30">
              <AlertTriangle className="w-3.5 h-3.5 mr-1.5" />
              {predStatus?.reason === 'model_not_trained'
                ? 'MODEL NOT TRAINED (503)'
                : predStatus?.reason === 'insufficient_data'
                ? `INSUFFICIENT DATA (${predStatus.available_samples ?? 0}/${predStatus.required_samples ?? 6})`
                : 'AWAITING INFERENCE'}
            </span>
          )}
          <button
            onClick={loadAiData}
            className="p-2 rounded-xl bg-slate-900 border border-slate-800 text-slate-400 hover:text-slate-200"
            title="Refresh AI Inference"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Model Performance & Provenance Metadata */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-2">
          <div className="text-xs font-mono text-slate-400 uppercase tracking-wider">
            Model Version & Crop Risk
          </div>
          <div className="text-lg font-bold font-mono text-slate-100">
            {preds?.model_version ?? 'Unavailable (503)'}
          </div>
          <div className="text-xs text-slate-400 font-mono">
            {preds?.crop_risk ? `Crop Risk Index: ${preds.crop_risk}` : 'Causal sin/cos hour, lags t-1/t-2/t-5, rolling stats'}
          </div>
        </div>

        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-2">
          <div className="text-xs font-mono text-slate-400 uppercase tracking-wider">
            Validation Split Strategy
          </div>
          <div className="text-lg font-bold font-mono text-emerald-400">
            {bench?.cv_strategy ?? 'TimeSeriesSplit (CV=5)'}
          </div>
          <div className="text-xs text-slate-500 font-mono">
            Zero future lookahead; strict chronological temporal cross-validation
          </div>
        </div>

        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-2">
          <div className="text-xs font-mono text-slate-400 uppercase tracking-wider">
            Benchmark vs Persistence
          </div>
          {typeof modelMae === 'number' && typeof baseMae === 'number' ? (
            <>
              <div className="text-lg font-bold font-mono text-sky-400">
                MAE: {modelMae.toFixed(2)}°C (vs {baseMae.toFixed(2)}°C Baseline)
              </div>
              <div className="text-xs text-emerald-400 font-mono flex items-center">
                <CheckCircle className="w-3.5 h-3.5 mr-1" />
                {bench?.beats_persistence_mae && improvementPct
                  ? `Beats Persistence by ${improvementPct}% (R²=${bench.model_r2_temp_15m?.toFixed(3) ?? 'N/A'})`
                  : `R²=${bench?.model_r2_temp_15m?.toFixed(3) ?? 'N/A'}`}
              </div>
            </>
          ) : (
            <div className="text-xs text-slate-500 font-mono">
              Benchmark metrics load automatically once trained model metadata is present.
            </div>
          )}
        </div>
      </div>

      {/* Forecast Visual Chart (Solid = Physical Measured, Dashed = AI Forecast) */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4 shadow-xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold font-mono text-slate-200">
              Trajectory: Measured Real-Time vs. AI Multi-Step Forecast
            </h3>
            <p className="text-xs text-slate-400">
              Solid line represents physical DHT22 telemetry; dashed curve indicates AI predictions (+15m / +30m).
            </p>
          </div>
          <div className="flex items-center space-x-3 text-xs font-mono">
            <span className="flex items-center space-x-1.5 text-red-400">
              <span className="w-3 h-0.5 bg-red-500" />
              <span>Real Telemetry</span>
            </span>
            <span className="flex items-center space-x-1.5 text-purple-400">
              <span className="w-3 h-0.5 border-t-2 border-dashed border-purple-400" />
              <span>AI Forecast (+15m/+30m)</span>
            </span>
          </div>
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={forecastData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="time" stroke="#64748b" fontSize={11} fontFamily="JetBrains Mono" />
              <YAxis
                stroke="#64748b"
                fontSize={11}
                fontFamily="JetBrains Mono"
                domain={['auto', 'auto']}
                unit="°C"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#090d16',
                  borderColor: '#1e293b',
                  borderRadius: '12px',
                  fontFamily: 'JetBrains Mono',
                  fontSize: '12px',
                }}
              />
              <Line
                type="monotone"
                dataKey="actual"
                name="Physical Measured (°C)"
                stroke="#ef4444"
                strokeWidth={3}
                connectNulls={false}
              />
              <Line
                type="monotone"
                dataKey="forecast"
                name="AI Predicted (°C)"
                stroke="#a855f7"
                strokeWidth={3}
                strokeDasharray="5 5"
                connectNulls={true}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* IsolationForest Anomaly Feed */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
            <Brain className="w-4 h-4 text-purple-400" />
            <span>IsolationForest Sensor Outlier Detection Stream</span>
          </h3>
          <span className="text-xs font-mono text-slate-500">Contamination = 0.02</span>
        </div>

        {anomalies.length === 0 ? (
          <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 text-xs font-mono text-slate-400">
            {anomStatus?.reason === 'model_not_trained'
              ? 'Anomaly detector model is not trained yet (HTTP 503: model_not_trained).'
              : anomStatus?.reason === 'insufficient_data'
              ? `Insufficient telemetry samples (${anomStatus.available_samples ?? 0}/${anomStatus.required_samples ?? 2}) for IsolationForest evaluation.`
              : 'No anomaly evaluations available while backend is offline.'}
          </div>
        ) : (
          <div className="space-y-2">
            {anomalies.slice(0, 8).map((item) => (
              <div
                key={item.id}
                className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs font-mono"
              >
                <div className="flex items-center space-x-3">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      item.type === 'OUTLIER' ? 'bg-red-400 animate-pulse' : 'bg-emerald-400'
                    }`}
                  />
                  <span className="text-slate-200 font-semibold">{item.id}</span>
                  <span className="text-slate-400">{item.description}</span>
                </div>
                <div className="flex items-center space-x-3">
                  <span className={item.type === 'OUTLIER' ? 'text-red-400' : 'text-emerald-400'}>
                    Score: {item.score.toFixed(4)} ({item.type})
                  </span>
                  <span className="text-slate-500">{new Date(item.timestamp).toLocaleTimeString()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
