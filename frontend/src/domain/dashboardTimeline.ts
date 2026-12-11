import type { RepairsTimelinePoint } from '@/api/types'

export interface WeeklyRepairTotal {
  week: string
  label: string
  count: number
}

export interface RepairTimelineSeries {
  points: WeeklyRepairTotal[]
  total: number
}

export interface WeeklyRepairStatusCounts {
  week: string
  label: string
  offen: number
  in_bearbeitung: number
  abgeschlossen: number
  nicht_repariert: number
}

const DAY_MS = 24 * 60 * 60 * 1000
const WEEK_PATTERN = /^(\d{4})-(\d{2})$/

function isoWeekKey(date: Date): string {
  const thursday = new Date(date)
  const weekday = thursday.getUTCDay() || 7
  thursday.setUTCDate(thursday.getUTCDate() + 4 - weekday)

  const year = thursday.getUTCFullYear()
  const yearStart = Date.UTC(year, 0, 1)
  const week = Math.ceil(((thursday.getTime() - yearStart) / DAY_MS + 1) / 7)
  return `${year}-${String(week).padStart(2, '0')}`
}

function isoWeekStart(weekKey: string): Date {
  const match = WEEK_PATTERN.exec(weekKey)
  if (!match) throw new Error(`Invalid ISO week "${weekKey}"`)

  const year = Number(match[1])
  const week = Number(match[2])
  if (week < 1 || week > 53) throw new Error(`Invalid ISO week "${weekKey}"`)

  const januaryFourth = new Date(Date.UTC(year, 0, 4))
  const januaryFourthWeekday = januaryFourth.getUTCDay() || 7
  const monday = new Date(
    januaryFourth.getTime() - (januaryFourthWeekday - 1) * DAY_MS + (week - 1) * 7 * DAY_MS
  )

  if (isoWeekKey(monday) !== weekKey) throw new Error(`Invalid ISO week "${weekKey}"`)
  return monday
}

function weekLabel(weekKey: string): string {
  const [year, week] = weekKey.split('-')
  return `KW ${Number(week)} ${year}`
}

function repairStatusCounts(
  point: RepairsTimelinePoint
): Omit<WeeklyRepairStatusCounts, 'week' | 'label'> {
  return {
    offen: point.offen ?? 0,
    in_bearbeitung: point.in_bearbeitung ?? 0,
    abgeschlossen: point.abgeschlossen ?? 0,
    nicht_repariert: point.nicht_repariert ?? 0,
  }
}

function emptyStatusCounts(): Omit<WeeklyRepairStatusCounts, 'week' | 'label'> {
  return { offen: 0, in_bearbeitung: 0, abgeschlossen: 0, nicht_repariert: 0 }
}

export function buildRepairStatusTimeline(
  timeline: readonly RepairsTimelinePoint[]
): WeeklyRepairStatusCounts[] {
  if (timeline.length === 0) return []

  const counts = new Map<string, Omit<WeeklyRepairStatusCounts, 'week' | 'label'>>()
  for (const point of timeline) {
    isoWeekStart(point.week)
    const current = counts.get(point.week) ?? emptyStatusCounts()
    const incoming = repairStatusCounts(point)
    counts.set(point.week, {
      offen: current.offen + incoming.offen,
      in_bearbeitung: current.in_bearbeitung + incoming.in_bearbeitung,
      abgeschlossen: current.abgeschlossen + incoming.abgeschlossen,
      nicht_repariert: current.nicht_repariert + incoming.nicht_repariert,
    })
  }

  const weeks = [...counts.keys()].sort()
  const current = isoWeekStart(weeks[0])
  const end = isoWeekStart(weeks[weeks.length - 1])
  const points: WeeklyRepairStatusCounts[] = []

  while (current <= end) {
    const week = isoWeekKey(current)
    points.push({
      week,
      label: weekLabel(week),
      ...(counts.get(week) ?? emptyStatusCounts()),
    })
    current.setUTCDate(current.getUTCDate() + 7)
  }

  return points
}

export function buildRepairTimelineSeries(
  timeline: readonly RepairsTimelinePoint[]
): RepairTimelineSeries {
  const points = buildRepairStatusTimeline(timeline).map((point) => ({
    week: point.week,
    label: point.label,
    count: point.offen + point.in_bearbeitung + point.abgeschlossen + point.nicht_repariert,
  }))

  return {
    points,
    total: points.reduce((sum, point) => sum + point.count, 0),
  }
}

export function compactTimelineTickLabel(
  points: readonly Pick<WeeklyRepairTotal, 'week'>[],
  index: number
): string {
  const last = points.length - 1
  if (index < 0 || index > last) return ''

  const visibleIndexes = new Set([0, Math.round(last / 3), Math.round((last * 2) / 3), last])
  if (!visibleIndexes.has(index)) return ''

  return `KW ${Number(points[index].week.split('-')[1])}`
}
