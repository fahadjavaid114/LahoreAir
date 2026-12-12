import unittest

import numpy as np
import pandas as pd

from app import preprocess


class ForecastFeatureTests(unittest.TestCase):
    def setUp(self):
        hours = pd.date_range('2026-01-01', periods=500, freq='h')
        self.aqi = pd.Series(np.arange(len(hours), dtype=float), index=hours)
        self.issue = hours[300]
        self.weather = pd.DataFrame({
            f'{name}_previous_day{day}': float(day)
            for day in preprocess.WEATHER_ARCHIVE_DAYS
            for name in preprocess.WEATHER_COLUMNS
        }, index=hours)

    def features(self, aqi):
        return preprocess.forecast_features(
            aqi, pd.DatetimeIndex([self.issue]), self.weather, archived=True
        ).set_index('lead_hours')

    def test_target_and_later_aqi_cannot_change_inputs(self):
        changed = self.aqi.copy()
        changed.loc[self.issue:] += 1000
        pd.testing.assert_frame_equal(self.features(self.aqi), self.features(changed))

    def test_seasonal_reference_precedes_issue_and_weather_uses_older_run(self):
        rows = self.features(self.aqi)
        self.assertEqual(len(rows), 72)
        self.assertEqual(rows.loc[24, 'seasonal_naive'], self.aqi[self.issue - pd.Timedelta(days=1)])
        self.assertEqual(rows.loc[6, 'temperature_2m'], 1.0)
        self.assertEqual(rows.loc[24, 'temperature_2m'], 2.0)
        self.assertEqual(rows.loc[48, 'temperature_2m'], 3.0)
        self.assertEqual(rows.loc[72, 'temperature_2m'], 4.0)


if __name__ == '__main__':
    unittest.main()
