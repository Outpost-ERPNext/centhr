<template>
	<!-- One strip: the average on indigo, a colour for each count, the top performer on gold -->
	<section
		class="grid overflow-hidden rounded-[18px] border border-ch-line bg-ch-surface shadow-[0_1px_3px_rgba(16,24,40,0.05)] lg:grid-cols-[minmax(250px,1.1fr)_minmax(0,3fr)_minmax(220px,1.1fr)]"
		:class="{ 'opacity-60': loading }"
	>
		<div class="flex items-center gap-4 px-5 py-4" style="background: linear-gradient(135deg, var(--dash-tint), var(--dash-tint-2))">
			<ScoreRing :value="score.value" :size="84" :thickness="8" :colors="['var(--dash-accent)', 'var(--dash-accent-2)']" track="rgba(99, 102, 241, 0.14)">
				<span class="text-[22px] font-bold leading-none tabular-nums" style="color: var(--dash-ink)">{{ shownScore }}</span>
			</ScoreRing>
			<div class="min-w-0">
				<p class="text-[11.5px] font-semibold uppercase tracking-[0.12em]" style="color: var(--dash-accent)">{{ score.label }}</p>
				<p class="mt-1 text-[15px] font-semibold leading-5 text-ch-ink">{{ score.band }}</p>
				<p class="mt-1 text-[12.5px] text-ch-ink-3">{{ score.note }}</p>
			</div>
		</div>

		<dl class="grid grid-cols-2 sm:grid-cols-4">
			<div v-for="(stat, index) in stats" :key="stat.label" class="flex flex-col justify-between gap-2 px-4 py-4" :class="{ 'border-l border-ch-line': index > 0 }">
				<dt class="flex items-center gap-2 text-[12.5px] font-medium text-ch-ink-3">
					<span class="flex size-6 items-center justify-center rounded-[7px]" :style="{ background: tone(index).tint, color: tone(index).ink }" aria-hidden="true">
						<span :class="stat.icon" class="size-3.5" />
					</span>
					{{ stat.label }}
				</dt>
				<dd class="text-[26px] font-bold leading-none tabular-nums text-ch-ink">{{ stat.value }}</dd>
				<div>
					<div v-if="stat.progress !== undefined" class="mb-1.5 h-1.5 overflow-hidden rounded-full" :style="{ background: tone(index).tint }">
						<div class="h-full rounded-full transition-[width] duration-700" :style="{ width: `${Math.min(100, stat.progress)}%`, background: tone(index).solid }" />
					</div>
					<p class="text-[12px] text-ch-ink-3">{{ stat.sub }}</p>
				</div>
			</div>
		</dl>

		<div class="flex items-center gap-3 px-5 py-4" style="background: linear-gradient(135deg, var(--band-average-tint), var(--band-poor-tint))">
			<template v-if="top">
				<PersonAvatar class="ring-[3px] ring-[#f59e0b]" :name="top.name" :size="48" />
				<div class="min-w-0">
					<p class="flex items-center gap-1 text-[11.5px] font-semibold uppercase tracking-[0.12em]" style="color: var(--band-average-ink)">
						<span class="lucide-trophy size-3.5" aria-hidden="true" />Top performer
					</p>
					<p class="truncate text-[15px] font-semibold leading-5 text-ch-ink" :title="top.name">{{ top.name }}</p>
					<p class="text-[12.5px] text-ch-ink-3"><span class="font-semibold tabular-nums text-ch-ink">{{ top.score }}</span> · {{ top.code }}</p>
				</div>
			</template>
			<p v-else class="text-[13px] text-ch-ink-3">No top performer yet</p>
		</div>
	</section>
</template>

<script setup lang="ts">
import { computed } from "vue"
import PersonAvatar from "./PersonAvatar.vue"
import ScoreRing from "./ScoreRing.vue"

export type PulseStat = { label: string; value: string; sub: string; icon: string; progress?: number }

const props = defineProps<{
	score: { value: number | null | undefined; label: string; band: string; note: string }
	stats: PulseStat[]
	top: { name: string; code: string; score: string } | null
	loading?: boolean
}>()

const shownScore = computed(() => (props.score.value === null || props.score.value === undefined ? "—" : props.score.value.toFixed(1)))

// A colour for each count, so each reads apart from its neighbour. Red is left out: it would
// read as a bad figure.
const band = (name: string) => ({ solid: `var(--band-${name})`, tint: `var(--band-${name}-tint)`, ink: `var(--band-${name}-ink)` })
const TONES = [band("good"), band("excellent"), band("average"), { solid: "var(--dash-accent-2)", tint: "var(--dash-tint-2)", ink: "var(--dash-ink)" }]
const tone = (index: number) => TONES[index % TONES.length]
</script>
