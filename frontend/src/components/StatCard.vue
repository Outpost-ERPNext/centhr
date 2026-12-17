<template>
	<component
		:is="clickable ? 'button' : 'div'"
		:type="clickable ? 'button' : undefined"
		:aria-pressed="clickable ? active : undefined"
		class="flex min-w-0 items-start rounded-5 border bg-ch-surface text-left transition-colors"
		:class="[
			compact ? 'px-3 py-2' : 'gap-3 px-4 py-3',
			active ? 'border-ch-primary shadow-[inset_0_0_0_1px_var(--ch-primary)]' : 'border-ch-line',
			clickable ? 'hover:bg-ch-hover' : '',
		]"
		@click="clickable && $emit('click')"
	>
		<span
			v-if="icon && !compact"
			class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-4"
			:class="tone ? `bg-ch-${tone}-bg text-ch-${tone}-ink` : 'bg-ch-subtle text-ch-ink-3'"
			aria-hidden="true"
		>
			<span class="size-4" :class="icon" />
		</span>
		<span class="flex min-w-0 flex-1 flex-col" :class="compact ? 'gap-0.5' : 'gap-1'">
			<span class="flex items-center gap-2">
				<span
					class="truncate font-medium"
					:class="compact ? 'text-[12px] text-ch-ink-3' : ['text-[11.5px] uppercase tracking-wide', tone ? `text-ch-${tone}-ink` : 'text-ch-ink-3']"
					:title="compact ? label : undefined"
				>
					{{ label }}
				</span>
				<span
					v-if="change !== null && change !== undefined"
					class="ml-auto shrink-0 text-[12px] font-medium tabular-nums"
					:class="neutralChange ? 'text-ch-ink-2' : change >= 0 ? 'text-ch-green-ink' : 'text-ch-red-ink'"
					:title="'Against the previous cycle'"
				>
					{{ change >= 0 ? "↑" : "↓" }} {{ Math.abs(change).toFixed(1) }}%
				</span>
			</span>
			<!-- A compact card keeps its note on the line of the figure -->
			<span class="flex min-w-0" :class="compact ? 'flex-wrap items-baseline gap-x-2' : 'flex-col gap-1'">
				<span class="truncate font-semibold tabular-nums" :class="[compact ? 'text-[15px]' : 'text-[20px]', tone ? `text-ch-${tone}-ink` : 'text-ch-ink']" :title="loading ? undefined : `${value}`">
					<!-- It has no room for the icon tile either, so the icon sits in front of the figure -->
					<span v-if="icon && compact" class="mr-1.5 inline-block size-3.5 align-[-2px]" :class="icon" aria-hidden="true" />{{ loading ? "—" : value }}
				</span>
				<span v-if="sub && !loading" class="truncate text-ch-ink-3" :class="compact ? 'text-[11.5px]' : 'text-[12px]'" :title="sub">{{ sub }}</span>
			</span>
		</span>
	</component>
</template>

<script setup lang="ts">
import type { Tone } from "@/utils/status"

/** A figure with its label; clickable cards act as filters. */
defineProps<{
	label: string
	value: string | number
	tone?: Tone
	/** A Lucide icon class, such as "lucide-wallet"; shown in the card's tone. */
	icon?: string
	sub?: string
	change?: number | null
	/** For a figure whose rise is neither good nor bad, such as deductions. */
	neutralChange?: boolean
	active?: boolean
	clickable?: boolean
	/** A shorter card, for a tab that shows many of them. */
	compact?: boolean
	loading?: boolean
}>()
defineEmits<{ click: [] }>()
</script>
