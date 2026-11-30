<template>
	<div class="flex min-w-[170px] flex-1 basis-[180px] flex-col gap-1.5 rounded-[10px] px-4 py-3.5" :style="{ background: tint }">
		<div class="flex items-center gap-2.5">
			<span class="flex size-[34px] shrink-0 items-center justify-center rounded-[8px] text-white" :style="{ background: accent }">
				<span class="size-4" :class="icon" />
			</span>
			<span class="truncate text-[12.5px] font-semibold text-[#4b5563]">{{ title }}</span>
		</div>
		<div class="truncate text-[22px] font-bold leading-[1.15] text-[#111827]" :title="value">{{ loading ? "—" : value }}</div>
		<div class="truncate text-[12px]" :style="{ color: SUB_COLORS[subTone || 'plain'] }" :title="sub">{{ loading ? "" : sub }}</div>
		<!-- The space stays on a card without a trend, so the cards of a row line up -->
		<Sparkline v-if="trend" :values="series || []" :color="accent" />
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
	/** Keep room for a trend line; `series` draws it. */
	trend?: boolean
	series?: (number | null)[]
	loading?: boolean
}>()
</script>
