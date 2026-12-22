<script setup lang="ts">
import { computed } from 'vue'
import {
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
  type ChartData,
  type ChartOptions,
} from 'chart.js'
import { Line } from 'vue-chartjs'
import { useTheme } from 'vuetify'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import { buildRepairStatusTimeline, compactTimelineTickLabel } from '@/domain/dashboardTimeline'
import { getRepairStatusColor } from '@/domain/repairStatus'
import { colorWithAlpha } from '@/utils/color'
import type { RepairsTimelinePoint } from '@/api/types'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend)

const STATUS_SERIES = [
  { key: 'offen', label: 'Offen', status: 'Offen' },
  { key: 'in_bearbeitung', label: 'In Bearbeitung', status: 'In Bearbeitung' },
  { key: 'abgeschlossen', label: 'Repariert', status: 'Repariert' },
  { key: 'nicht_repariert', label: 'Nicht repariert', status: 'Nicht Repariert' },
] as const

const {
  timeline,
  loading = false,
  successRate = null,
  openRepairs = null,
  inProgressRepairs = null,
  repairedRepairs = null,
  notRepairedRepairs = null,
} = defineProps<{
  timeline: readonly RepairsTimelinePoint[]
  loading?: boolean
  successRate?: number | null
  openRepairs?: number | null
  inProgressRepairs?: number | null
  repairedRepairs?: number | null
  notRepairedRepairs?: number | null
}>()

const theme = useTheme()
const numberFormat = new Intl.NumberFormat('de-DE')
const points = computed(() => buildRepairStatusTimeline(timeline))

const currentCounts = computed(() => ({
  offen: openRepairs ?? 0,
  in_bearbeitung: inProgressRepairs ?? 0,
  abgeschlossen: repairedRepairs ?? 0,
  nicht_repariert: notRepairedRepairs ?? 0,
}))

const currentTotal = computed(() =>
  Object.values(currentCounts.value).reduce((sum, count) => sum + count, 0)
)

const statusRows = computed(() => {
  const colors = theme.current.value.colors

  return STATUS_SERIES.map((series) => {
    const count = currentCounts.value[series.key]
    return {
      ...series,
      count,
      percentage: currentTotal.value === 0 ? 0 : (count / currentTotal.value) * 100,
      color: String(colors[getRepairStatusColor(series.status)]),
    }
  })
})

const chartData = computed<ChartData<'line', number[], string>>(() => {
  const colors = theme.current.value.colors
  return {
    labels: points.value.map((point) => point.label),
    datasets: STATUS_SERIES.map((series) => {
      const color = String(colors[getRepairStatusColor(series.status)])
      return {
        label: series.label,
        data: points.value.map((point) => point[series.key]),
        borderColor: color,
        backgroundColor: color,
        borderWidth: 2,
        tension: 0.36,
        cubicInterpolationMode: 'monotone',
        pointRadius: 0,
        pointHoverRadius: 5,
        pointHitRadius: 10,
        pointBorderWidth: 0,
      }
    }),
  }
})

const chartOptions = computed<ChartOptions<'line'>>(() => {
  const colors = theme.current.value.colors
  const onSurface = String(colors['on-surface'])
  const isDark = theme.current.value.dark

  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 250 },
    interaction: {
      intersect: false,
      mode: 'index',
    },
    layout: {
      padding: { top: 8, right: 4, bottom: 0, left: 2 },
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        displayColors: true,
        usePointStyle: true,
        padding: 10,
        backgroundColor: colorWithAlpha(onSurface, 0.94),
        titleColor: String(colors.surface),
        bodyColor: String(colors.surface),
        callbacks: {
          label: (context) =>
            `${context.dataset.label}: ${numberFormat.format(Number(context.parsed.y))}`,
        },
      },
    },
    scales: {
      x: {
        border: { display: false },
        grid: { display: false },
        ticks: {
          color: colorWithAlpha(onSurface, isDark ? 0.65 : 0.5),
          autoSkip: false,
          maxRotation: 0,
          padding: 8,
          callback: (_value, index) => compactTimelineTickLabel(points.value, index),
        },
      },
      y: {
        beginAtZero: true,
        border: { display: false },
        grid: {
          color: colorWithAlpha(onSurface, isDark ? 0.14 : 0.08),
          drawTicks: false,
        },
        ticks: {
          color: colorWithAlpha(onSurface, isDark ? 0.65 : 0.5),
          maxTicksLimit: 5,
          padding: 8,
          precision: 0,
          callback: (value) => numberFormat.format(Number(value)),
        },
      },
    },
  }
})

const successRateLabel = computed(() =>
  successRate == null ? '–' : `${numberFormat.format(successRate)} %`
)

