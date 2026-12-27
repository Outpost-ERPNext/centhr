<template>
	<div ref="box" class="w-full">
		<svg :width="width" :height="HEIGHT" role="img" :aria-label="`${label} per month`">
			<defs>
				<linearGradient :id="`${id}-line`" x1="0" y1="0" x2="1" y2="0">
					<stop offset="0%" style="stop-color: var(--dash-accent)" />
					<stop offset="100%" style="stop-color: var(--dash-accent-2)" />
				</linearGradient>
				<linearGradient :id="`${id}-fill`" x1="0" y1="0" x2="0" y2="1">
					<stop offset="0%" style="stop-color: var(--dash-accent); stop-opacity: 0.25" />
					<stop offset="100%" style="stop-color: var(--dash-accent); stop-opacity: 0" />
				</linearGradient>
			</defs>
			<g v-for="tick in TICKS" :key="tick">
				<line :x1="LEFT" :x2="width - RIGHT" :y1="y(tick)" :y2="y(tick)" stroke="var(--ch-line)" stroke-dasharray="3 5" />
				<text :x="LEFT - 8" :y="y(tick) + 4" text-anchor="end" font-size="11" fill="#6b7280">{{ tick }}</text>
			</g>
			<text v-for="(point, index) in points" :key="point.label" :x="points.length > 1 && index === points.length - 1 ? width - 2 : point.x" :y="HEIGHT - 6" :text-anchor="points.length > 1 && index === points.length - 1 ? 'end' : 'middle'" font-size="11" fill="#6b7280">
				{{ point.label }}
			</text>
			<template v-if="scored.length">
				<path v-if="scored.length > 1" :d="area" :fill="`url(#${id}-fill)`" />
				<polyline :points="line" fill="none" :stroke="`url(#${id}-line)`" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" />
				<circle v-for="point in scored" :key="point.label" :cx="point.x" :cy="point.y!" r="4.5" style="fill: var(--dash-accent)" stroke="var(--ch-surface)" stroke-width="2.5">
					<title>{{ point.label }}: {{ point.value!.toFixed(2) }}</title>
				</circle>
			</template>
			<text v-else :x="(LEFT + width - RIGHT) / 2" :y="y(50) + 4" text-anchor="middle" font-size="12.5" fill="#9ca3af">No scores in these months</text>
		</svg>
	</div>
</template>

<script lang="ts">
// Counts across instances, so each gets a gradient id of its own
let count = 0
</script>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

const HEIGHT = 168
const LEFT = 36
const RIGHT = 16
const TOP = 8
const BOTTOM = 22
const TICKS = [0, 25, 50, 75, 100]

/** Scores of 0 to 100 over the months, as a line with dots and a light fill under it. A month
 * without a score keeps its label but has no dot, so the line does not dip to 0 for it. */
const props = defineProps<{ points: { label: string; value: number | null }[]; label: string }>()

// Gradients need ids of their own when two charts share a page
const id = `trend-${++count}`
// The chart is drawn to the width its card has
const box = ref<HTMLElement | null>(null)
const width = ref(600)
let observer: ResizeObserver | undefined
onMounted(() => {
	observer = new ResizeObserver(([entry]) => (width.value = Math.max(240, entry.contentRect.width)))
	observer.observe(box.value!)
})
onBeforeUnmount(() => observer?.disconnect())

const y = (value: number) => TOP + (1 - Math.min(100, Math.max(0, value)) / 100) * (HEIGHT - TOP - BOTTOM)
const points = computed(() => {
	const span = width.value - LEFT - RIGHT
	const step = props.points.length > 1 ? span / (props.points.length - 1) : 0
	return props.points.map((point, index) => ({
		label: point.label,
		value: point.value,
		x: props.points.length > 1 ? LEFT + index * step : LEFT + span / 2,
		y: point.value === null ? null : y(point.value),
	}))
})
const scored = computed(() => points.value.filter((point) => point.y !== null))
const line = computed(() => scored.value.map((p) => `${p.x.toFixed(1)},${p.y!.toFixed(1)}`).join(" "))
const area = computed(() => {
	const first = scored.value[0]
	const last = scored.value[scored.value.length - 1]
	return `M${first.x.toFixed(1)},${y(0)} L${line.value.split(" ").join(" L")} L${last.x.toFixed(1)},${y(0)} Z`
})
</script>
