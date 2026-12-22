import { describe, expect, it } from 'vitest'
import {
  buildRepairStatusTimeline,
  buildRepairTimelineSeries,
  compactTimelineTickLabel,
} from './dashboardTimeline'
import type { RepairsTimelinePoint } from '@/api/types'

function point(
  week: string,
  counts: Partial<Omit<RepairsTimelinePoint, 'week' | 'label'>>
): RepairsTimelinePoint {
  return { week, label: week, ...counts }
}

describe('buildRepairTimelineSeries', () => {
  it('returns an empty series for an empty timeline', () => {
    expect(buildRepairTimelineSeries([])).toEqual({ points: [], total: 0 })
  })

  it('sums each status into one non-cumulative weekly total', () => {
    const result = buildRepairTimelineSeries([
      point('2026-10', {
        offen: 2,
        in_bearbeitung: 3,
        abgeschlossen: 4,
        nicht_repariert: 1,
      }),
      point('2026-11', { abgeschlossen: 5 }),
    ])

    expect(result.points.map(({ week, count }) => ({ week, count }))).toEqual([
      { week: '2026-10', count: 10 },
      { week: '2026-11', count: 5 },
    ])
    expect(result.total).toBe(15)
  })

  it('adds zero-count weeks between non-consecutive data points', () => {
    const result = buildRepairTimelineSeries([
      point('2026-10', { offen: 2 }),
      point('2026-13', { abgeschlossen: 1 }),
    ])

    expect(result.points).toEqual([
      { week: '2026-10', label: 'KW 10 2026', count: 2 },
      { week: '2026-11', label: 'KW 11 2026', count: 0 },
      { week: '2026-12', label: 'KW 12 2026', count: 0 },
      { week: '2026-13', label: 'KW 13 2026', count: 1 },
    ])
  })

  it('orders unsorted weeks correctly across ISO year boundaries', () => {
    const result = buildRepairTimelineSeries([
      point('2026-02', { abgeschlossen: 3 }),
      point('2025-52', { offen: 1 }),
    ])

    expect(result.points.map(({ week }) => week)).toEqual(['2025-52', '2026-01', '2026-02'])
  })

  it('combines duplicate week entries', () => {
    const result = buildRepairTimelineSeries([
      point('2026-09', { offen: 2 }),
      point('2026-09', { abgeschlossen: 3 }),
    ])

    expect(result.points).toEqual([{ week: '2026-09', label: 'KW 9 2026', count: 5 }])
  })

  it('preserves separate status counts and fills missing weeks with zeros', () => {
    expect(
      buildRepairStatusTimeline([
        point('2026-10', { offen: 2, abgeschlossen: 3 }),
        point('2026-12', { in_bearbeitung: 1, nicht_repariert: 4 }),
      ])
    ).toEqual([
      {
        week: '2026-10',
        label: 'KW 10 2026',
        offen: 2,
        in_bearbeitung: 0,
        abgeschlossen: 3,
        nicht_repariert: 0,
      },
      {
        week: '2026-11',
        label: 'KW 11 2026',
        offen: 0,
        in_bearbeitung: 0,
        abgeschlossen: 0,
        nicht_repariert: 0,
      },
      {
        week: '2026-12',
        label: 'KW 12 2026',
        offen: 0,
        in_bearbeitung: 1,
        abgeschlossen: 0,
        nicht_repariert: 4,
      },
    ])
  })

  it('creates at most four compact axis labels', () => {
    const points = Array.from({ length: 12 }, (_, index) => ({
      week: `2026-${String(index + 1).padStart(2, '0')}`,
    }))

    expect(
      points.map((_point, index) => compactTimelineTickLabel(points, index)).filter(Boolean)
    ).toEqual(['KW 1', 'KW 5', 'KW 8', 'KW 12'])
  })

  it('rejects an invalid ISO week from the API', () => {
    expect(() => buildRepairTimelineSeries([point('2025-53', { offen: 1 })])).toThrow(
      'Invalid ISO week "2025-53"'
    )
  })
})
