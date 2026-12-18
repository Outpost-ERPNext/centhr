<template>
	<div class="flex flex-col gap-3">
		<div class="grid grid-cols-2 gap-2 px-5 sm:grid-cols-4 xl:grid-cols-8">
			<TintedStatCard v-for="kpi in kpis" :key="kpi.label" compact :label="kpi.label" :value="kpi.value" :tone="kpi.tone" :color="kpi.color" :icon="kpi.icon" :loading="loading" />
		</div>

		<div v-if="loading && !rows.length" class="py-16 text-center text-sm text-ch-ink-3">Loading…</div>
		<div v-else-if="!rows.length" class="py-16 text-center text-sm text-ch-ink-3">No employees match these filters</div>
		<div v-else class="max-h-[70vh] overflow-auto px-5">
			<table class="border-separate border-spacing-0 text-[12.5px]">
				<thead>
					<tr>
						<th class="sticky left-0 top-0 z-[3] min-w-[220px] border-b border-ch-line bg-ch-bg px-2 py-2 text-left font-normal text-ch-ink-3">Employee</th>
						<th
							v-for="d in dates"
							:key="d.date"
							class="sticky top-0 z-[2] min-w-[34px] border-b border-ch-line px-0.5 py-1 text-center font-normal"
							:class="d.is_off_for_all ? 'bg-ch-weekend text-ch-ink-4' : 'bg-ch-bg text-ch-ink-3'"
						>
							<div class="text-[11px]">{{ d.weekday.slice(0, 2) }}</div>
							<div class="tabular-nums">{{ Number(d.date.slice(8)) }}</div>
						</th>
						<th v-for="total in TOTALS" :key="total.key" class="sticky top-0 z-[2] border-b border-ch-line bg-ch-bg px-2 text-center font-normal text-ch-ink-3" :title="total.title">
							{{ total.label }}
						</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in rows" :key="row.name">
						<td class="sticky left-0 z-[1] border-b border-ch-line bg-ch-bg px-2 py-1.5">
							<EmployeeCell :employee="row.name" :name="row.employee_name" :detail="[row.name, row.department].filter(Boolean).join(' · ')" />
						</td>
						<td v-for="d in dates" :key="d.date" class="border-b border-ch-line px-0.5 py-1 text-center" :class="row.days[d.date]?.code === 'WO' ? 'bg-ch-weekend' : ''">
							<button
								v-if="row.days[d.date] && row.days[d.date].code !== 'WO'"
								type="button"
								class="inline-flex h-5 min-w-7 items-center justify-center rounded-[5px] px-1 text-[10.5px] font-semibold"
								:class="[TONE_CLASSES[CODES[row.days[d.date].code]?.tone || 'gray'], row.days[d.date].mismatch ? 'outline outline-2 outline-[var(--ch-amber-ink)]' : '']"
								:title="title(row.days[d.date])"
								@click="emit('open-day', row, d.date, row.days[d.date])"
							>
								{{ row.days[d.date].code }}
							</button>
							<span v-else-if="row.days[d.date]" class="text-[10.5px] text-ch-ink-4" title="Holiday or weekly off">WO</span>
						</td>
						<td v-for="total in TOTALS" :key="total.key" class="border-b border-ch-line px-2 text-center tabular-nums" :class="total.key === 'percent' ? 'font-medium' : ''">
							{{ total.key === "percent" ? `${formatNumber(row.totals.percent)}%` : formatNumber(row.totals[total.key]) }}
						</td>
					</tr>
				</tbody>
			</table>
		</div>

		<div class="flex flex-wrap items-center gap-3 px-5 text-[12px] text-ch-ink-3">
			<span v-for="(meta, code) in CODES" :key="code" class="flex items-center gap-1.5">
				<span class="inline-flex h-4 min-w-6 items-center justify-center rounded-[4px] px-1 text-[10px] font-semibold" :class="code === 'WO' ? 'bg-ch-weekend' : TONE_CLASSES[meta.tone]">{{ code }}</span>
				{{ meta.label }}
			</span>
			<span class="flex items-center gap-1.5">
				<span class="inline-flex h-4 w-6 rounded-[4px] outline outline-2 outline-[var(--ch-amber-ink)]" />
				Checked in, attendance missing or Absent
			</span>
		</div>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import EmployeeCell from "./EmployeeCell.vue"
