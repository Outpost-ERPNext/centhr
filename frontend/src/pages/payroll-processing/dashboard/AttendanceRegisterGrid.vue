<template>
	<div class="flex flex-col gap-3">
		<div v-if="loading && !rows.length" class="py-16 text-center text-sm text-ch-ink-3">Loading…</div>
		<div v-else-if="!rows.length" class="py-16 text-center text-sm text-ch-ink-3">No employees match these filters</div>
		<div v-else class="mx-5 max-h-[70vh] overflow-auto rounded-5 border border-ch-line" :class="loading ? 'opacity-60' : ''">
			<table class="w-full border-separate border-spacing-0 text-[13px]">
				<thead>
					<tr>
						<th class="left-0 z-[3] w-[150px] min-w-[150px] pl-4 pr-2 text-left" :class="HEAD">Employee</th>
						<th class="z-[2] w-[180px] min-w-[180px] border-r px-2 text-left md:left-[150px] md:z-[3]" :class="HEAD">Employee name</th>
						<th class="z-[2] min-w-[200px] px-3 text-left" :class="HEAD">Department</th>
						<th v-for="d in dates" :key="d.date" class="z-[2] min-w-[38px] px-0.5 text-center" :class="HEAD">
							<div class="font-medium tabular-nums" :class="d.is_off_for_all ? 'text-ch-ink-4' : 'text-ch-ink'">{{ d.date.slice(8) }}</div>
							<div class="mt-1 text-[11px]" :class="d.is_off_for_all ? 'text-ch-ink-4' : ''">{{ d.weekday }}</div>
						</th>
						<th v-for="total in TOTALS" :key="total.key" class="z-[2] min-w-[44px] px-2 text-center" :class="HEAD" :title="total.title">{{ total.label }}</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in rows" :key="row.name" class="group">
						<td class="sticky left-0 z-[1] py-2 pl-4 pr-2" :class="CELL">
							<div class="flex items-center gap-2">
								<span class="flex size-7 shrink-0 items-center justify-center rounded-full bg-[#9c99b8] text-[10.5px] font-semibold text-white" aria-hidden="true">
									{{ initials(row.employee_name) }}
								</span>
								<span class="truncate tabular-nums text-ch-ink-2" :title="row.name">{{ row.name }}</span>
							</div>
						</td>
						<td class="max-w-[180px] border-r px-2 md:sticky md:left-[150px] md:z-[1]" :class="CELL">
							<EmployeeCell :employee="row.name" :name="row.employee_name" />
						</td>
						<td class="max-w-[240px] truncate px-3 text-ch-ink-3" :class="CELL" :title="row.department || undefined">{{ row.department || "—" }}</td>
						<td v-for="d in dates" :key="d.date" class="px-0.5 text-center" :class="CELL">
							<component
								:is="opens(row.days[d.date]) ? 'button' : 'span'"
								v-if="row.days[d.date]"
								:type="opens(row.days[d.date]) ? 'button' : undefined"
								:class="[CHIP, CODES[row.days[d.date].code]?.chip, row.days[d.date].mismatch ? MISMATCH : '', opens(row.days[d.date]) ? 'hover:brightness-95' : '']"
								:title="title(row.days[d.date], d.date)"
								@click="opens(row.days[d.date]) && emit('open-day', row, d.date, row.days[d.date])"
							>
								{{ row.days[d.date].code }}
							</component>
						</td>
						<td v-for="total in TOTALS" :key="total.key" class="px-2 text-center tabular-nums" :class="[CELL, total.key === 'percent' ? 'font-medium text-ch-ink' : 'text-ch-ink-2']">
							{{ total.key === "percent" ? `${formatNumber(row.totals.percent)}%` : formatNumber(row.totals[total.key]) }}
						</td>
					</tr>
				</tbody>
			</table>
		</div>

		<div class="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 text-[12px] text-ch-ink-3">
			<span v-for="(meta, code) in CODES" :key="code" class="flex items-center gap-1.5"><span :class="[CHIP, meta.chip]">{{ code }}</span> {{ meta.label }}</span>
			<span class="flex items-center gap-1.5"><span :class="[CHIP, MISMATCH]" /> Checked in, attendance missing or Absent</span>
		</div>
	</div>
