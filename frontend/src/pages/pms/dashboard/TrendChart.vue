<template>
	<div ref="box" class="w-full">
		<svg :width="width" :height="HEIGHT" role="img" :aria-label="`${label} per month`">
			<g v-for="tick in TICKS" :key="tick">
				<line :x1="LEFT" :x2="width - RIGHT" :y1="y(tick)" :y2="y(tick)" stroke="#eef0f2" />
				<text :x="LEFT - 8" :y="y(tick) + 4" text-anchor="end" font-size="11" fill="#6b7280">{{ tick }}</text>
			</g>
			<template v-if="points.length">
				<path :d="area" fill="#2563eb" opacity="0.12" />
				<polyline :points="line" fill="none" stroke="#2563eb" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
				<g v-for="point in points" :key="point.label">
					<circle :cx="point.x" :cy="point.y" r="4" fill="#2563eb" stroke="#fff" stroke-width="1.5">
						<title>{{ point.label }}: {{ point.value.toFixed(2) }}</title>
					</circle>
					<text :x="point.x" :y="HEIGHT - 8" text-anchor="middle" font-size="11" fill="#6b7280">{{ point.label }}</text>
				</g>
			</template>
		</svg>
	</div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

const HEIGHT = 240
const LEFT = 36
const RIGHT = 16
const TOP = 12
const BOTTOM = 30
const TICKS = [0, 25, 50, 75, 100]

/** Scores of 0 to 100 over the months, as a line with dots and a light fill under it. A month
 * without a score is drawn at 0. */
const props = defineProps<{ points: { label: string; value: number | null }[]; label: string }>()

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
		value: point.value ?? 0,
		x: props.points.length > 1 ? LEFT + index * step : LEFT + span / 2,
		y: y(point.value ?? 0),
	}))
})
const line = computed(() => points.value.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "))
const area = computed(() => {
	const first = points.value[0]
	const last = points.value[points.value.length - 1]
	return `M${first.x.toFixed(1)},${y(0)} L${line.value.split(" ").join(" L")} L${last.x.toFixed(1)},${y(0)} Z`
})
</script>
