<template>
	<section class="flex flex-col rounded-5 border border-ch-line bg-ch-surface p-4">
		<div class="mb-1 flex items-baseline justify-between gap-2">
			<h2 class="text-[14px] font-medium text-ch-ink">{{ title }}</h2>
			<span v-if="subtitle" class="truncate text-[12.5px] text-ch-ink-3">{{ subtitle }}</span>
		</div>

		<!-- A legend only when a bar has more than one segment -->
		<div v-if="legend?.length" class="mb-2 flex flex-wrap gap-x-3 gap-y-1 text-[12px] text-ch-ink-2">
			<span v-for="item in legend" :key="item.label" class="flex items-center gap-1.5">
				<span class="size-2.5 rounded-[3px]" :style="segmentStyle(item)" />
				{{ item.label }}
			</span>
		</div>

		<div v-if="loading" class="flex flex-col gap-3 py-2">
			<div v-for="n in 4" :key="n" class="h-3 animate-pulse rounded-1 bg-ch-subtle" :style="{ width: `${90 - n * 15}%` }" />
		</div>
		<p v-else-if="!rows.length" class="py-6 text-center text-[13px] text-ch-ink-3">{{ emptyMessage }}</p>
		<div v-else class="mt-2 flex flex-col gap-2.5" role="table" :aria-label="title">
			<component
				:is="row.route ? RouterLink : 'div'"
				v-for="row in rows"
				:key="row.label"
				:to="row.route"
				role="row"
				class="group grid grid-cols-[minmax(80px,140px)_1fr_auto] items-center gap-3 text-[13px]"
			>
				<span role="rowheader" class="truncate text-ch-ink-2 group-hover:text-ch-ink" :title="row.label">
					{{ row.label }}
				</span>
				<div class="flex h-3 min-w-0 gap-[2px]" role="cell">
					<div
						v-for="segment in row.segments.filter((s) => s.value > 0)"
						:key="segment.label"
						class="h-full first:rounded-l-[4px] last:rounded-r-[4px]"
						:style="{ ...segmentStyle(segment), width: `${(segment.value / scaleOf(row)) * 100}%` }"
						:title="`${row.label} · ${segment.label}: ${segment.display ?? segment.value}`"
					/>
				</div>
				<span role="cell" class="text-right tabular-nums text-ch-ink">{{ row.display ?? totalOf(row) }}</span>
			</component>
		</div>
	</section>
</template>

<script setup lang="ts">
import { RouterLink } from "vue-router"
import type { Tone } from "@/utils/status"

export interface BarSegment {
	label: string
	value: number
	/** Text for the hover title; the number itself when left out. */
	display?: string
	tone?: Tone
	/** Drawn as an outlined empty part, for "not done yet". */
	hollow?: boolean
}

export interface BarRow {
	label: string
	segments: BarSegment[]
	/** Text at the end of the bar; the segments' total when left out. */
	display?: string
	route?: string
	/** Rows with the same scale group share one full width; for amounts in different currencies. */
	scaleGroup?: string
}

/** Horizontal bars, one per row, stacked when a row has more than one segment. */
const props = withDefaults(
	defineProps<{
		title: string
		subtitle?: string
		rows: BarRow[]
		legend?: { label: string; tone?: Tone; hollow?: boolean }[]
		loading?: boolean
		emptyMessage?: string
	}>(),
	{ emptyMessage: "No data yet." }
)

const totalOf = (row: BarRow) => row.segments.reduce((sum, s) => sum + s.value, 0)

function scaleOf(row: BarRow): number {
	const peers = props.rows.filter((r) => (r.scaleGroup ?? "") === (row.scaleGroup ?? ""))
	return Math.max(1, ...peers.map(totalOf))
}

function segmentStyle(segment: { tone?: Tone; hollow?: boolean }) {
	if (segment.hollow) return { boxShadow: "inset 0 0 0 1px var(--ch-line-2)", background: "var(--ch-subtle)" }
	return { background: `var(--ch-${segment.tone || "blue"}-dot)` }
}
</script>