const chartLabel = computed(
  () =>
    `Verlauf von offenen, laufenden, reparierten und nicht reparierten Eingängen nach Kalenderwoche. Aktuelle Erfolgsquote: ${successRateLabel.value}.`
)
</script>

<template>
  <v-card border class="status-chart-card h-100">
    <v-card-text class="status-chart-card__content">
      <div class="status-chart-card__heading">
        <div class="min-width-0">
          <SectionTitle title="Erfolgsquote" />
          <v-skeleton-loader v-if="loading" type="heading" />
          <div v-else class="status-chart-card__metric">
            {{ successRateLabel }}
          </div>
        </div>
        <!-- <v-icon
          class="status-chart-card__metric-icon"
          icon="mdi-percent-outline"
          size="large"
          aria-hidden="true"
        /> -->
      </div>

      <v-skeleton-loader v-if="loading" type="image" class="status-chart-card__skeleton" />
      <v-empty-state
        v-else-if="points.length === 0"
        icon="mdi-chart-line"
        title="Noch keine Verlaufsdaten"
        text="Der Statusverlauf erscheint, sobald Reparaturen erfasst wurden."
        size="48"
        class="status-chart-card__empty"
      />
      <div v-else class="status-chart-card__chart" role="img" :aria-label="chartLabel">
        <Line :data="chartData" :options="chartOptions" />
      </div>

      <div class="status-chart-card__status-section">
        <!-- <div class="status-chart-card__status-heading">
          <span>Aktueller Stand</span>
          <span>Reparaturen</span>
        </div> -->
        <v-skeleton-loader v-if="loading" type="list-item@4" />
        <div v-else class="status-chart-card__status-list">
          <div v-for="row in statusRows" :key="row.key" class="status-chart-card__status-row">
            <div class="status-chart-card__status-label">
              <span :style="{ color: row.color }">{{ row.label }}</span>
              <span class="status-chart-card__status-value">
                {{ numberFormat.format(row.count) }}
                <!-- <small>{{ Math.round(row.percentage) }} %</small> -->
              </span>
            </div>
            <div
              class="status-chart-card__track"
              role="progressbar"
              :aria-label="row.label"
              :aria-valuenow="Math.round(row.percentage)"
              :aria-valuemin="0"
              :aria-valuemax="100"
              :aria-valuetext="`${numberFormat.format(row.count)} Reparaturen, ${Math.round(row.percentage)} Prozent`"
            >
              <span
                class="status-chart-card__fill"
                :style="{ width: `${row.percentage}%`, backgroundColor: row.color }"
              />
            </div>
          </div>
        </div>
      </div>
    </v-card-text>
  </v-card>
</template>

<style scoped>
.status-chart-card {
  overflow: hidden;
}

.status-chart-card__content {
  display: flex;
  min-height: 560px;
  flex-direction: column;
}

.status-chart-card__heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.status-chart-card__metric {
  font-size: clamp(2rem, 3vw, 2.75rem);
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.025em;
}

.status-chart-card__metric span {
  display: inline-block;
  margin-left: 8px;
  letter-spacing: normal;
}

.status-chart-card__metric-icon {
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  border: thin solid rgba(var(--v-theme-primary), 0.18);
  border-radius: 50%;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
}

.status-chart-card__chart {
  height: 250px;
  min-height: 0;
  margin-top: 8px;
  flex: 0 0 auto;
}

.status-chart-card__skeleton {
  min-height: 250px;
  margin-top: 8px;
}

.status-chart-card__empty {
  min-height: 250px;
}

.status-chart-card__status-section {
  margin-top: 20px;
}

.status-chart-card__status-heading {
  display: flex;
  justify-content: space-between;
  margin-bottom: 10px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.status-chart-card__status-list {
  display: grid;
  gap: 13px;
}

.status-chart-card__status-label {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  font-size: 0.875rem;
}

.status-chart-card__status-value {
  font-weight: 600;
  white-space: nowrap;
}

.status-chart-card__status-value small {
  margin-left: 4px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.75rem;
  font-weight: 400;
}

.status-chart-card__track {
  height: 4px;
  margin-top: 5px;
  overflow: hidden;
  border-radius: 999px;
  background: rgba(var(--v-theme-on-surface), 0.1);
}

.status-chart-card__fill {
  display: block;
  min-width: 0;
  height: 100%;
  border-radius: inherit;
  transition: width 250ms ease;
}

@media (max-width: 600px) {
  .status-chart-card__content {
    min-height: 540px;
  }

  .status-chart-card__chart,
  .status-chart-card__skeleton {
    height: 220px;
    min-height: 220px;
  }
}
</style>
