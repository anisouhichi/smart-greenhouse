import React, { useState } from 'react';
import { useTwin } from '../context/TwinContext';
import { FlaskConical, AlertTriangle, RotateCcw, Flame, Snowflake, Droplet } from 'lucide-react';
import { Greenhouse2D } from '../components/twin/Greenhouse2D';
import { TwinState } from '../types/greenhouse';

export const SimulationLab: React.FC = () => {
  const { state: physicalState } = useTwin();

  // Detached Sandbox Cloned Twin State (NEVER writes to device)
  const [simState, setSimState] = useState<TwinState>({
    ...physicalState,
    mode: 'SIMULATION',
  });

  const [activeScenarioName, setActiveScenarioName] = useState<string>('Normal Baseline');

  // Scenario Injections
  const applyHeatwave = () => {
    setActiveScenarioName('Extreme Summer Heatwave (+10°C)');
    setSimState((prev) => ({
      ...prev,
      temperature: 39.5,
      air_humidity: 42.0,
      light_intensity: 1200.0,
      ventilation: {
        requested_angle: 90,
        confirmed_angle: 90,
        status: 'ACKNOWLEDGED',
      },
    }));
  };

  const applyDrought = () => {
    setActiveScenarioName('Soil Dehydration & Drought');
    setSimState((prev) => ({
      ...prev,
      soil_moisture: 14.5,
      temperature: 34.0,
    }));
  };

  const applyColdSnap = () => {
    setActiveScenarioName('Frost & Cold Snap');
    setSimState((prev) => ({
      ...prev,
      temperature: 14.2,
      air_humidity: 88.0,
      ventilation: {
        requested_angle: 0,
        confirmed_angle: 0,
        status: 'ACKNOWLEDGED',
      },
    }));
  };

  const resetToPhysical = () => {
    setActiveScenarioName('Normal Baseline (Cloned from Physical)');
    setSimState({
      ...physicalState,
      mode: 'SIMULATION',
    });
  };

  return (
    <div className="space-y-6">
      {/* Prominent Safety Isolation Banner */}
      <div className="bg-amber-500/20 border-2 border-amber-500/50 rounded-2xl p-4 flex items-center justify-between shadow-lg shadow-amber-500/10">
        <div className="flex items-center space-x-3">
          <AlertTriangle className="w-6 h-6 text-amber-400 shrink-0 animate-bounce" />
          <div>
            <h3 className="text-sm font-bold font-mono text-amber-300 uppercase tracking-wide">
              SIMULATION MODE: Real Hardware Isolated
            </h3>
            <p className="text-xs text-amber-200/80">
              All state transitions and actuator evaluations here run strictly on an in-memory detached
              cloned twin. No commands are dispatched to the physical ESP32 or Firebase.
            </p>
          </div>
        </div>
        <span className="text-xs font-mono font-bold bg-amber-500/30 text-amber-200 px-3 py-1 rounded-full uppercase border border-amber-500/50">
          AIR-GAPPED
        </span>
      </div>

      {/* Scenario Injection Bar */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h4 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
            <FlaskConical className="w-4 h-4 text-emerald-400" />
            <span>Preset Stress Scenarios</span>
          </h4>
          <span className="text-xs font-mono text-emerald-400 font-semibold">
            Active: {activeScenarioName}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <button
            onClick={applyHeatwave}
            className="flex items-center justify-center space-x-2 p-3 rounded-xl bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-300 text-xs font-mono font-semibold transition-all"
          >
            <Flame className="w-4 h-4 text-red-400" />
            <span>Heatwave (39.5°C)</span>
          </button>

          <button
            onClick={applyDrought}
            className="flex items-center justify-center space-x-2 p-3 rounded-xl bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 text-amber-300 text-xs font-mono font-semibold transition-all"
          >
            <Droplet className="w-4 h-4 text-amber-400" />
            <span>Drought (Soil: 14%)</span>
          </button>

          <button
            onClick={applyColdSnap}
            className="flex items-center justify-center space-x-2 p-3 rounded-xl bg-sky-500/10 hover:bg-sky-500/20 border border-sky-500/30 text-sky-300 text-xs font-mono font-semibold transition-all"
          >
            <Snowflake className="w-4 h-4 text-sky-400" />
            <span>Frost Snap (14.2°C)</span>
          </button>

          <button
            onClick={resetToPhysical}
            className="flex items-center justify-center space-x-2 p-3 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 text-xs font-mono font-semibold transition-all"
          >
            <RotateCcw className="w-4 h-4 text-slate-400" />
            <span>Reset to Live</span>
          </button>
        </div>
      </div>

      {/* Simulated 2D Twin Stage */}
      <div className="space-y-3">
        <h3 className="text-sm font-bold font-mono text-slate-300 uppercase tracking-wider">
          Simulated Cyber-Physical Response View
        </h3>
        <Greenhouse2D twin={simState} />
      </div>
    </div>
  );
};