import type { AttendanceRegister, RegisterDay } from "@/data/payrollDashboard"
import { formatNumber } from "@/utils/format"
import type { Tone } from "@/utils/status"

type Row = AttendanceRegister["rows"][number]

/** The cycle as a day grid: a code per employee and date, the totals of each employee, and a strip of
 * the totals of everyone shown. A day with attendance or a gap opens its dates on a click. */
const props = defineProps<{ rows: Row[]; dates: AttendanceRegister["dates"]; loading?: boolean }>()
const emit = defineEmits<{ "open-day": [row: Row, date: string, day: RegisterDay] }>()

const CODES: Record<string, { label: string; tone: Tone }> = {
	P: { label: "Present", tone: "green" },
	WFH: { label: "Work from home", tone: "blue" },
	HD: { label: "Half day", tone: "amber" },
	L: { label: "Paid leave", tone: "blue" },
	LWP: { label: "Leave without pay", tone: "amber" },
	A: { label: "Absent", tone: "red" },
	PLA: { label: "Leave awaiting approval", tone: "blue" },
	ARR: { label: "Attendance request pending", tone: "gray" },
	"-": { label: "Unmarked", tone: "gray" },
	WO: { label: "Holiday or weekly off", tone: "gray" },
}
const TONE_CLASSES: Record<string, string> = {
	green: "bg-ch-green-bg text-ch-green-ink",
	blue: "bg-ch-blue-bg text-ch-blue-ink",
	amber: "bg-ch-amber-bg text-ch-amber-ink",
	red: "bg-ch-red-bg text-ch-red-ink",
	gray: "bg-ch-subtle text-ch-ink-3",
}
const TOTALS: { key: keyof Row["totals"]; label: string; title: string }[] = [
	{ key: "present", label: "P", title: "Present" },
	{ key: "absent", label: "A", title: "Absent" },
	{ key: "half_day", label: "HD", title: "Half day" },
	{ key: "paid_leave", label: "L", title: "Paid leave" },
	{ key: "unpaid_leave", label: "LWP", title: "Leave without pay" },
	{ key: "holidays", label: "WO", title: "Holidays and weekly offs" },
	{ key: "percent", label: "%", title: "Paid days as a share of working days" },
]

const sum = (key: keyof Row["totals"]) => props.rows.reduce((total, row) => total + (Number(row.totals[key]) || 0), 0)
const kpis = computed<{ label: string; value: string; tone?: Tone; icon: string; color?: "purple" }[]>(() => [
	{ label: "Headcount", value: formatNumber(props.rows.length), color: "purple", icon: "lucide-users" },
	{ label: "Average attendance", value: props.rows.length ? `${formatNumber(sum("percent") / props.rows.length, 1)}%` : "—", tone: "green", icon: "lucide-percent" },
	{ label: "Present", value: formatNumber(sum("present") + sum("work_from_home")), tone: "green", icon: "lucide-calendar-check" },
	{ label: "Absent", value: formatNumber(sum("absent")), tone: "red", icon: "lucide-calendar-x" },
	{ label: "Half day", value: formatNumber(sum("half_day")), tone: "amber", icon: "lucide-clock-4" },
	{ label: "Leave", value: formatNumber(sum("paid_leave") + sum("unpaid_leave")), tone: "blue", icon: "lucide-plane" },
	{ label: "Unmarked", value: formatNumber(sum("unmarked")), tone: "amber", icon: "lucide-circle-help" },
	{ label: "Off", value: formatNumber(sum("holidays")), tone: "gray", icon: "lucide-sun" },
])

function title(day: RegisterDay) {
	const label = CODES[day.code]?.label || day.code
	return day.mismatch ? `${label}: checked in, attendance missing or Absent` : label
}
</script>
