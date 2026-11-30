<template>
	<svg class="mt-1 block h-[30px] w-full" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">
		<template v-if="points.length > 1">
			<path :d="area" :fill="color" opacity="0.15" />
			<polyline :points="line" fill="none" :stroke="color" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
		</template>
	</svg>
</template>

<script setup lang="ts">
import { computed } from "vue"

const PADDING = 3
const HEIGHT = 30
const WIDTH = 100

/** A small trend line along the bottom of a stat card. A missing value counts as 0. */
const props = defineProps<{ values: (number | null)[]; color: string }>()

const points = computed(() => {
	const values = props.values.map((value) => value ?? 0)
	const low = Math.min(...values)
	const span = Math.max(...values) - low || 1
	return values.map((value, index) => ({
		x: values.length > 1 ? (index / (values.length - 1)) * WIDTH : 0,
		y: HEIGHT - PADDING - ((value - low) / span) * (HEIGHT - 2 * PADDING),
	}))
})
const line = computed(() => points.value.map((p) => `${p.x.toFixed(2)},${p.y.toFixed(2)}`).join(" "))
const area = computed(() => `M0,${HEIGHT} L${line.value.split(" ").join(" L")} L${WIDTH},${HEIGHT} Z`)
</script>
