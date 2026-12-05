import React, { useState } from 'react';
import { useTwin } from '../context/TwinContext';
import { Greenhouse2D } from '../components/twin/Greenhouse2D';
import { Cpu, Sliders } from 'lucide-react';

export const DigitalTwinView: React.FC = () => {
  const { state, sendControlCommand, error, clearError } = useTwin();
  const [showLabels, setShowLabels] = useState(true);
  const [targetAngle, setTargetAngle] = useState<number>(state.ventilation.confirmed_angle);

  const handleApplyAngle = () => {
    sendControlCommand(targetAngle);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-slate-100 tracking-tight">
            Digital Twin Cyber-Physical Visualization
          </h2>
          <p className="text-sm text-slate-400">
            Reactive 2D SVG microclimate state machine driven by authoritative telemetry.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <button
            onClick={() => setShowLabels(!showLabels)}
            className={`px-3 py-1.5 rounded-xl border text-xs font-mono font-semibold transition-all ${
              showLabels
                ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-400'
                : 'bg-slate-800 border-slate-700 text-slate-400'
            }`}
          >
            {showLabels ? 'Hide Sensor Overlays' : 'Show Sensor Overlays'}
          </button>
        </div>
      </div>

      {/* Main Large Visual Stage */}
      <Greenhouse2D twin={state} showLabels={showLabels} />

      {error && (
        <div className="bg-red-500/15 border border-red-500/40 rounded-xl p-3 flex items-center justify-between text-xs font-mono text-red-300">
          <span>{error}</span>
          <button onClick={clearError} className="underline hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      {/* Interactive Controls & Hardware Mapping Spec */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Actuation Control Sandbox */}
        <div className="bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4">
          <div className="flex items-center space-x-2">
            <Sliders className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-bold font-mono text-slate-200">Servo Actuation Dispatch</h3>
          </div>

          <div className="space-y-3">
            <div className="flex justify-between items-center text-xs font-mono text-slate-400">
              <span>Target Angle:</span>
              <span className="text-base font-bold text-emerald-400">{targetAngle}°</span>
            </div>

            <input
              type="range"
              min="0"
              max="90"
              step="5"
              value={targetAngle}
              onChange={(e) => setTargetAngle(Number(e.target.value))}
              className="w-full accent-emerald-500 cursor-pointer h-2 bg-slate-800 rounded-lg"
            />

            <div className="flex justify-between text-[10px] font-mono text-slate-500">
              <span>0° (Fully Closed)</span>
              <span>45° (Partial)</span>
              <span>90° (Fully Open)</span>
            </div>

            <button
              onClick={handleApplyAngle}
              disabled={state.ventilation.status === 'PENDING'}
              className="w-full mt-2 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-600 text-slate-950 font-mono font-bold text-xs uppercase tracking-wider transition-all shadow-md shadow-emerald-500/20"
            >
              {state.ventilation.status === 'PENDING' ? 'Actuation Pending...' : 'Dispatch Actuator Command'}
            </button>
          </div>

          <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-800/80 text-xs font-mono space-y-1">
            <div className="flex justify-between text-slate-400">
              <span>Confirmed Physical Angle:</span>
              <span className="text-slate-100 font-bold">{state.ventilation.confirmed_angle}°</span>
            </div>
            <div className="flex justify-between text-slate-400">
              <span>Twin Requested Angle:</span>
              <span className="text-slate-100 font-bold">{state.ventilation.requested_angle}°</span>
            </div>
            <div className="flex justify-between text-slate-400">
              <span>Lifecycle State:</span>
              <span className="text-emerald-400 font-bold">{state.ventilation.status}</span>
            </div>
          </div>
        </div>

        {/* Physical GPIO & Pinout Specification */}
        <div className="lg:col-span-2 bg-slate-900/80 rounded-2xl border border-slate-800 p-5 space-y-4">
          <div className="flex items-center space-x-2">
            <Cpu className="w-4 h-4 text-sky-400" />
            <h3 className="text-sm font-bold font-mono text-slate-200">
              ESP32 Pinout & Sensor Calibration Matrix
            </h3>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 uppercase text-[10px]">
                  <th className="py-2 px-3">Sensor / Actuator</th>
                  <th className="py-2 px-3">Physical Pin</th>
                  <th className="py-2 px-3">Current Telemetry</th>
                  <th className="py-2 px-3">Nominal Band</th>
                  <th className="py-2 px-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-200">
                <tr>
                  <td className="py-2.5 px-3 font-semibold text-sky-300">DHT22 (Temperature)</td>
                  <td className="py-2.5 px-3">GPIO15 (Digital)</td>
                  <td className="py-2.5 px-3 font-bold">{state.temperature.toFixed(1)} °C</td>
                  <td className="py-2.5 px-3 text-slate-400">20.0°C – 35.0°C</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] ${
                        state.temperature > 35.0 || state.temperature < 15.0
                          ? 'text-red-400 bg-red-500/10'
                          : 'text-emerald-400 bg-emerald-500/10'
                      }`}
                    >
                      {state.temperature > 35.0 ? 'HIGH' : state.temperature < 15.0 ? 'LOW' : 'NOMINAL'}
                    </span>
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 px-3 font-semibold text-sky-300">DHT22 (Air Humidity)</td>
                  <td className="py-2.5 px-3">GPIO15 (Digital)</td>
                  <td className="py-2.5 px-3 font-bold">{state.air_humidity.toFixed(1)} % RH</td>
                  <td className="py-2.5 px-3 text-slate-400">30.0% – 85.0%</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] ${
                        state.air_humidity < 30.0 || state.air_humidity > 85.0
                          ? 'text-amber-400 bg-amber-500/10'
                          : 'text-emerald-400 bg-emerald-500/10'
                      }`}
                    >
                      {state.air_humidity < 30.0 ? 'DRY' : state.air_humidity > 85.0 ? 'HUMID' : 'NOMINAL'}
                    </span>
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 px-3 font-semibold text-amber-300">Soil Moisture Potentiometer</td>
                  <td className="py-2.5 px-3">GPIO35 (ADC1_CH7)</td>
                  <td className="py-2.5 px-3 font-bold">{state.soil_moisture.toFixed(1)} %</td>
                  <td className="py-2.5 px-3 text-slate-400">&gt; 25.0%</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] ${
                        state.soil_moisture < 25.0
                          ? 'text-amber-400 bg-amber-500/10'
                          : 'text-emerald-400 bg-emerald-500/10'
                      }`}
                    >
                      {state.soil_moisture < 25.0 ? 'DRY' : 'NOMINAL'}
                    </span>
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 px-3 font-semibold text-yellow-300">LDR Ambient Light</td>
                  <td className="py-2.5 px-3">GPIO34 (ADC1_CH6)</td>
                  <td className="py-2.5 px-3 font-bold">{Math.round(state.light_intensity)} Lux</td>
                  <td className="py-2.5 px-3 text-slate-400">&gt; 300 Lux</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] ${
                        state.light_intensity < 300
                          ? 'text-slate-300 bg-slate-800'
                          : 'text-emerald-400 bg-emerald-500/10'
                      }`}
                    >
                      {state.light_intensity < 300 ? 'LOW LIGHT' : 'NOMINAL'}
                    </span>
                  </td>
                </tr>
                <tr>
                  <td className="py-2.5 px-3 font-semibold text-emerald-300">SG90 Ventilation Servo</td>
                  <td className="py-2.5 px-3">GPIO18 (PWM)</td>
                  <td className="py-2.5 px-3 font-bold">{state.ventilation.confirmed_angle}°</td>
                  <td className="py-2.5 px-3 text-slate-400">0° (Closed) – 90° (Open)</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] ${
                        state.ventilation.status === 'PENDING'
                          ? 'text-amber-400 bg-amber-500/10'
                          : state.ventilation.status === 'FAILED' || state.ventilation.status === 'EXPIRED'
                          ? 'text-red-400 bg-red-500/10'
                          : 'text-emerald-400 bg-emerald-500/10'
                      }`}
                    >
                      {state.ventilation.status}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
