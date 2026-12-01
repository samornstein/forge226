import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))
from weekly_forecast import METERS_PER_MILE, forecast


def run(day, miles, minutes, hour=12):
    activity_id = f'{day}:{hour}'
    return {
        'id': activity_id, 'sourceId': activity_id, 'source': 'garmin',
        'sport': 'Run', 'date': day, 'startTime': f'{day}T{hour:02d}:00:00+00:00',
        'distanceMeters': miles * METERS_PER_MILE, 'durationSeconds': minutes * 60,
    }


def receipt(last, timestamp, method='official Personal API'):
    return {
        'complete': True, 'pages': 1, 'method': method, 'syncedAt': timestamp,
        'coverage': {'first': '2026-09-07', 'last': last},
    }


class WeeklyForecastTests(unittest.TestCase):
    def setUp(self):
        self.prior_weeks = [
            run('2026-09-12', 19, 171), run('2026-09-19', 26, 234),
            run('2026-09-26', 21, 189),
        ]
        self.before_weekend = [
            run('2026-09-28', 6, 54), run('2026-09-29', 5, 45),
            run('2026-09-30', 4, 36), run('2026-10-02', 11, 99),
        ]
        self.after_weekend = [
            *self.before_weekend, run('2026-10-04', 10, 90),
            # A separately recorded cooldown contributes mileage, not a new training day.
            run('2026-10-04', 2, 18, hour=14),
        ]

    def check(self, rows, receipts, week='2026-10-05', **kwargs):
        return forecast(self.prior_weeks + rows, receipts, 'America/Los_Angeles',
                        week, date(2026, 10, 5), **kwargs)

    def test_stale_activities_do_not_establish_baseline_even_with_fresh_wellness(self):
        result = self.check(self.before_weekend, [
            receipt('2026-10-02', '2026-10-05T16:00:00+00:00'),
            receipt('2026-10-04', '2026-10-05T16:00:00+00:00',
                    method='official Personal API sleep and overnight HRV'),
        ], proposed_run={'minutes': 190})
        self.assertIsNone(result['runReference'])
        self.assertEqual(result['priorWeeks'][-1]['unverifiedDates'], ['2026-10-03', '2026-10-04'])
        self.assertEqual(result['priorWeeks'][-1]['sports']['Run']['minutes'], 234)
        self.assertTrue(result['proposedRunComparison']['minutes']['belowRecorded'])
        self.assertTrue(result['reductionReview'])

    def test_verified_week_flags_cut_and_keeps_earlier_median(self):
        receipts = [receipt('2026-10-05', '2026-10-05T16:00:00+00:00')]
        result = self.check(
            self.after_weekend + [run('2026-10-05', 3, 27)], receipts,
            proposed_run={'miles': 20, 'minutes': 200, 'days': 4},
        )
        self.assertEqual(result['runReference'], {
            'weekStart': '2026-09-28', 'source': 'Garmin recorded',
            'miles': 38, 'minutes': 342, 'days': 5,
        })
        self.assertEqual(result['earlierRunMedian']['miles'], 21)
        self.assertEqual(result['priorWeeks'][-1]['sports']['Run']['records'], 6)
        self.assertEqual(len(result['reductionReview']), 3)
        repeat = self.check(self.after_weekend, receipts,
                            proposed_run={'miles': 37, 'minutes': 337, 'days': 5})
        self.assertEqual(repeat['reductionReview'], [])

    def test_sunday_local_and_future_week_are_not_complete(self):
        early = self.check(self.after_weekend, [receipt('2026-10-04', '2026-10-05T03:00:00+00:00')])
        self.assertEqual(early['priorWeeks'][-1]['unverifiedDates'], ['2026-10-04'])
        self.assertIsNone(early['runReference'])
        future = self.check(self.after_weekend, [receipt('2026-10-11', '2026-10-12T16:00:00+00:00')],
                            week='2026-10-12')
        self.assertEqual(future['priorWeeks'][-1]['unverifiedDates'][0], '2026-10-05')
        self.assertIsNone(future['runReference'])

    def test_athlete_confirmation_preserves_unknowns(self):
        result = self.check(self.before_weekend, [], reported_run={'weekStart': '2026-09-28', 'miles': 38},
                            proposed_run={'minutes': 340})
        self.assertEqual(result['runReference']['source'], 'athlete confirmed')
        self.assertIsNone(result['proposedRunComparison']['minutes']['anchor'])
        with self.assertRaisesRegex(ValueError, 'previous Monday'):
            self.check([], [], reported_run={'weekStart': '2026-09-21', 'miles': 23})
