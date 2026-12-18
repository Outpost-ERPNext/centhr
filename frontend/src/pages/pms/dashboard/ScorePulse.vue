<template>
	<!-- One strip: the average on black, the counts on paper, the top performer on slate.
	     The black and slate ends stay so in the dark theme: they anchor the palette. -->
	<section class="grid overflow-hidden shadow-[0_1px_3px_rgba(16,24,40,0.05)] rounded-[18px] border border-ch-line bg-ch-surface lg:grid-cols-[minmax(250px,1.1fr)_minmax(0,3fr)_minmax(220px,1.1fr)]" :class="{ 'opacity-60': loading }">
		<div class="flex items-center gap-4 bg-black px-5 py-4 text-white">
			<ScoreRing :value="score.value" :size="84" :thickness="7" :colors="['#ffffff']" track="rgba(176, 190, 197, 0.28)">
				<span class="text-[22px] font-bold leading-none tabular-nums">{{ shownScore }}</span>
			</ScoreRing>
			<div class="min-w-0">
				<p class="text-[11.5px] font-semibold uppercase tracking-[0.12em] text-[#b0bec5]">{{ score.label }}</p>
				<p class="mt-1 text-[15px] font-semibold leading-5">{{ score.band }}</p>
				<p class="mt-1 text-[12.5px] text-[#b0bec5]">{{ score.note }}</p>
			</div>
		</div>

		<dl class="grid grid-cols-2 sm:grid-cols-4">
			<div v-for="(stat, index) in stats" :key="stat.label" class="flex flex-col justify-between gap-2 px-4 py-4" :class="{ 'border-l border-ch-line': index > 0 }">
				<dt class="flex items-center gap-1.5 text-[12.5px] font-medium text-ch-ink-3">
					<span :class="stat.icon" class="size-3.5" aria-hidden="true" />{{ stat.label }}
				</dt>
				<dd class="text-[26px] font-bold leading-none tabular-nums" style="color: var(--pms-ink)">{{ stat.value }}</dd>
				<div>
					<div v-if="stat.progress !== undefined" class="mb-1.5 h-1 overflow-hidden rounded-full" style="background: var(--pms-wash)">
						<div class="h-full rounded-full transition-[width] duration-700" :style="{ width: `${Math.min(100, stat.progress)}%`, background: 'var(--pms-steel)' }" />
					</div>
					<p class="text-[12px] text-ch-ink-3">{{ stat.sub }}</p>
				</div>
			</div>
		</dl>

		<div class="flex items-center gap-3 bg-[#455a64] px-5 py-4 text-white">
			<template v-if="top">
				<span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-white text-[16px] font-bold text-[#455a64]">{{ initials(top.name) }}</span>
				<div class="min-w-0">
					<p class="flex items-center gap-1 text-[11.5px] font-semibold uppercase tracking-[0.12em] text-[#b0bec5]">
						<span class="lucide-trophy size-3.5" aria-hidden="true" />Top performer
					</p>
					<p class="truncate text-[15px] font-semibold leading-5" :title="top.name">{{ top.name }}</p>
					<p class="text-[12.5px] text-[#d5dee2]"><span class="font-semibold text-white tabular-nums">{{ top.score }}</span> · {{ top.code }}</p>
				</div>
			</template>
			<p v-else class="text-[13px] text-[#d5dee2]">No top performer yet</p>
		</div>
	</section>
</template>

<script setup lang="ts">
import { computed } from "vue"
import ScoreRing from "./ScoreRing.vue"

export type PulseStat = { label: string; value: string; sub: string; icon: string; progress?: number }

const props = defineProps<{
	score: { value: number | null | undefined; label: string; band: string; note: string }
	stats: PulseStat[]
	top: { name: string; code: string; score: string } | null
	loading?: boolean
}>()

const shownScore = computed(() => (props.score.value === null || props.score.value === undefined ? "—" : props.score.value.toFixed(1)))

function initials(name: string) {
	return name.split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0].toUpperCase()).join("")
}
</script>
