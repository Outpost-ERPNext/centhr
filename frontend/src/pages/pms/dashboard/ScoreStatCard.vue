<template>
	<div class="flex min-w-[150px] flex-1 basis-[160px] items-center gap-2 rounded-[8px] px-2.5 py-1.5" :style="{ background: tint }">
		<span class="flex size-6 shrink-0 items-center justify-center rounded-[6px] text-white" :style="{ background: accent }">
			<span class="size-3.5" :class="icon" />
		</span>
		<div class="min-w-0 flex-1">
			<div class="truncate text-[11.5px] font-semibold text-[#4b5563]" :title="title">{{ title }}</div>
			<div class="flex items-center gap-2">
				<span class="min-w-0 truncate text-[15px] font-bold leading-[1.25] text-[#111827]" :title="value">{{ loading ? "—" : value }}</span>
				<Sparkline v-if="trend && (series?.length || 0) > 1" class="!h-4 max-w-[70px] flex-1" :values="series!" :color="accent" />
			</div>
			<div class="truncate text-[11px]" :style="{ color: SUB_COLORS[subTone || 'plain'] }" :title="sub">{{ loading ? "" : sub }}</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import Sparkline from "./Sparkline.vue"

const SUB_COLORS = { plain: "#6b7280", up: "#16a34a", down: "#dc2626" }

/** A tinted figure card of the PMS dashboards: icon tile, title, value and a line under it. */
defineProps<{
	title: string
	value: string
	sub?: string
	subTone?: keyof typeof SUB_COLORS
	icon: string
	tint: string
	accent: string
	/** Draw `series` as a trend line beside the value. */
	trend?: boolean
	series?: (number | null)[]
	loading?: boolean
}>()
</script>
