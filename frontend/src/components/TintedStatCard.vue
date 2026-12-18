<template>
	<component
		:is="clickable ? 'button' : 'div'"
		:type="clickable ? 'button' : undefined"
		:aria-pressed="clickable ? active : undefined"
		class="flex min-w-0 items-center gap-2.5 rounded-[8px] px-3 py-2 text-left transition-[filter,box-shadow]"
		:class="[clickable ? 'hover:brightness-[0.97]' : '', active ? 'shadow-[inset_0_0_0_2px_var(--card-accent)]' : '']"
		:style="{ background: 'var(--pms-wash)', '--card-accent': palette.accent }"
		@click="clickable && $emit('click')"
	>
		<span class="flex size-7 shrink-0 items-center justify-center rounded-[6px]" :style="{ background: palette.accent, color: palette.iconColor }" aria-hidden="true">
			<span class="size-4" :class="icon || palette.icon" />
		</span>
		<span class="flex min-w-0 flex-1 flex-col">
			<span class="flex items-center gap-2">
				<span class="truncate text-[11.5px] font-semibold text-ch-ink-2" :title="label">{{ label }}</span>
				<span
					v-if="change !== null && change !== undefined && !loading"
					class="ml-auto shrink-0 text-[11.5px] font-semibold tabular-nums"
					:style="{ color: neutralChange || change >= 0 ? 'var(--pms-slate)' : 'var(--pms-ink)' }"
					title="Against the previous cycle"
				>
					{{ change >= 0 ? "↑" : "↓" }} {{ Math.abs(change).toFixed(1) }}%
				</span>
			</span>
			<span class="truncate text-[15px] font-bold leading-[1.3] tabular-nums text-ch-ink" :title="loading ? undefined : `${value}`">{{ loading ? "—" : value }}</span>
			<span v-if="sub && !loading" class="truncate text-[11px] text-ch-ink-3" :title="sub">{{ sub }}</span>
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
// Shades of the dashboards' palette (style.css), on one blue-grey wash: the darker the tile,
// the more a figure asks for attention. The variables turn over with the dark theme.
const INK = { accent: "var(--pms-ink)", iconColor: "var(--pms-paper)" }
const SLATE = { accent: "var(--pms-slate)", iconColor: "var(--pms-paper)" }
const STEEL = { accent: "var(--pms-steel)", iconColor: "#ffffff" }
const MIST = { accent: "var(--pms-mist)", iconColor: "var(--pms-ink)" }
const PALETTE: Record<Color, { accent: string; iconColor: string; icon: string }> = {
	red: { ...INK, icon: "lucide-circle-alert" },
	amber: { ...SLATE, icon: "lucide-clock" },
	blue: { ...SLATE, icon: "lucide-info" },
	purple: { ...INK, icon: "lucide-sparkles" },
	slate: { ...SLATE, icon: "lucide-hash" },
	green: { ...STEEL, icon: "lucide-circle-check" },
	teal: { ...STEEL, icon: "lucide-wallet" },
	gray: { ...MIST, icon: "lucide-circle-minus" },
}
const palette = computed(() => PALETTE[props.color || props.tone || "slate"])
</script>
