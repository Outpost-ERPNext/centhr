<template>
	<div class="flex flex-wrap items-center justify-center gap-x-6 gap-y-3 py-1">
		<div class="relative flex shrink-0 justify-center">
			<svg :width="SIZE" :height="SIZE" :viewBox="`0 0 ${SIZE} ${SIZE}`" role="img" :aria-label="`${total} in total`">
				<!-- The ring is always there, so an empty month still reads as a chart -->
				<circle :cx="CENTER" :cy="CENTER" :r="RADIUS" fill="none" stroke="#eef0f2" :stroke-width="THICKNESS" />
				<circle
					v-for="arc in arcs"
					:key="arc.label"
					:cx="CENTER"
					:cy="CENTER"
					:r="RADIUS"
					fill="none"
					:stroke="arc.color"
					:stroke-width="THICKNESS"
					:stroke-dasharray="`${arc.length} ${CIRCUMFERENCE - arc.length}`"
					:stroke-dashoffset="-arc.start"
					:transform="`rotate(-90 ${CENTER} ${CENTER})`"
				>
					<title>{{ arc.label }}: {{ arc.count }}</title>
				</circle>
			</svg>
			<div class="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-center">
				<div class="text-[20px] font-bold leading-tight text-ch-ink">{{ total }}</div>
				<div class="text-[11px] text-ch-ink-3">Total</div>
			</div>
		</div>
		<div class="flex min-w-[190px] flex-1 flex-col gap-2">
			<div v-for="slice in slices" :key="slice.label" class="flex items-center text-[12.5px] text-ch-ink-2">
				<span class="mr-2 size-[9px] shrink-0 rounded-full" :style="{ background: slice.color }" />
				<span class="flex-1">{{ slice.label }}</span>
				<span class="ml-1.5 font-semibold tabular-nums">{{ slice.count }} ({{ share(slice.count) }}%)</span>
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"

const SIZE = 150
const CENTER = SIZE / 2
const THICKNESS = 22
const RADIUS = (SIZE - THICKNESS) / 2 - 2
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

/** Counts as a ring, with the total in its middle and, beside it, a legend that gives each count and share. */
const props = defineProps<{ slices: { label: string; count: number; color: string }[] }>()

const total = computed(() => props.slices.reduce((sum, slice) => sum + slice.count, 0))
const share = (count: number) => (total.value ? (count / total.value) * 100 : 0).toFixed(1)
/** Each slice with a count, as a stroke of the ring that starts where the one before ends. */
const arcs = computed(() => {
	let start = 0
	return props.slices
		.filter((slice) => slice.count > 0)
		.map((slice) => {
			const length = (slice.count / total.value) * CIRCUMFERENCE
			const arc = { ...slice, start, length }
			start += length
			return arc
		})
})
</script>
