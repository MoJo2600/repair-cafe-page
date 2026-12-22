<script setup lang="ts">
import { computed } from 'vue'
import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
  type ChartData,
  type ChartOptions,
  type ScriptableContext,
} from 'chart.js'
import { Line } from 'vue-chartjs'
import { useTheme } from 'vuetify'
import SectionTitle from '@/components/ui/SectionTitle.vue'
import { buildRepairTimelineSeries, compactTimelineTickLabel } from '@/domain/dashboardTimeline'
import { colorWithAlpha } from '@/utils/color'
import type { RepairsTimelinePoint } from '@/api/types'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, Legend)

const { timeline, loading = false } = defineProps<{
  timeline: readonly RepairsTimelinePoint[]
  loading?: boolean
}>()

const theme = useTheme()
const numberFormat = new Intl.NumberFormat('de-DE')
const series = computed(() => buildRepairTimelineSeries(timeline))

const chartData = computed<ChartData<'line', number[], string>>(() => {
  const colors = theme.current.value.colors
  const primary = String(colors.primary)
  const surface = String(colors.surface)

  return {
    labels: series.value.points.map((point) => point.label),
    datasets: [
      {
        label: 'Neueingänge',
        data: series.value.points.map((point) => point.count),
        borderColor: primary,
        borderWidth: 2.5,
        backgroundColor: (context: ScriptableContext<'line'>) => {
          const chartArea = context.chart.chartArea
          if (!chartArea) return colorWithAlpha(primary, 0.18)

          const gradient = context.chart.ctx.createLinearGradient(
            0,
            chartArea.top,
            0,
            chartArea.bottom
          )
          gradient.addColorStop(0, colorWithAlpha(primary, 0.3))
          gradient.addColorStop(1, colorWithAlpha(primary, 0.02))
          return gradient
        },
        fill: 'origin',
        tension: 0.38,
        cubicInterpolationMode: 'monotone',
        pointRadius: 0,
        pointHoverRadius: 5,
        pointHitRadius: 10,
        pointBorderWidth: 2,
        pointBackgroundColor: surface,
        pointBorderColor: primary,
      },
    ],
  }
})

const chartOptions = computed<ChartOptions<'line'>>(() => {
  const colors = theme.current.value.colors
  const primary = String(colors.primary)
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
      padding: { top: 12, right: 4, bottom: 0, left: 2 },
    },
    plugins: {
      legend: { display: false },
      tooltip: {
        displayColors: false,
        padding: 10,
        backgroundColor: colorWithAlpha(onSurface, 0.94),
        titleColor: String(colors.surface),
        bodyColor: String(colors.surface),
        titleFont: { weight: 'normal' },
        bodyFont: { weight: 'bold' },
        callbacks: {
          label: (context) => {
            const count = Number(context.parsed.y)
            return `${numberFormat.format(count)} ${count === 1 ? 'Reparatur' : 'Reparaturen'}`
          },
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
          callback: (_value, index) => compactTimelineTickLabel(series.value.points, index),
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
    elements: {
      line: {
        borderColor: primary,
        borderWidth: 2.5,
        tension: 0.38,
      },
    },
  }
})

const chartLabel = computed(
  () =>
    `Verlauf der Reparatureingänge nach Kalenderwoche. ${numberFormat.format(series.value.total)} Reparaturen insgesamt.`
)
</script>

<template>
  <v-card border class="timeline-card h-100">
    <v-card-text class="timeline-card__content">
      <div class="timeline-card__heading">
        <div class="min-width-0">
          <SectionTitle title="Gesamt" />
          <v-skeleton-loader v-if="loading" type="heading" />
          <div v-else-if="series.points.length" class="timeline-card__metric">
            {{ numberFormat.format(series.total) }}
          </div>
        </div>
        <!-- <v-icon
          class="timeline-card__period-icon"
          icon="mdi-calendar-week"
          size="large"
          aria-hidden="true"
        /> -->
      </div>

      <v-skeleton-loader v-if="loading" type="image" class="timeline-card__skeleton" />
      <v-empty-state
        v-else-if="series.points.length === 0"
        icon="mdi-chart-line"
        title="Noch keine Daten"
        text="Neue Reparaturen erscheinen hier nach Kalenderwoche."
        size="48"
        class="timeline-card__empty"
      />
      <div v-else class="timeline-card__chart" role="img" :aria-label="chartLabel">
        <Line :data="chartData" :options="chartOptions" />
      </div>

      <!-- <div v-if="!loading && series.points.length" class="timeline-card__footer">
        <span>Neueingänge pro Kalenderwoche</span>
        <span>Letzte 12 Monate</span>
      </div> -->
    </v-card-text>
  </v-card>
</template>

<style scoped>
.timeline-card {
  overflow: hidden;
}

.timeline-card__content {
  display: flex;
  height: 100%;
  min-height: 380px;
  flex-direction: column;
}

.timeline-card__heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.timeline-card__metric {
  font-size: clamp(2rem, 3vw, 2.75rem);
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.025em;
}

.timeline-card__metric span {
  display: inline-block;
  margin-left: 8px;
  letter-spacing: normal;
}

.timeline-card__period-icon {
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  border: thin solid rgba(var(--v-theme-primary), 0.18);
  border-radius: 50%;
  color: rgb(var(--v-theme-primary));
  background: rgba(var(--v-theme-primary), 0.08);
}

.timeline-card__chart {
  height: 250px;
  min-height: 0;
  margin-top: 8px;
  flex: 1 1 auto;
}

.timeline-card__skeleton {
  min-height: 250px;
  margin-top: 8px;
  flex: 1 1 auto;
}

.timeline-card__empty {
  min-height: 250px;
}

.timeline-card__footer {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
  padding-top: 12px;
  border-top: thin solid rgba(var(--v-border-color), var(--v-border-opacity));
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
  font-size: 0.8125rem;
}

@media (max-width: 600px) {
  .timeline-card__content {
    min-height: 350px;
  }

  .timeline-card__chart,
  .timeline-card__skeleton {
    height: 220px;
    min-height: 220px;
  }

  .timeline-card__footer {
    align-items: flex-start;
    flex-direction: column;
    gap: 2px;
  }
}
</style>
