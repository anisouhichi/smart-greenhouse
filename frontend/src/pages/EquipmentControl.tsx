import React, { useState } from 'react';
import { useTwin } from '../context/TwinContext';
import { OperatingMode } from '../types/greenhouse';
import { Sliders, Shield, Gauge } from 'lucide-react';

export const EquipmentControl: React.FC = () => {
  const { state, setMode, sendControlCommand } = useTwin();
  const [targetAngle, setTargetAngle] = useState<number>(state.ventilation.confirmed_angle);

  const modes: { mode: OperatingMode; label: string; desc: string }[] = [
    {
      mode: 'AUTOMATIC',
      label: 'Automatic Hysteresis',
      desc: 'Autonomous rules open vent >35°C and close <28°C with 15s dwell time.',
    },
    {
      mode: 'MANUAL',
      label: 'Manual Operator Override',
      desc: 'Direct operator control enabled; automatic actuation rules are inhibited.',
    },
    {
      mode: 'SIMULATION',
      label: 'Simulation Sandbox Mode',
      desc: 'Runs on a cloned state; strictly prohibited from dispatching device commands.',
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-100 tracking-tight">
          Equipment Control & Mode Arbiter
        </h2>
        <p className="text-sm text-slate-400">
          Supervise physical actuation lifecycle, enforce modes, and inspect hysteresis rules.
        </p>
      </div>

      {/* Operating Mode Switcher */}
      <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 space-y-4">
        <h3 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
          <Shield className="w-4 h-4 text-emerald-400" />
          <span>Control Arbiter Operating Mode</span>
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {modes.map((m) => {
            const isSelected = state.mode === m.mode;
            return (
              <button
                key={m.mode}
                onClick={() => setMode(m.mode)}
                className={`p-4 rounded-xl border text-left transition-all ${
                  isSelected
                    ? 'bg-emerald-500/15 border-emerald-500/40 shadow-lg shadow-emerald-500/10'
                    : 'bg-slate-950/60 border-slate-800 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <span
                    className={`font-mono text-xs font-bold ${
                      isSelected ? 'text-emerald-400' : 'text-slate-300'
                    }`}
                  >
                    {m.label}
                  </span>
                  {isSelected && <span className="w-2 h-2 rounded-full bg-emerald-400" />}
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{m.desc}</p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Actuator Override Slider & Hysteresis Status */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Direct Servo Control */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 space-y-5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
              <Sliders className="w-4 h-4 text-sky-400" />
              <span>SG90 Servo Angle Override</span>
            </h3>
            {state.mode === 'AUTOMATIC' && (
              <span className="text-[10px] font-mono text-amber-400 bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 rounded-full">
                AUTO Active (Manual override switches to MANUAL)
              </span>
            )}
          </div>

          <div className="space-y-4">
            <div className="flex justify-between items-center text-xs font-mono">
              <span className="text-slate-400">Target Angle</span>
              <span className="text-2xl font-bold font-mono text-sky-400">{targetAngle}°</span>
            </div>

            <input
              type="range"
              min="0"
              max="90"
              step="5"
              value={targetAngle}
              onChange={(e) => setTargetAngle(Number(e.target.value))}
              className="w-full accent-sky-500 cursor-pointer h-2.5 bg-slate-800 rounded-lg"
            />

            <div className="grid grid-cols-3 gap-2">
              <button
                onClick={() => setTargetAngle(0)}
                className="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-mono text-slate-300 border border-slate-700"
              >
                0° (Close)
              </button>
              <button
                onClick={() => setTargetAngle(45)}
                className="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-mono text-slate-300 border border-slate-700"
              >
                45° (Mid)
              </button>
              <button
                onClick={() => setTargetAngle(90)}
                className="py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-mono text-slate-300 border border-slate-700"
              >
                90° (Open)
              </button>
            </div>

            <button
              onClick={() => sendControlCommand(targetAngle)}
              disabled={state.ventilation.status === 'PENDING'}
              className="w-full py-3 rounded-xl bg-sky-500 hover:bg-sky-400 disabled:bg-slate-800 disabled:text-slate-600 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider transition-all shadow-md shadow-sky-500/20"
            >
              {state.ventilation.status === 'PENDING'
                ? 'Actuation in Progress (Waiting for Device ACK)...'
                : 'Transmit Actuator Command'}
            </button>
          </div>
        </div>

        {/* Right: Hysteresis Controller State */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-6 space-y-5">
          <h3 className="text-sm font-bold font-mono text-slate-200 flex items-center space-x-2">
            <Gauge className="w-4 h-4 text-emerald-400" />
            <span>Thermal Hysteresis Controller Rules</span>
          </h3>

          <div className="space-y-3 text-xs font-mono">
            <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <span className="text-slate-400">Open Threshold (temp_open):</span>
              <span className="text-red-400 font-bold">&gt; 35.0 °C</span>
            </div>
            <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <span className="text-slate-400">Close Threshold (temp_close):</span>
              <span className="text-sky-400 font-bold">&lt; 28.0 °C</span>
            </div>
            <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <span className="text-slate-400">Hysteresis Deadband:</span>
              <span className="text-emerald-400 font-bold">[28.0 °C – 35.0 °C] (Holds Angle)</span>
            </div>
            <div className="flex justify-between items-center bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <span className="text-slate-400">Minimum Transition Dwell Time:</span>
              <span className="text-slate-200 font-bold">15 seconds (Anti-Chatter)</span>
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-950/90 border border-slate-800 text-[11px] text-slate-400 leading-relaxed font-sans">
            <strong className="text-slate-200 font-mono">Safety Invariant:</strong> If telemetry age
            exceeds 30 seconds (<span className="text-amber-400">STALE</span> state), the Control Arbiter
            automatically halts autonomous actuator changes to prevent operating on unverified environmental conditions.
          </div>
        </div>
      </div>
    </div>
  );
};
