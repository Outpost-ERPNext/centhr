<template>
	<Dialog bare :open="!!row" size="xl" @update:open="(value: boolean) => !value && $emit('close')">
		<div v-if="row" class="text-[13px]">
			<header class="relative bg-black px-6 pb-12 pt-6 text-white">
				<button type="button" class="absolute right-3 top-3 flex size-8 items-center justify-center rounded-full text-[#b0bec5] hover:bg-white/10 hover:text-white" aria-label="Close" @click="$emit('close')">
					<span class="lucide-x size-4" />
				</button>
				<div class="relative flex items-center gap-4">
					<PersonAvatar class="ring-4 ring-[#455a64]" :name="row.employee_name" :size="64" />
					<div class="min-w-0">
						<p class="text-[11.5px] font-semibold uppercase tracking-[0.08em] text-[#b0bec5]">Employee score details</p>
						<h2 class="truncate text-[22px] font-bold leading-7">{{ row.employee_name }}</h2>
						<p class="truncate text-[#b0bec5]">{{ [row.designation, row.department].filter(Boolean).join(" · ") || "—" }}</p>
					</div>
					<span class="ml-auto hidden shrink-0 rounded-full bg-[#455a64] px-3 py-1 text-[12px] font-semibold tabular-nums text-white sm:inline">{{ row.employee }}</span>
				</div>
			</header>

			<!-- The three scores sit over the edge of the band -->
			<div class="relative -mt-8 grid grid-cols-3 gap-3 px-6">
				<!-- The overall score is the slate card: the one the others add up to -->
				<div
					v-for="score in scores"
					:key="score.label"
					class="flex flex-col items-center rounded-[14px] px-2 pb-3 pt-4 shadow-[0_6px_16px_-10px_rgba(16,24,40,0.3)]"
					:class="score.main ? 'bg-[#455a64] text-white' : 'border border-ch-line bg-ch-surface text-ch-ink'"
				>
					<ScoreRing
						:value="score.value"
						:size="score.main ? 92 : 80"
						:thickness="score.main ? 9 : 7"
						:colors="score.main ? ['#ffffff'] : score.value === null ? undefined : ringColors(overallBand(score.value).label)"
						:track="score.main ? 'rgba(176, 190, 197, 0.35)' : undefined"
					>
						<span class="font-extrabold tabular-nums" :class="score.main ? 'text-[22px]' : 'text-[18px]'">{{ score.value === null ? "—" : Math.round(score.value) }}</span>
					</ScoreRing>
					<p class="mt-2 text-[12.5px] font-semibold">{{ score.label }}</p>
					<p class="text-[11.5px]" :class="score.main ? 'text-[#d5dee2]' : 'text-ch-ink-3'">{{ score.note }}</p>
				</div>
			</div>

			<dl class="mx-6 mt-4 divide-y divide-ch-line rounded-[12px] bg-ch-subtle px-4">
				<div class="flex items-center justify-between gap-3 py-2.5">
					<dt class="text-ch-ink-3">Overall remark</dt>
					<dd>
						<span v-if="row.overall_remark" class="rounded-full px-2.5 py-0.5 text-[12px] font-semibold" :style="remarkPill(row.overall_remark, row.overall_score)">{{ row.overall_remark }}</span>
						<span v-else class="text-ch-ink-3">Not scored yet</span>
					</dd>
				</div>
				<div class="flex items-center justify-between gap-3 py-2.5">
					<dt class="text-ch-ink-3">360 reviews in</dt>
					<dd class="flex items-center gap-2 font-medium text-ch-ink">
						<span class="h-1.5 w-24 overflow-hidden rounded-full bg-ch-line">
							<span class="block h-full rounded-full" style="background: var(--pms-slate)" :style="{ width: `${reviewShare}%` }" />
						</span>
						{{ row.reviews_done }} of {{ row.reviews_total }}
					</dd>
				</div>
			</dl>

			<footer class="flex justify-end gap-2 px-6 pb-5 pt-4">
				<Button icon-left="lucide-chart-column" label="KPI results" @click="$emit('kpi-results', row)" />
				<Button variant="solid" icon-left="lucide-user" label="Open employee" @click="$emit('employee', row)" />
			</footer>
		</div>
	</Dialog>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { Button, Dialog } from "frappe-ui"
import type { OverallScoreRow } from "@/data/pms"
import { overallBand, remarkPill, ringColors } from "@/utils/scoreBands"
import PersonAvatar from "../dashboard/PersonAvatar.vue"
import ScoreRing from "../dashboard/ScoreRing.vue"

/** One employee's KPI, 360 and overall scores, as rings under a black band with who they are. */
const props = defineProps<{ row: OverallScoreRow | null }>()
defineEmits<{ close: []; employee: [row: OverallScoreRow]; "kpi-results": [row: OverallScoreRow] }>()

const scores = computed(() => {
	const row = props.row!
	return [
		{ label: "KPI score", value: row.kpi_score, note: band(row.kpi_score) },
		{ label: "Overall score", value: row.overall_score, note: band(row.overall_score), main: true },
		{ label: "360 score", value: row.review_score, note: row.reviews_done < row.reviews_total ? "Some reviews missing" : band(row.review_score) },
	]
})
const band = (score: number | null) => (score === null ? "Not scored yet" : overallBand(score).label)
const reviewShare = computed(() => (props.row?.reviews_total ? (props.row.reviews_done / props.row.reviews_total) * 100 : 0))
</script>
