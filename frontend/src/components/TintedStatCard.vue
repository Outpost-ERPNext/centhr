<template>
	<component
		:is="clickable ? 'button' : 'div'"
		:type="clickable ? 'button' : undefined"
		:aria-pressed="clickable ? active : undefined"
		class="flex min-w-0 items-center gap-2.5 rounded-[8px] px-3 py-2 text-left transition-[filter,box-shadow]"
		:class="[clickable ? 'hover:brightness-[0.97]' : '', active ? 'shadow-[inset_0_0_0_2px_var(--card-accent)]' : '']"
		:style="{ background: palette.tint, '--card-accent': palette.accent }"
		@click="clickable && $emit('click')"
	>
		<span class="flex size-7 shrink-0 items-center justify-center rounded-[6px] text-white" :style="{ background: palette.accent }" aria-hidden="true">
			<span class="size-4" :class="icon || palette.icon" />
		</span>
		<span class="flex min-w-0 flex-1 flex-col">
			<span class="flex items-center gap-2">
				<span class="truncate text-[11.5px] font-semibold text-[#4b5563]" :title="label">{{ label }}</span>
				<span
					v-if="change !== null && change !== undefined && !loading"
					class="ml-auto shrink-0 text-[11.5px] font-semibold tabular-nums"
					:style="{ color: neutralChange ? '#4b5563' : change >= 0 ? '#16a34a' : '#dc2626' }"
					title="Against the previous cycle"
				>
					{{ change >= 0 ? "↑" : "↓" }} {{ Math.abs(change).toFixed(1) }}%
				</span>
			</span>
			<span class="truncate text-[15px] font-bold leading-[1.3] tabular-nums text-[#111827]" :title="loading ? undefined : `${value}`">{{ loading ? "—" : value }}</span>
			<span v-if="sub && !loading" class="truncate text-[11px] text-[#6b7280]" :title="sub">{{ sub }}</span>
		</span>
	</component>
</template>

<script setup lang="ts">
import { computed } from "vue"
import type { Tone } from "@/utils/status"

/** The tinted figure card of the dashboards: a coloured icon tile, the label, the figure and a note.
 * It takes the props of StatCard, so a page can switch between the two. Clickable cards act as filters. */
const props = defineProps<{
	label: string
	value: string | number
	tone?: Tone
	/** A colour other than the tone's, for a figure that is neither good nor bad. */
	color?: Color
	/** A Lucide icon class; each colour has one of its own otherwise. */
	icon?: string
	sub?: string
	change?: number | null
	/** For a figure whose rise is neither good nor bad, such as deductions. */
	neutralChange?: boolean
	active?: boolean
	clickable?: boolean
	/** Accepted for StatCard's sake; tinted cards are always compact. */
	compact?: boolean
	loading?: boolean
}>()
defineEmits<{ click: [] }>()

type Color = Tone | "purple" | "teal" | "slate"
// The colours of the PMS dashboard cards; hex so the card reads the same in the dark theme
const PALETTE: Record<Color, { tint: string; accent: string; icon: string }> = {
	blue: { tint: "#eaf2ff", accent: "#2563eb", icon: "lucide-info" },
	green: { tint: "#eafaf0", accent: "#16a34a", icon: "lucide-circle-check" },
	amber: { tint: "#fff6e5", accent: "#ea8a0c", icon: "lucide-clock" },
	red: { tint: "#fdeeee", accent: "#dc2626", icon: "lucide-circle-alert" },
	gray: { tint: "#f2f4f7", accent: "#6b7280", icon: "lucide-circle-minus" },
	purple: { tint: "#f3efff", accent: "#7c3aed", icon: "lucide-sparkles" },
	teal: { tint: "#e8f7f6", accent: "#0d9488", icon: "lucide-wallet" },
	slate: { tint: "#eef2f7", accent: "#475569", icon: "lucide-hash" },
}
const palette = computed(() => PALETTE[props.color || props.tone || "slate"])
</script>