</template>

<script setup lang="ts">
import EmployeeCell from "./EmployeeCell.vue"
import type { AttendanceRegister, RegisterDay } from "@/data/payrollDashboard"
import { formatDate, formatNumber } from "@/utils/format"

type Row = AttendanceRegister["rows"][number]

/** The cycle as a day grid: a code per employee and date, then the totals of each employee. A day with
 * attendance or a gap opens its dates on a click. */
defineProps<{ rows: Row[]; dates: AttendanceRegister["dates"]; loading?: boolean }>()
const emit = defineEmits<{ "open-day": [row: Row, date: string, day: RegisterDay] }>()

const HEAD = "sticky top-0 border-b border-ch-line bg-ch-subtle py-2 font-normal text-ch-ink-3"
const CELL = "border-b border-ch-line bg-ch-bg group-hover:bg-ch-hover"
const CHIP = "inline-flex h-7 min-w-[30px] items-center justify-center rounded-[6px] border px-1 text-[11px] font-semibold"
const MISMATCH = "outline outline-2 outline-[var(--ch-amber-dot)]"
// The dashboards' lavender and rose, as on their cards (TintedStatCard): days worked are lavender, leave a
// deeper one, and an absence rose. Hex, so the grid reads the same in the dark theme.
const LEAVE = "border-[#9c99b8] bg-[#9c99b8] text-white"
const PENDING = "border-dashed border-[#9c99b8] bg-white text-[#4f4b72]"
const REDUCED = "border-[#f0dcae] bg-[#fcf1d9] text-[#8a5800]"
const CODES: Record<string, { label: string; chip: string }> = {
	P: { label: "Present", chip: "border-[#d5d2e4] bg-[#f4f3f8] text-[#4f4b72]" },
	WFH: { label: "Work from home", chip: "border-[#d5d2e4] bg-[#e4e2ef] text-[#4f4b72]" },
	HD: { label: "Half day", chip: REDUCED },
	L: { label: "Paid leave", chip: LEAVE },
	LWP: { label: "Leave without pay", chip: REDUCED },
	A: { label: "Absent", chip: "border-[#eec5d0] bg-[#fbeff2] text-[#a3445f]" },
	PLA: { label: "Leave awaiting approval", chip: PENDING },
	ARR: { label: "Attendance request pending", chip: PENDING },
	"-": { label: "Unmarked", chip: "border-dashed border-ch-line-2 text-ch-ink-4" },
	H: { label: "Holiday or weekly off", chip: "border-transparent bg-ch-subtle text-ch-ink-4" },
}
const TOTALS: { key: keyof Row["totals"]; label: string; title: string }[] = [
	{ key: "present", label: "P", title: "Present" },
	{ key: "absent", label: "A", title: "Absent" },
	{ key: "half_day", label: "HD", title: "Half day" },
	{ key: "paid_leave", label: "L", title: "Paid leave" },
	{ key: "unpaid_leave", label: "LWP", title: "Leave without pay" },
	{ key: "holidays", label: "H", title: "Holidays and weekly offs" },
	{ key: "percent", label: "%", title: "Paid days as a share of working days" },
]

/** A holiday has nothing to open, unless someone worked on it. */
const opens = (day?: RegisterDay) => !!day && day.code !== "H"

function title(day: RegisterDay, date: string) {
	const label = `${formatDate(date)}: ${CODES[day.code]?.label || day.code}`
	return day.mismatch ? `${label}. Checked in, attendance missing or Absent` : label
}

function initials(name: string) {
	const words = name.split(/\s+/).filter((word) => /^\p{L}/u.test(word))
	return `${words[0]?.[0] || ""}${words[1]?.[0] || ""}`.toUpperCase()
}
</script>
