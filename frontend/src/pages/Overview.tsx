import React from 'react';
import { useTwin } from '../context/TwinContext';
import { Greenhouse2D } from '../components/twin/Greenhouse2D';
import { Thermometer, Droplets, Sun, Activity, AlertCircle, Wind, CheckCircle2 } from 'lucide-react';
import { Link } from 'react-router-dom';

export const Overview: React.FC = () => {
  const { state, setMode, sendControlCommand } = useTwin();

  return (
    <div className="space-y-6">
      {/* Top Welcome & KPI Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-100 tracking-tight">System Overview</h2>
          <p className="text-sm text-slate-400">
            Real-time cyber-physical state and environmental supervision for{' '}
            <span className="text-emerald-400 font-mono font-medium">{state.greenhouse_id}</span>
          </p>
        </div>

        {/* Quick Actions */}
        <div className="flex items-center space-x-2">
          {state.mode !== 'AUTOMATIC' && (
            <button
              onClick={() => setMode('AUTOMATIC')}
              className="px-3.5 py-1.5 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 text-emerald-300 text-xs font-semibold font-mono transition-all"
            >
              Resume AUTOMATIC Mode
            </button>
          )}
          <button
            onClick={() => sendControlCommand(state.ventilation.confirmed_angle === 90 ? 0 : 90)}
            className="px-3.5 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-semibold font-mono flex items-center space-x-1.5 transition-all"
          >
            <Wind className="w-3.5 h-3.5 text-sky-400" />
            <span>Toggle Vents ({state.ventilation.confirmed_angle === 90 ? 'Close' : 'Open 90°'})</span>
          </button>
        </div>
      </div>

      {/* KPI Cards Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Temperature Card */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 shadow-lg relative overflow-hidden group hover:border-slate-700 transition-all">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-mono font-medium text-slate-400 uppercase tracking-wider">
              Temperature
            </span>
            <div className="p-2 rounded-xl bg-red-500/10 text-red-400">
              <Thermometer className="w-5 h-5" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-3xl font-extrabold text-slate-100 font-mono">
              {state.temperature.toFixed(1)}
            </span>
            <span className="text-slate-400 font-mono">°C</span>
          </div>
          <div className="mt-3 flex items-center text-xs text-slate-400">
            <span
              className={`font-semibold mr-1.5 ${
                state.temperature > 35
                  ? 'text-red-400'
                  : state.temperature < 22
                  ? 'text-sky-400'
                  : 'text-emerald-400'
              }`}
            >
              {state.temperature > 35 ? 'Ventilation High' : 'Nominal Range'}
            </span>
            <span>(Optimal: 22°C - 32°C)</span>
          </div>
        </div>

        {/* Air Humidity Card */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 shadow-lg relative overflow-hidden group hover:border-slate-700 transition-all">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-mono font-medium text-slate-400 uppercase tracking-wider">
              Air Humidity
            </span>
            <div className="p-2 rounded-xl bg-sky-500/10 text-sky-400">
              <Droplets className="w-5 h-5" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-3xl font-extrabold text-slate-100 font-mono">
              {state.air_humidity.toFixed(1)}
            </span>
            <span className="text-slate-400 font-mono">% RH</span>
          </div>
          <div className="mt-3 flex items-center text-xs text-slate-400">
            <span className="text-emerald-400 font-semibold mr-1.5">Stable</span>
            <span>(Target: 50% - 75%)</span>
          </div>
        </div>

        {/* Soil Moisture Card */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 shadow-lg relative overflow-hidden group hover:border-slate-700 transition-all">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-mono font-medium text-slate-400 uppercase tracking-wider">
              Soil Moisture
            </span>
            <div className="p-2 rounded-xl bg-emerald-500/10 text-emerald-400">
              <Activity className="w-5 h-5" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-3xl font-extrabold text-slate-100 font-mono">
              {state.soil_moisture.toFixed(1)}
            </span>
            <span className="text-slate-400 font-mono">%</span>
          </div>
          <div className="mt-3 flex items-center text-xs text-slate-400">
            <span
              className={`font-semibold mr-1.5 ${
                state.soil_moisture < 25 ? 'text-amber-400' : 'text-emerald-400'
              }`}
            >
              {state.soil_moisture < 25 ? 'Soil Dry' : 'Adequate'}
            </span>
            <span>(Threshold: 25%)</span>
          </div>
        </div>

        {/* Ventilation Louver Card */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 shadow-lg relative overflow-hidden group hover:border-slate-700 transition-all">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-mono font-medium text-slate-400 uppercase tracking-wider">
              Vent Louvers
            </span>
            <div className="p-2 rounded-xl bg-amber-500/10 text-amber-400">
              <Sun className="w-5 h-5" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-3xl font-extrabold text-slate-100 font-mono">
              {state.ventilation.confirmed_angle}
            </span>
            <span className="text-slate-400 font-mono">° / 90°</span>
          </div>
          <div className="mt-3 flex items-center text-xs text-slate-400">
            <span
              className={`font-semibold mr-1.5 ${
                state.ventilation.status === 'PENDING' ? 'text-amber-400' : 'text-emerald-400'
              }`}
            >
              Status: {state.ventilation.status}
            </span>
          </div>
        </div>
      </div>

      {/* Main Center Grid: 2D Digital Twin & Live Alert/AI Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: 2D Interactive Digital Twin */}
        <div className="lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold font-mono text-slate-300 uppercase tracking-wider">
              2D Digital Twin Cross-Section
            </h3>
            <Link
              to="/twin"
              className="text-xs font-mono text-emerald-400 hover:text-emerald-300 transition-colors"
            >
              Expand Full View →
            </Link>
          </div>
          <Greenhouse2D twin={state} />
        </div>

        {/* Right Col: AI Forecast & Active Alerts */}
        <div className="space-y-6">
          {/* AI Forecast Preview Card */}
          <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-2">
                <span className="text-base">🤖</span>
                <h4 className="text-sm font-bold font-mono text-slate-200">AI Microclimate Forecast</h4>
              </div>
              {state.predictions && (
                <span className="text-[10px] font-mono font-semibold bg-purple-500/10 text-purple-300 px-2 py-0.5 rounded-full border border-purple-500/30">
                  PROVENANCE: {state.predictions.trained_on.toUpperCase()}
                </span>
              )}
            </div>

            {state.predictions ? (
              <div className="space-y-3 font-mono">
                <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800/80">
                  <span className="text-xs text-slate-400">+15 min Projected Temp</span>
                  <span className="text-sm font-bold text-purple-300">
                    {state.predictions.temperature_plus_15m.toFixed(1)} °C
                  </span>
                </div>
                <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800/80">
                  <span className="text-xs text-slate-400">+30 min Projected Temp</span>
                  <span className="text-sm font-bold text-purple-300">
                    {state.predictions.temperature_plus_30m.toFixed(1)} °C
                  </span>
                </div>
                {state.predictions.crop_risk && (
                  <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800/80">
                    <span className="text-xs text-slate-400">Crop Risk Index</span>
                    <span
                      className={`text-xs font-bold px-2 py-0.5 rounded ${
                        state.predictions.crop_risk === 'HIGH_STRESS'
                          ? 'bg-red-500/15 text-red-400'
                          : state.predictions.crop_risk === 'MODERATE_STRESS'
                          ? 'bg-amber-500/15 text-amber-400'
                          : 'bg-emerald-500/15 text-emerald-400'
                      }`}
                    >
                      {state.predictions.crop_risk}
                    </span>
                  </div>
                )}
                <p className="text-[11px] text-slate-500 leading-relaxed font-sans">
                  Model: {state.predictions.model_version} ({state.predictions.sample_count} samples).
                </p>
              </div>
            ) : (
              <div className="text-xs text-slate-500 font-mono bg-slate-950/60 p-3 rounded-xl border border-slate-800">
                Awaiting trained ML model or minimum telemetry window (6 samples)...
              </div>
            )}
          </div>

          {/* Active Alerts Widget */}
          <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
                <AlertCircle className="w-4 h-4 text-amber-400" />
                <span>Supervision Status</span>
              </h4>
              <Link to="/alerts" className="text-xs font-mono text-slate-400 hover:text-slate-200">
                All Alerts →
              </Link>
            </div>

            {state.active_alerts.length === 0 ? (
              <div className="flex items-center space-x-2.5 text-xs text-slate-400 bg-slate-950/60 p-3 rounded-xl border border-slate-800">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>All monitored physical parameters are within nominal thresholds.</span>
              </div>
            ) : (
              <div className="space-y-2">
                {state.active_alerts.slice(0, 3).map((alert) => (
                  <div
                    key={alert.alert_id}
                    className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-mono font-semibold text-red-400">
                      <span>{alert.type}</span>
                      <span>{new Date(alert.created_at).toLocaleTimeString()}</span>
                    </div>
                    <p className="text-slate-300 text-[11px]">{alert.description}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
