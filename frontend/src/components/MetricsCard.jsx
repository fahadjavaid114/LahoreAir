import React from 'react';
import { Info } from 'lucide-react';
import { format } from 'date-fns';

const MetricsCard = ({ metrics }) => {
  const getScoreColor = (value) => {
    if (value === null || value === undefined) return 'text-gray-500';
    if (value < 30) return 'text-green-400';
    if (value < 60) return 'text-yellow-400';
    return 'text-red-400';
  };

  return (
    <div className="card w-full">
      <div className="flex items-center justify-between mb-6">
        <h3 className="text-xl font-semibold text-gray-200">Model Performance</h3>
        <div className="group relative cursor-help">
          <Info className="w-5 h-5 text-gray-400 hover:text-gray-200 transition-colors" />
          <div className="absolute right-0 bottom-full mb-2 w-64 p-3 bg-smog-700 text-xs text-gray-300 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-10 shadow-xl border border-smog-600">
            <p className="mb-1"><strong className="text-gray-100">MAE (Mean Absolute Error):</strong> Average absolute difference between predicted and actual AQI.</p>
            <p><strong className="text-gray-100">RMSE (Root Mean Square Error):</strong> Measures standard deviation of prediction errors. Penalizes larger errors more.</p>
            <p className="mt-1 italic text-gray-400">Lower values are better.</p>
          </div>
        </div>
      </div>

      {!metrics.length ? (
        <p className="py-8 text-center text-gray-400">Model scores are unavailable. The dashboard will check again automatically.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-smog-700">
                <th className="py-3 px-4 text-sm font-medium text-gray-400">Model</th>
                <th className="py-3 px-4 text-sm font-medium text-gray-400">MAE</th>
                <th className="py-3 px-4 text-sm font-medium text-gray-400">RMSE</th>
                <th className="py-3 px-4 text-sm font-medium text-gray-400">Last Trained</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map(({ model_name, mae, rmse, trained_at }) => (
                <tr key={model_name} className="border-b border-smog-700/50 last:border-b-0 hover:bg-smog-700/20 transition-colors">
                  <td className="py-4 px-4 font-medium text-gray-200">{model_name === 'RandomForest' ? 'Random Forest' : model_name}</td>
                  <td className={`py-4 px-4 font-bold ${getScoreColor(mae)}`}>{mae?.toFixed(2) ?? '--'}</td>
                  <td className={`py-4 px-4 font-bold ${getScoreColor(rmse)}`}>{rmse?.toFixed(2) ?? '--'}</td>
                  <td className="py-4 px-4 text-sm text-gray-400">
                    {trained_at ? format(new Date(`${trained_at}Z`), 'MMM d, HH:mm') : '--'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default MetricsCard;
