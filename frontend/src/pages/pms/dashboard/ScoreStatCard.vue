<template>
	<div class="flex min-w-[160px] flex-1 basis-[170px] flex-col gap-1 rounded-[10px] px-3.5 py-2.5" :style="{ background: tint }">
		<div class="flex items-center gap-2">
			<span class="flex size-7 shrink-0 items-center justify-center rounded-[7px] text-white" :style="{ background: accent }">
				<span class="size-3.5" :class="icon" />
			</span>
			<span class="truncate text-[12px] font-semibold text-[#4b5563]">{{ title }}</span>
		</div>
		<div class="truncate text-[19px] font-bold leading-[1.2] text-[#111827]" :title="value">{{ loading ? "—" : value }}</div>
		<div class="truncate text-[11.5px]" :style="{ color: SUB_COLORS[subTone || 'plain'] }" :title="sub">{{ loading ? "" : sub }}</div>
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
