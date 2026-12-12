import { useState } from 'react';
import { format } from 'date-fns';

const MetricsCard = ({ metrics }) => {
  const [horizon, setHorizon] = useState(24);
  const horizons = [...new Set(metrics.map(row => row.horizon_hours).filter(Number.isInteger))]
    .sort((a, b) => a - b);
  const activeHorizon = horizons.includes(horizon) ? horizon : horizons[0];
  const scores = activeHorizon === undefined ? [] : metrics.filter(row => row.horizon_hours === activeHorizon);
  const summary = scores[0];

  return (
    <div className="card w-full">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h3 className="text-xl font-semibold text-gray-200">Forecast Accuracy</h3>
        {summary && (
          <label className="flex items-center gap-2 text-sm text-gray-400">
            Lead time
            <select
              value={activeHorizon}
              onChange={event => setHorizon(Number(event.target.value))}
              className="rounded-lg border border-smog-600 bg-smog-900 p-2 text-gray-200"
            >
              {horizons.map(hours => <option key={hours} value={hours}>{hours} hours ahead</option>)}
            </select>
          </label>
        )}
      </div>

      {summary ? (
        <>
          <p className="mb-4 text-sm text-gray-400">
            {summary.samples} forecast times from {format(new Date(`${summary.evaluation_start}Z`), 'MMM d')} to {format(new Date(`${summary.evaluation_end}Z`), 'MMM d')}.
            Errors are in AQI points. Lower is better.
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="border-b border-smog-700 text-sm text-gray-400">
                  <th scope="col" className="py-3 pr-4 font-medium">Method</th>
                  <th scope="col" className="py-3 pr-4 font-medium"><abbr title="Mean absolute error">MAE</abbr></th>
                  <th scope="col" className="py-3 font-medium"><abbr title="Root mean squared error">RMSE</abbr></th>
                </tr>
              </thead>
              <tbody>
                {scores.map(({ model_name, mae, rmse, selected }) => (
                  <tr key={model_name} className="border-b border-smog-700/50 last:border-b-0">
                    <th scope="row" className="py-3 pr-4 font-medium text-gray-200">
                      {model_name}
                      {Boolean(selected) && <span className="block text-xs text-blue-400">Selected on validation</span>}
                    </th>
                    <td className="py-3 pr-4 tabular-nums">{mae.toFixed(2)}</td>
                    <td className="py-3 tabular-nums">{rmse.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p className="py-8 text-center text-gray-400">Backtest scores will appear when the evaluation is ready.</p>
      )}
    </div>
  );
};

export default MetricsCard;
