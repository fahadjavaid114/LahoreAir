import React from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine
} from 'recharts';
import { format } from 'date-fns';
import { getAQIInfo } from '../api';

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    const { color, category } = getAQIInfo(data.aqi);
    
    return (
      <div className="bg-smog-800 border border-smog-600 p-4 rounded-xl shadow-xl">
        <p className="text-gray-400 text-sm mb-2 font-medium">{format(new Date(label), 'MMM d, h:mm a')}</p>
        <div className="flex items-center gap-2 mb-2">
          <div className="w-3 h-3 rounded-full" style={{ backgroundColor: color }}></div>
          <span className="font-bold text-lg" style={{ color }}>AQI: {Math.round(data.aqi)}</span>
          <span className="text-xs text-gray-500">({category})</span>
        </div>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm mt-3">
          <span className="text-gray-400">PM2.5:</span>
          <span className="text-gray-200 font-medium">{Number.isFinite(data.pm25) ? data.pm25.toFixed(1) : '--'}</span>
          <span className="text-gray-400">Temp:</span>
          <span className="text-gray-200 font-medium">{Number.isFinite(data.temperature_2m) ? `${Math.round(data.temperature_2m)}°C` : '--'}</span>
          <span className="text-gray-400">Humidity:</span>
          <span className="text-gray-200 font-medium">{Number.isFinite(data.relative_humidity_2m) ? `${Math.round(data.relative_humidity_2m)}%` : '--'}</span>
        </div>
      </div>
    );
  }
  return null;
};

const HistoryChart = ({ data }) => {
  if (!data || data.length === 0) return <div className="card h-80 flex items-center justify-center">No history data available.</div>;

  return (
    <div className="card w-full h-[400px]">
      <h3 className="text-xl font-semibold mb-6 text-gray-200">7-Day AQI History</h3>
      <div className="w-full h-[300px]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="colorAqi" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#8F3F97" stopOpacity={0.8}/>
                <stop offset="40%" stopColor="#FF0000" stopOpacity={0.6}/>
                <stop offset="60%" stopColor="#FF7E00" stopOpacity={0.4}/>
                <stop offset="80%" stopColor="#FFFF00" stopOpacity={0.2}/>
                <stop offset="100%" stopColor="#00E400" stopOpacity={0.1}/>
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#2e3245" vertical={false} />
            <XAxis 
              dataKey="timestamp" 
              tickFormatter={(tick) => format(new Date(tick), 'MMM d')}
              stroke="#6b7280"
              tick={{ fill: '#9ca3af', fontSize: 12 }}
              minTickGap={30}
            />
            <YAxis 
              stroke="#6b7280" 
              tick={{ fill: '#9ca3af', fontSize: 12 }}
              domain={[0, Math.max(500, Math.max(...data.map(d => d.aqi || 0)))]}
            />
            <Tooltip content={<CustomTooltip />} />
            
            <ReferenceLine y={50} stroke="#00E400" strokeDasharray="3 3" strokeOpacity={0.5} />
            <ReferenceLine y={100} stroke="#FFFF00" strokeDasharray="3 3" strokeOpacity={0.5} />
            <ReferenceLine y={150} stroke="#FF7E00" strokeDasharray="3 3" strokeOpacity={0.5} />
            <ReferenceLine y={200} stroke="#FF0000" strokeDasharray="3 3" strokeOpacity={0.5} />

            <Area 
              type="monotone" 
              dataKey="aqi" 
              stroke="#9ca3af" 
              strokeWidth={2}
              fillOpacity={1} 
              fill="url(#colorAqi)" 
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default HistoryChart;
