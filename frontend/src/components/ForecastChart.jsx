import React from 'react';
import {
  ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceArea
} from 'recharts';
import { format } from 'date-fns';
import { getAQIInfo } from '../api';

const CustomTooltip = ({ active, payload, label }) => {
  if (active && payload && payload.length) {
    const predicted = payload.find(p => p.dataKey === 'yhat');
    const lower = payload.find(p => p.dataKey === 'yhat_lower');
    const upper = payload.find(p => p.dataKey === 'yhat_upper');

    if (!predicted) return null;

    const { color, category } = getAQIInfo(predicted.value);

    return (
      <div className="bg-smog-800 border border-smog-600 p-4 rounded-xl shadow-xl">
        <p className="text-gray-400 text-sm mb-2 font-medium">{format(new Date(label), 'MMM d, h:mm a')}</p>
        <div className="flex items-center gap-2 mb-3">
          <div className="w-3 h-3 rounded-full" style={{ backgroundColor: color }}></div>
          <span className="font-bold text-lg" style={{ color }}>Predicted AQI: {Math.round(predicted.value)}</span>
        </div>
        <div className="text-sm text-gray-300">
          <span className="text-gray-500">Category: </span> {category}
        </div>
        {lower && upper && (
          <div className="text-sm text-gray-400 mt-1">
            <span className="text-gray-500">Range: </span>
            {Math.round(lower.value)} - {Math.round(upper.value)}
          </div>
        )}
      </div>
    );
  }
  return null;
};

const ForecastChart = ({ data }) => {
  if (!data?.length) {
    return (
      <div className="card">
        <h3 className="text-xl font-semibold mb-6 text-gray-200">72-Hour AQI Forecast</h3>
        <p className="py-8 text-center text-gray-400">Forecast data is unavailable. The dashboard will check again automatically.</p>
      </div>
    );
  }

  // Find max value to scale chart appropriately
  const maxVal = Math.max(
    500,
    ...data.map(d => d.yhat_upper || d.yhat || 0)
  );
  const source = data[0].model_name === 'Open-Meteo'
    ? 'Open-Meteo air quality forecast'
    : data[0].model_name;

  return (
    <div className="card w-full h-[450px]">
      <h3 className="text-xl font-semibold mb-6 text-gray-200">72-Hour AQI Forecast</h3>
      {source && <p className="-mt-4 mb-2 text-sm text-gray-400">Source: {source}</p>}
      <div className="w-full h-[350px]">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#2e3245" vertical={false} />
            <XAxis 
              dataKey="timestamp"
              tickFormatter={(tick) => format(new Date(tick), 'MMM d, HH:mm')}
              stroke="#6b7280"
              tick={{ fill: '#9ca3af', fontSize: 11 }}
              minTickGap={40}
            />
            <YAxis 
              stroke="#6b7280" 
              tick={{ fill: '#9ca3af', fontSize: 12 }}
              domain={[0, Math.ceil(maxVal / 50) * 50]}
            />
            <Tooltip content={<CustomTooltip />} />
            
            {/* Background color bands for severity */}
            <ReferenceArea y1={0} y2={50} fill="#00E400" fillOpacity={0.05} />
            <ReferenceArea y1={50} y2={100} fill="#FFFF00" fillOpacity={0.05} />
            <ReferenceArea y1={100} y2={150} fill="#FF7E00" fillOpacity={0.05} />
            <ReferenceArea y1={150} y2={200} fill="#FF0000" fillOpacity={0.05} />
            <ReferenceArea y1={200} y2={300} fill="#8F3F97" fillOpacity={0.05} />
            <ReferenceArea y1={300} y2={maxVal} fill="#7E0023" fillOpacity={0.05} />

            {/* Confidence Interval Area */}
            <Area 
              type="monotone" 
              dataKey="yhat_upper" 
              stroke="none" 
              fill="#94a3b8" 
              fillOpacity={0.1} 
              isAnimationActive={false}
            />
            <Area 
              type="monotone" 
              dataKey="yhat_lower" 
              stroke="none" 
              fill="#1a1d27" // Match background to "cut out" the bottom
              fillOpacity={1} 
              isAnimationActive={false}
            />
            
            {/* Main Prediction Line */}
            <Line 
              type="monotone" 
              dataKey="yhat" 
              stroke="#60a5fa" 
              strokeWidth={3}
              dot={false}
              activeDot={{ r: 6, fill: '#60a5fa', stroke: '#1a1d27', strokeWidth: 2 }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default ForecastChart;
