<template>
	<div class="grid grid-cols-1 gap-2 lg:grid-cols-[minmax(150px,0.7fr)_2fr_2fr]">
		<div class="flex flex-col justify-center rounded-5 border border-ch-line bg-ch-surface px-3 py-2">
			<span class="text-[12px] font-medium text-ch-ink-3">Employees in the reco</span>
			<span class="text-[15px] font-semibold tabular-nums text-ch-ink">{{ formatNumber(summary.employees) }}</span>
			<span class="truncate text-[11.5px] text-ch-ink-3">{{ summary.matched_journals }} of {{ summary.journals }} journals matched</span>
		</div>
		<div v-for="group in groups" :key="group.title" class="rounded-5 border border-ch-line bg-ch-surface px-3 py-2">
			<div class="text-[12px] font-semibold text-ch-ink">{{ group.title }}</div>
			<div class="mt-1 grid grid-cols-3 gap-2">
				<div v-for="item in group.items" :key="item.label" class="min-w-0 rounded-4" :class="item.tone ? `bg-ch-${item.tone}-bg px-2` : ''">
					<div class="truncate text-[11.5px] text-ch-ink-3" :title="item.label">{{ item.label }}</div>
					<div class="truncate text-[14px] font-semibold tabular-nums" :class="item.tone ? `text-ch-${item.tone}-ink` : 'text-ch-ink'" :title="money(item.value)">{{ money(item.value) }}</div>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { formatCurrency, formatNumber } from "@/utils/format"
import type { Tone } from "@/utils/status"

/** The salary register against the journals, for earnings and for deductions. */
const props = defineProps<{ summary: Record<string, any>; currency?: string }>()

const money = (value: number) => formatCurrency(value, props.currency)
const variance = (value: number): Tone => (Math.abs(value) < 1 ? "green" : "red")
const groups = computed<{ title: string; items: { label: string; value: number; tone?: Tone }[] }[]>(() => {
	const s = props.summary
	return [
		{
			title: "Earnings",
			items: [
				{ label: "Salary earnings", value: s.register_earnings },
				{ label: "Journal expense (GL)", value: s.gl_earnings },
				{ label: "Earnings variance", value: s.earnings_variance, tone: variance(s.earnings_variance) },
			],
		},
		{
			title: "Deductions",
			items: [
				{ label: "Salary deductions", value: s.register_deductions },
				{ label: "Journal provisions (GL)", value: s.gl_deductions },
				{ label: "Deductions variance", value: s.deductions_variance, tone: variance(s.deductions_variance) },
			],
		},
	]
})
</script>
