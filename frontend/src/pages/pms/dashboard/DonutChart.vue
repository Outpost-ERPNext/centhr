<template>
	<div class="flex flex-wrap items-center justify-center gap-x-6 gap-y-3">
		<div class="relative flex shrink-0 justify-center">
			<svg :width="SIZE" :height="SIZE" :viewBox="`0 0 ${SIZE} ${SIZE}`" role="img" :aria-label="`${total} in total`">
				<!-- The ring is always there, so an empty month still reads as a chart -->
				<circle :cx="CENTER" :cy="CENTER" :r="RADIUS" fill="none" stroke="var(--ch-subtle)" :stroke-width="THICKNESS" />
				<circle
					v-for="arc in arcs"
					:key="arc.label"
					:cx="CENTER"
					:cy="CENTER"
					:r="RADIUS"
					fill="none"
					:style="{ stroke: arc.color }"
					:stroke-width="THICKNESS"
					:stroke-dasharray="`${Math.max(0, arc.length - GAP)} ${CIRCUMFERENCE - Math.max(0, arc.length - GAP)}`"
					:stroke-dashoffset="-arc.start"
					:transform="`rotate(-90 ${CENTER} ${CENTER})`"
				>
					<title>{{ arc.label }}: {{ arc.count }}</title>
				</circle>
			</svg>
			<div class="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 text-center">
				<div class="text-[28px] font-extrabold leading-none tracking-[-0.02em] text-ch-ink tabular-nums">{{ total }}</div>
				<div class="mt-1 text-[11px] font-semibold uppercase tracking-[0.1em] text-ch-ink-3">Scored</div>
			</div>
		</div>
		<div class="flex min-w-[210px] flex-1 flex-col gap-2.5">
			<div v-for="slice in slices" :key="slice.label" class="text-[12.5px]">
				<div class="flex items-center">
					<span class="mr-2 size-2.5 shrink-0 rounded-[3px]" :style="{ background: slice.color }" />
					<span class="flex-1 text-ch-ink-2">{{ slice.label }}</span>
					<span class="font-bold tabular-nums text-ch-ink">{{ slice.count }}</span>
					<span class="ml-1.5 w-12 text-right tabular-nums text-ch-ink-3">{{ share(slice.count) }}%</span>
				</div>
				<div class="mt-1 h-1.5 overflow-hidden rounded-full bg-ch-subtle">
					<div class="h-full rounded-full transition-[width] duration-700" :style="{ width: `${share(slice.count)}%`, background: slice.color }" />
				</div>
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"

const SIZE = 150
const CENTER = SIZE / 2
const THICKNESS = 18
const RADIUS = (SIZE - THICKNESS) / 2 - 2
const CIRCUMFERENCE = 2 * Math.PI * RADIUS
// A sliver of space between the slices
const GAP = 3

/** Counts as a ring, with the total in its middle and, beside it, each count with its share as a bar. */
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
			const arc = { ...slice, start, length: total.value === slice.count ? length + GAP : length }
			start += length
			return arc
		})
})
</script>
