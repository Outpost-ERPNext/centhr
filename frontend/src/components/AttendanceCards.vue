<template>
	<!-- A card with a click filters the view; click it again to clear. shrink-0: inside a flex column
	     (the register) the grid would otherwise be squeezed and its second row of cards clipped -->
	<div
		class="grid shrink-0 overflow-hidden rounded-5 border border-ch-line"
		:class="compact ? 'grid-cols-[repeat(auto-fill,minmax(132px,1fr))]' : 'grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 2xl:grid-cols-10'"
	>
		<component
			:is="card.onClick ? 'button' : 'div'"
			v-for="card in cards"
			:key="card.key"
			class="flex min-w-0 flex-col overflow-hidden border-b border-r border-ch-line text-left"
			:class="[compact ? 'gap-0 px-2.5 py-1.5' : 'gap-0.5 px-3.5 py-3', card.onClick ? 'hover:bg-ch-hover' : '', card.active ? 'bg-ch-subtle' : '']"
			:aria-pressed="card.onClick ? card.active : undefined"
			:title="compact ? `${card.title} · ${card.sub}` : card.title"
			@click="card.onClick?.()"
		>
			<span class="flex h-4 min-w-0 items-center gap-1.5 leading-4 text-ch-ink-3" :class="compact ? 'text-[11.5px]' : 'text-[12.5px]'">
				<span
					v-if="card.code"
					class="inline-flex h-4 min-w-6 shrink-0 items-center justify-center rounded-[4px] px-1 text-[10px] font-semibold"
					:style="{ background: `var(--ch-${card.tone}-bg)`, color: `var(--ch-${card.tone}-ink)` }"
				>{{ card.code }}</span>
				<span v-else-if="card.tone" class="size-2 shrink-0 rounded-full" :style="{ background: `var(--ch-${card.tone}-dot)` }" />
				<span v-else class="size-3.5 shrink-0" :class="card.icon" />
				<span class="min-w-0 truncate">{{ card.label }}</span>
				<span v-if="card.active" class="lucide-check ml-auto size-3.5 shrink-0 text-ch-ink" />
			</span>
			<span class="truncate font-semibold tabular-nums text-ch-ink" :class="compact ? 'text-[15px] leading-5' : 'text-[22px] leading-8'">
				{{ card.value ?? "—" }}
			</span>
			<span v-if="!compact" class="truncate text-[11.5px] leading-4 text-ch-ink-3">{{ card.sub }}</span>
		</component>
	</div>
</template>

<script setup lang="ts">
import type { AttendanceCard } from "@/data/attendanceSummary"

/** compact: smaller cards without the subtitle (it shows on hover), for the register above its grid. */
defineProps<{ cards: AttendanceCard[]; compact?: boolean }>()
</script>
