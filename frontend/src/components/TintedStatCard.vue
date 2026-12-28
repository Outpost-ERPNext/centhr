<template>
	<component
		:is="clickable ? 'button' : 'div'"
		:type="clickable ? 'button' : undefined"
		:aria-pressed="clickable ? active : undefined"
		class="flex min-w-0 items-center gap-2.5 rounded-[8px] px-3 py-2 text-left transition-[filter,box-shadow]"
		:class="[
			clickable ? 'hover:brightness-[0.97]' : '',
			active ? 'shadow-[inset_0_0_0_2px_var(--card-accent)]' : outlined ? 'shadow-[inset_0_0_0_1px_#e4e2ef]' : '',
		]"
		:style="{ background: outlined ? (active ? '#f4f3f8' : '#ffffff') : palette.tint, '--card-accent': palette.accent }"
		@click="clickable && $emit('click')"
	>
		<span
			class="flex size-7 shrink-0 items-center justify-center rounded-[6px]"
			:style="outlined ? { background: palette.tint, color: palette.accent } : { background: palette.accent, color: '#ffffff' }"
			aria-hidden="true"
		>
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
			<span
				class="truncate text-[15px] font-bold leading-[1.3] tabular-nums"
				:style="{ color: outlined ? STATUS_INK[tone || 'slate'] : '#111827' }"
				:title="loading ? undefined : `${value}`"
			>
				{{ loading ? "—" : value }}
			</span>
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
	/** White with a lavender edge, the figure coloured by its tone: for a row of checks, such as the audit. */
	outlined?: boolean
}>()
defineEmits<{ click: [] }>()

type Color = Tone | "purple" | "teal" | "slate"
// One colour for the dashboards, #9c99b8 (style.css); only a problem breaks out, in a soft rose.
// Hex, so the card reads the same in the dark theme.
const PRIMARY = { tint: "#f4f3f8", accent: "#9c99b8" }
const PROBLEM = { tint: "#fbeff2", accent: "#d68fa3" }
const PALETTE: Record<Color, { tint: string; accent: string; icon: string }> = {
	blue: { ...PRIMARY, icon: "lucide-info" },
	green: { ...PRIMARY, icon: "lucide-circle-check" },
	amber: { ...PRIMARY, icon: "lucide-clock" },
	red: { ...PROBLEM, icon: "lucide-circle-alert" },
	gray: { ...PRIMARY, icon: "lucide-circle-minus" },
	purple: { ...PRIMARY, icon: "lucide-sparkles" },
	teal: { ...PRIMARY, icon: "lucide-wallet" },
	slate: { ...PRIMARY, icon: "lucide-hash" },
}
// An outlined card says pass or fail in its figure: green passes, amber needs a look, rose stops payroll
const STATUS_INK: Record<Color, string> = {
	green: "#2f855a",
	amber: "#b7791f",
	red: "#a3445f",
	blue: "#4f4b72",
	gray: "#6b7280",
	purple: "#4f4b72",
	teal: "#4f4b72",
	slate: "#111827",
}
const palette = computed(() => PALETTE[props.color || props.tone || "slate"])
</script>
