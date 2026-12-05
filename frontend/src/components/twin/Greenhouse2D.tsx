import React from 'react';
import { TwinState } from '../../types/greenhouse';
import { Thermometer, Droplets, Sun, Activity } from 'lucide-react';

interface Greenhouse2DProps {
  twin: TwinState;
  showLabels?: boolean;
}

export const Greenhouse2D: React.FC<Greenhouse2DProps> = ({ twin, showLabels = true }) => {
  const { temperature, air_humidity, soil_moisture, light_intensity, ventilation } = twin;
  const currentAngle = ventilation.confirmed_angle;
  const requestedAngle = ventilation.requested_angle;
  const isActuating = ventilation.status === 'PENDING';

  // Dynamic atmospheric hue based on temperature
  const getAtmosphereGradient = () => {
    if (temperature >= 35) return 'from-amber-500/20 via-red-500/10 to-transparent';
    if (temperature >= 30) return 'from-emerald-500/15 via-amber-500/10 to-transparent';
    if (temperature <= 20) return 'from-blue-500/20 via-cyan-500/10 to-transparent';
    return 'from-emerald-500/15 via-emerald-600/5 to-transparent';
  };

  return (
    <div className={`relative w-full min-h-[320px] sm:aspect-[16/10] sm:max-h-[520px] bg-slate-900/90 rounded-2xl border border-slate-800 p-3 sm:p-6 shadow-2xl overflow-hidden flex flex-col justify-between gap-3 bg-gradient-to-b ${getAtmosphereGradient()}`}>
      {/* Simulation / Status Watermark Banner */}
      {twin.mode === 'SIMULATION' && (
        <div className="absolute top-3 left-1/2 -translate-x-1/2 z-20 bg-amber-500/20 border border-amber-500/40 text-amber-300 text-xs font-semibold px-4 py-1 rounded-full uppercase tracking-wider backdrop-blur-md animate-pulse">
          SIMULATION MODE: Real hardware isolated
        </div>
      )}

      {/* SVG Greenhouse Cyber-Physical Cross-Section */}
      <svg
        viewBox="0 0 800 500"
        className="w-full h-full drop-shadow-md select-none"
        preserveAspectRatio="xMidYMid meet"
      >
        <defs>
          {/* Glass Gradient */}
          <linearGradient id="glassGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.25" />
            <stop offset="40%" stopColor="#0284c7" stopOpacity="0.08" />
            <stop offset="100%" stopColor="#0369a1" stopOpacity="0.18" />
          </linearGradient>

          {/* Soil Moisture Gradient */}
          <linearGradient id="soilGrad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop
              offset="0%"
              stopColor={soil_moisture < 25 ? '#78350f' : '#3f220d'}
              stopOpacity="0.95"
            />
            <stop offset="100%" stopColor="#1c1007" stopOpacity="1" />
          </linearGradient>

          {/* Plant Leaf Gradient */}
          <linearGradient id="leafGrad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#4ade80" />
            <stop offset="100%" stopColor="#15803d" />
          </linearGradient>

          {/* Sunlight Glow */}
          <radialGradient id="sunGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#fef08a" stopOpacity={Math.min(1, light_intensity / 1000)} />
            <stop offset="100%" stopColor="#facc15" stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Ambient Sky / Sun Simulation */}
        <circle cx="700" cy="80" r="140" fill="url(#sunGlow)" />
        <circle cx="700" cy="80" r="32" fill="#fde047" opacity="0.8" />

        {/* Greenhouse Frame Structure */}
        {/* Foundation & Base */}
        <rect x="140" y="380" width="520" height="40" rx="4" fill="#1e293b" stroke="#334155" strokeWidth="2" />

        {/* Soil Bed */}
        <rect x="150" y="385" width="500" height="30" rx="2" fill="url(#soilGrad)" />

        {/* Glass Hull (Cross-section) */}
        <polygon
          points="150,380 150,220 400,90 650,220 650,380"
          fill="url(#glassGrad)"
          stroke="#475569"
          strokeWidth="3"
        />

        {/* Structural Steel Trusses */}
        <line x1="150" y1="220" x2="650" y2="220" stroke="#334155" strokeWidth="3" strokeDasharray="6 4" />
        <line x1="400" y1="90" x2="400" y2="380" stroke="#334155" strokeWidth="2" />
        <line x1="275" y1="155" x2="275" y2="380" stroke="#1e293b" strokeWidth="1.5" />
        <line x1="525" y1="155" x2="525" y2="380" stroke="#1e293b" strokeWidth="1.5" />

        {/* Roof Ventilation Louvers (SG90 Actuation) */}
        {/* Left Roof Vent Frame */}
        <line x1="330" y1="126" x2="400" y2="90" stroke="#64748b" strokeWidth="4" />
        
        {/* Dynamic Animated Louver Pane */}
        {/* Rotates from pivot point (330, 126) by confirmed_angle */}
        <g transform={`rotate(${-currentAngle}, 330, 126)`} className="transition-transform duration-700 ease-out">
          <line x1="330" y1="126" x2="395" y2="92" stroke="#38bdf8" strokeWidth="5" strokeLinecap="round" />
          <polygon points="330,126 395,92 390,88 325,122" fill="#38bdf8" fillOpacity="0.4" />
        </g>

        {/* Pending requested angle ghost line if pending */}
        {isActuating && (
          <g transform={`rotate(${-requestedAngle}, 330, 126)`}>
            <line
              x1="330"
              y1="126"
              x2="395"
              y2="92"
              stroke="#fbbf24"
              strokeWidth="2"
              strokeDasharray="4 4"
              strokeLinecap="round"
            />
          </g>
        )}

        {/* Crops / Canopy Simulation */}
        {[190, 260, 330, 400, 470, 540, 610].map((x, i) => (
          <g key={i} transform={`translate(${x}, 385)`}>
            {/* Stem */}
            <line x1="0" y1="0" x2="0" y2="-45" stroke="#15803d" strokeWidth="3" />
            {/* Left Leaf */}
            <path d="M 0,-25 Q -25,-40 -15,-55 Q 0,-40 0,-25" fill="url(#leafGrad)" />
            {/* Right Leaf */}
            <path d="M 0,-35 Q 25,-50 15,-65 Q 0,-50 0,-35" fill="url(#leafGrad)" />
            {/* Top Leaf */}
            <path d="M 0,-45 Q -10,-70 0,-75 Q 10,-70 0,-45" fill="#4ade80" />
          </g>
        ))}

        {/* Sensor Probes on Schematics */}
        {/* 1. LDR Sensor (Apex GPIO34) */}
        <g transform="translate(400, 75)">
          <circle r="9" fill="#f59e0b" className="animate-pulse" />
          <circle r="4" fill="#ffffff" />
          {showLabels && (
            <text x="14" y="4" fill="#fde68a" fontSize="11" fontFamily="JetBrains Mono" fontWeight="600">
              LDR: {Math.round(light_intensity)} Lux
            </text>
          )}
        </g>

        {/* 2. DHT22 Sensor (Canopy Air GPIO15) */}
        <g transform="translate(250, 240)">
          <rect x="-10" y="-14" width="20" height="28" rx="3" fill="#0284c7" stroke="#38bdf8" strokeWidth="1.5" />
          {showLabels && (
            <g transform="translate(18, 0)">
              <text x="0" y="-4" fill="#7dd3fc" fontSize="11" fontFamily="JetBrains Mono" fontWeight="600">
                DHT22: {temperature.toFixed(1)}°C
              </text>
              <text x="0" y="10" fill="#bae6fd" fontSize="10" fontFamily="JetBrains Mono">
                Air: {air_humidity.toFixed(1)}% RH
              </text>
            </g>
          )}
        </g>

        {/* 3. Soil Moisture Probe (Bed GPIO35) */}
        <g transform="translate(540, 380)">
          <line x1="0" y1="-15" x2="0" y2="15" stroke="#eab308" strokeWidth="3" strokeLinecap="round" />
          <circle cx="0" cy="-15" r="5" fill="#ca8a04" />
          {showLabels && (
            <text x="12" y="2" fill="#fef08a" fontSize="11" fontFamily="JetBrains Mono" fontWeight="600">
              Soil: {soil_moisture.toFixed(1)}%
            </text>
          )}
        </g>

        {/* 4. SG90 Servo Actuator Marker (GPIO18) */}
        <g transform="translate(325, 126)">
          <rect x="-12" y="-12" width="24" height="24" rx="4" fill="#1e293b" stroke="#38bdf8" strokeWidth="2" />
          <circle cx="0" cy="0" r="5" fill={isActuating ? '#fbbf24' : '#10b981'} className={isActuating ? 'animate-ping' : ''} />
          {showLabels && (
            <text x="-14" y="-16" fill="#38bdf8" fontSize="11" fontFamily="JetBrains Mono" fontWeight="600">
              SG90 Servo: {currentAngle}° {isActuating ? `(Target: ${requestedAngle}°)` : ''}
            </text>
          )}
        </g>
      </svg>

      {/* Real-time KPI Micro-Bar at Bottom */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 backdrop-blur-md rounded-xl p-3 border border-slate-800/80 z-10">
        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-red-500/10 text-red-400">
            <Thermometer className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Temperature</div>
            <div className="text-lg font-bold text-slate-100 font-mono">{temperature.toFixed(1)} °C</div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-sky-500/10 text-sky-400">
            <Droplets className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Air Humidity</div>
            <div className="text-lg font-bold text-slate-100 font-mono">{air_humidity.toFixed(1)} %</div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-400">
            <Activity className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Soil Moisture</div>
            <div className="text-lg font-bold text-slate-100 font-mono">{soil_moisture.toFixed(1)} %</div>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <div className="p-2 rounded-lg bg-amber-500/10 text-amber-400">
            <Sun className="w-5 h-5" />
          </div>
          <div>
            <div className="text-[11px] text-slate-400 uppercase tracking-wider font-medium">Louver State</div>
            <div className="text-lg font-bold text-slate-100 font-mono">
              {currentAngle}° {isActuating && <span className="text-xs text-amber-400 font-normal">SYNCING...</span>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
