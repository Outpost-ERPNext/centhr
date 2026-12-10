<template>
	<div class="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2.5">
		<span v-for="item in days" :key="item.label" class="flex items-center gap-1.5">
			<span class="flex size-6 items-center justify-center rounded-full" :class="item.tone ? `bg-ch-${item.tone}-bg text-ch-${item.tone}-ink` : 'bg-ch-subtle text-ch-ink-3'" aria-hidden="true">
				<span class="size-3.5" :class="item.icon" />
			</span>
			<span class="text-[11.5px] font-medium uppercase tracking-wide text-ch-ink-3">{{ item.label }}</span>
			<b class="tabular-nums" :class="item.tone ? `text-ch-${item.tone}-ink` : 'text-ch-ink'">{{ formatNumber(item.value) }}</b>
		</span>
		<button
			v-if="irregular.length"
			type="button"
			class="flex items-center gap-1 rounded-full bg-ch-amber-bg px-2.5 py-0.5 text-[12px] font-medium text-ch-amber-ink hover:underline"
			:aria-expanded="showDays"
			@click="showDays = !showDays"
		>
			{{ irregular.length }} {{ irregular.length === 1 ? "day" : "days" }} not present · {{ showDays ? "Hide dates" : "View dates" }}
		</button>
		<span class="ml-auto text-[12.5px] tabular-nums text-ch-ink-3">{{ formatDateShort(slip.start_date) }} → {{ formatDateShort(slip.end_date) }}</span>
	</div>
	<div v-if="showDays && irregular.length" class="flex flex-col gap-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2.5">
		<div v-for="group in dayGroups" :key="group.label" class="flex flex-wrap items-center gap-1.5">
			<span class="mr-1 text-[11.5px] font-medium uppercase tracking-wide text-ch-ink-3">{{ group.label }}</span>
			<span
				v-for="day in group.days"
				:key="day.name"
				class="rounded-full px-2 py-0.5 text-[12px] tabular-nums"
				:class="group.absent ? 'bg-ch-red-bg text-ch-red-ink' : 'bg-ch-amber-bg text-ch-amber-ink'"
			>{{ formatDateShort(day.attendance_date) }}</span>
		</div>
	</div>

	<slot />

	<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
		<section v-for="part in parts" :key="part.title" class="flex flex-col overflow-hidden rounded-5 border border-ch-line bg-ch-surface">
			<header class="flex items-center gap-2 px-4 py-2.5" :class="`bg-ch-${part.tone}-bg text-ch-${part.tone}-ink`">
				<span class="size-4 shrink-0" :class="part.icon" aria-hidden="true" />
				<h4 class="text-[12px] font-semibold uppercase tracking-wide">{{ part.title }}</h4>
				<span class="text-[12px]">({{ part.lines.length }} {{ part.lines.length === 1 ? "item" : "items" }})</span>
				<span class="ml-auto font-semibold tabular-nums">{{ money(part.total) }}</span>
			</header>
			<dl class="max-h-60 flex-1 overflow-y-auto px-4">
				<div v-for="line in part.lines" :key="line.salary_component" class="flex items-center justify-between gap-3 border-b border-ch-line py-2 last:border-b-0">
					<dt class="flex min-w-0 items-center gap-1.5 text-ch-ink">
						<span class="truncate">{{ line.salary_component }}</span>
						<StatusBadge v-if="line.salary_component === slip.iou_component" pill tone="amber" status="Advance recovery" />
					</dt>
					<dd class="shrink-0 font-medium tabular-nums" :class="part.minus ? 'text-ch-amber-ink' : 'text-ch-ink'">{{ part.minus ? "−" : "" }}{{ money(line.amount) }}</dd>
				</div>
				<p v-if="!part.lines.length" class="py-3 text-ch-ink-3">None</p>
			</dl>
			<footer class="flex items-center justify-between gap-3 border-t border-ch-line bg-ch-subtle px-4 py-2.5">
				<span class="text-[11.5px] font-medium uppercase tracking-wide text-ch-ink-3">{{ part.totalLabel }}</span>
				<span class="text-[15px] font-semibold tabular-nums" :class="`text-ch-${part.tone}-ink`">{{ money(part.total) }}</span>
			</footer>
		</section>
	</div>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import StatusBadge from "@/components/StatusBadge.vue"
import type { SlipDetails } from "@/data/payrollDashboard"
import { formatCurrency, formatDateShort, formatNumber } from "@/utils/format"
import type { Tone } from "@/utils/status"

/** What a salary slip is made of: the days it pays, then its earnings and its deductions side by
 * side. The slot sits between the two, for what a page wants to say about the slip. */
const props = defineProps<{ slip: SlipDetails }>()

const money = (value: number) => formatCurrency(value, props.slip.currency)

// Days of the slip with attendance other than Present, by status and leave type
const showDays = ref(false)
const irregular = computed(() => props.slip.irregular_days || [])
const dayGroups = computed(() => {
	const groups = new Map<string, { label: string; absent: boolean; days: typeof irregular.value }>()
	for (const day of irregular.value) {
		const label = day.leave_type ? `${day.status} (${day.leave_type})` : day.status
		if (!groups.has(label)) groups.set(label, { label, absent: day.status === "Absent", days: [] })
		groups.get(label)!.days.push(day)
	}
	return [...groups.values()]
})

// Absence and unpaid leave are coloured only when there is some
const days = computed<{ label: string; value: number; icon: string; tone?: Tone }[]>(() => [
	{ label: "Work days", value: props.slip.total_working_days, icon: "lucide-calendar-days" },
	{ label: "Absent", value: props.slip.absent_days, icon: "lucide-ban", tone: props.slip.absent_days > 0 ? "red" : undefined },
	{ label: "LWP", value: props.slip.leave_without_pay, icon: "lucide-clock", tone: props.slip.leave_without_pay > 0 ? "amber" : undefined },
	{ label: "Paid days", value: props.slip.payment_days, icon: "lucide-circle-check", tone: "green" },
])
const parts = computed<{ title: string; icon: string; tone: Tone; minus?: boolean; lines: SlipDetails["earnings"]; totalLabel: string; total: number }[]>(() => [
	{ title: "Earnings", icon: "lucide-arrow-up", tone: "green", lines: props.slip.earnings, totalLabel: "Total gross earnings", total: props.slip.gross_pay },
	{ title: "Deductions", icon: "lucide-minus", tone: "amber", minus: true, lines: props.slip.deductions, totalLabel: "Total deductions", total: props.slip.total_deduction },
])
</script>
