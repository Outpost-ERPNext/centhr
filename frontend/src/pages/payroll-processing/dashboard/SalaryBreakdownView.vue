<template>
	<div class="flex flex-col gap-3">
		<div class="flex flex-wrap items-center gap-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-2 text-[13px]">
			<span class="lucide-calendar-days size-4 shrink-0 text-ch-ink-3" aria-hidden="true" />
			<div class="w-36"><DatePicker v-model="range.from" :format="pickerDateFormat()" size="sm" placeholder="From" aria-label="Breakdown from" /></div>
			<span class="text-ch-ink-3">to</span>
			<div class="w-36"><DatePicker v-model="range.to" :format="pickerDateFormat()" size="sm" placeholder="To" aria-label="Breakdown to" /></div>
			<Button v-if="custom" size="sm" icon-left="lucide-undo-2" label="Reset to cycle" @click="reset" />
			<SegmentedTabs v-model="grouping" :tabs="GROUPINGS" />
			<div class="w-52">
				<LinkField v-model="department" doctype="Department" placeholder="All departments" :filters="scope.company ? { company: scope.company } : undefined" />
			</div>
			<div class="relative w-52">
				<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
				<input
					v-model="search"
					type="search"
					placeholder="Search employee"
					aria-label="Search employee"
					class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
				/>
			</div>
			<div class="ml-auto flex items-center gap-2">
				<template v-if="grouping === 'dept_employee'">
					<Button size="sm" label="Expand all" @click="expandAll" />
					<Button size="sm" label="Collapse all" @click="collapsed = new Set(groups.map((g) => g.department))" />
				</template>
				<Button size="sm" variant="solid" icon-left="lucide-file-spreadsheet" label="Export Excel" :disabled="!hasRows" :loading="exporting" @click="exportSheet" />
			</div>
		</div>

		<div class="grid grid-cols-2 gap-2 lg:grid-cols-5">
			<StatCard compact label="Headcount" :value="formatNumber(totals.headcount)" sub="Employees with a submitted slip" :loading="loading" />
			<StatCard compact label="Total CTC" :value="money(totals.ctc)" tone="blue" :loading="loading" />
			<StatCard compact label="Gross pay" :value="money(totals.gross_pay)" :loading="loading" />
			<StatCard compact label="Deductions" :value="money(totals.deductions)" tone="amber" :loading="loading" />
			<StatCard compact label="Net pay" :value="money(totals.net_pay)" tone="green" :loading="loading" />
		</div>

		<p v-if="error" class="rounded-4 bg-ch-red-bg px-3 py-2 text-[13px] text-ch-red-ink" role="alert">{{ error }}</p>
		<div class="max-h-[65vh] overflow-auto rounded-5 border border-ch-line bg-ch-surface" :class="loading ? 'opacity-60' : ''">
			<table class="w-max min-w-full border-separate border-spacing-0 text-[13px]">
				<thead class="sticky top-0 z-[2] bg-ch-subtle text-ch-ink-3">
					<tr>
						<th rowspan="2" class="sticky left-0 z-[3] w-[260px] min-w-[260px] border-b border-ch-line bg-ch-subtle px-3 py-2 text-left font-normal">
							{{ grouping === "employee" ? "Employee" : "Department / Employee" }}
						</th>
						<th rowspan="2" class="sticky left-[260px] z-[3] w-[120px] min-w-[120px] border-b border-r border-ch-line bg-ch-subtle px-3 py-2 text-left font-normal">
							{{ grouping === "employee" ? "Department" : "Employees" }}
						</th>
						<th v-for="month in months" :key="month.key" colspan="4" class="border-b border-r border-ch-line px-3 py-1.5 text-center font-medium text-ch-ink">
							{{ month.label }}
						</th>
					</tr>
					<tr>
						<template v-for="month in months" :key="month.key">
							<th
								v-for="(figure, index) in FIGURES"
								:key="figure.key"
								class="min-w-[110px] border-b border-ch-line px-3 py-1.5 text-right font-normal"
								:class="index === 3 ? 'border-r' : ''"
							>
								{{ figure.label }}
							</th>
						</template>
					</tr>
				</thead>
				<tbody>
					<template v-if="grouping === 'employee'">
						<tr v-for="row in employees" :key="row.employee" class="hover:bg-ch-hover">
							<td class="sticky left-0 z-[1] border-b border-ch-line bg-ch-surface px-3 py-1.5">
								<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" />
							</td>
							<td class="sticky left-[260px] z-[1] truncate border-b border-r border-ch-line bg-ch-surface px-3 py-1.5 text-ch-ink-2">{{ row.department }}</td>
							<FigureCells :months="months" :figures="row.months" :money="money" />
						</tr>
					</template>
					<template v-else>
						<template v-for="group in groups" :key="group.department">
							<tr
								class="font-medium"
								:class="grouping === 'dept_employee' ? 'cursor-pointer hover:bg-ch-hover' : 'hover:bg-ch-hover'"
								:aria-expanded="grouping === 'dept_employee' ? !collapsed.has(group.department) : undefined"
								@click="grouping === 'dept_employee' && toggle(group.department)"
							>
								<td class="sticky left-0 z-[1] border-b border-ch-line bg-ch-surface px-3 py-2 text-ch-ink">
									<span class="flex items-center gap-1.5">
										<span
											v-if="grouping === 'dept_employee'"
											class="lucide-chevron-right size-3.5 shrink-0 text-ch-ink-3 transition-transform"
											:class="collapsed.has(group.department) ? '' : 'rotate-90'"
											aria-hidden="true"
										/>
										<span class="truncate">{{ group.department }}</span>
									</span>
								</td>
								<td class="sticky left-[260px] z-[1] border-b border-r border-ch-line bg-ch-surface px-3 py-2">
									<span class="rounded-full bg-ch-subtle px-2 text-[12px] tabular-nums text-ch-ink-2">{{ group.employee_count }}</span>
								</td>
								<FigureCells :months="months" :figures="group.months" :money="money" />
							</tr>
							<template v-if="grouping === 'dept_employee' && !collapsed.has(group.department)">
								<tr v-for="row in group.employees" :key="row.employee" class="text-ch-ink-2 hover:bg-ch-hover">
									<td class="sticky left-0 z-[1] border-b border-ch-line bg-ch-surface py-1.5 pl-8 pr-3">
										<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" />
									</td>
									<td class="sticky left-[260px] z-[1] border-b border-r border-ch-line bg-ch-surface px-3 py-1.5 text-ch-ink-3">—</td>
									<FigureCells :months="months" :figures="row.months" :money="money" />
								</tr>
							</template>
						</template>
					</template>
					<tr v-if="!loading && !hasRows">
						<td :colspan="months.length * 4 + 2" class="px-3 py-12 text-left text-ch-ink-3">
							<span class="sticky left-0 flex max-w-[560px] flex-col items-center gap-2 text-center">
								<span class="lucide-table size-6 text-ch-ink-4" aria-hidden="true" />
								{{ search ? "No employee matches the search" : "No submitted salary slips for these dates and filters" }}
							</span>
						</td>
					</tr>
				</tbody>
				<tfoot v-if="hasRows" class="sticky bottom-0 z-[2] bg-ch-subtle font-semibold text-ch-ink">
					<tr>
						<td class="sticky left-0 z-[3] border-t border-ch-line bg-ch-subtle px-3 py-2 uppercase tracking-wide">{{ search ? "Total shown" : "Grand total" }}</td>
						<td class="sticky left-[260px] z-[3] border-r border-t border-ch-line bg-ch-subtle px-3 py-2 tabular-nums">{{ totals.headcount }}</td>
						<FigureCells :months="months" :figures="totals.months" :money="money" footer />
					</tr>
				</tfoot>
			</table>
		</div>
		<p class="text-[12.5px] text-ch-ink-3">
			Submitted salary slips that overlap the dates, each in the month it ends in. CTC is the yearly cost to company of the salary structure assignment, or of the
			employee, over twelve months; without one, the assignment's base.
		</p>
	</div>
</template>

<script setup lang="ts">
import { computed, defineComponent, h, reactive, ref, watch, type PropType } from "vue"
import { Button, DatePicker } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import StatCard from "@/components/StatCard.vue"
import EmployeeCell from "./EmployeeCell.vue"
import { onDashboardRefresh, type Scope } from "@/data/payrollDashboard"
import {
	addFigures,
	blankFigures,
	exportSalaryBreakdown,
	getSalaryBreakdown,
	type BreakdownDepartment,
	type BreakdownFigures,
	type BreakdownGrouping,
	type SalaryBreakdown,
} from "@/data/salaryBreakdown"
import { formatCurrency, formatNumber, pickerDateFormat } from "@/utils/format"

/** Executive Salary Breakdown: CTC, gross, deductions and net pay month by month, by department and employee. */
const props = defineProps<{ scope: Scope }>()

const GROUPINGS: { label: string; value: BreakdownGrouping }[] = [
	{ label: "Department → Employee", value: "dept_employee" },
	{ label: "Department", value: "department" },
	{ label: "Employee", value: "employee" },
]
const FIGURES: { key: keyof BreakdownFigures; label: string; class: string }[] = [
	{ key: "ctc", label: "CTC", class: "text-ch-blue-ink" },
	{ key: "gross_pay", label: "Gross", class: "" },
	{ key: "deductions", label: "Deductions", class: "text-ch-amber-ink" },
	{ key: "net_pay", label: "Net", class: "text-ch-green-ink" },
]

/** The four figure cells of each month. */
const FigureCells = defineComponent({
	props: {
		months: { type: Array as PropType<{ key: string }[]>, required: true },
		figures: { type: Object as PropType<Record<string, BreakdownFigures>>, required: true },
		money: { type: Function as PropType<(value: number) => string>, required: true },
		footer: Boolean,
	},
	setup(cell) {
		return () =>
			cell.months.flatMap((month) =>
				FIGURES.map((figure, index) =>
					h(
						"td",
						{
							class: [
								"px-3 py-1.5 text-right tabular-nums",
								cell.footer ? "border-t border-ch-line" : "border-b border-ch-line",
								index === 3 ? "border-r" : "",
								figure.class,
							],
						},
						cell.money(cell.figures[month.key]?.[figure.key] || 0)
					)
				)
			)
	},
})

// The breakdown has dates of its own; it starts on the dashboard's cycle
const range = reactive({ from: props.scope.from, to: props.scope.to })
const custom = computed(() => range.from !== props.scope.from || range.to !== props.scope.to)
function reset() {
	Object.assign(range, { from: props.scope.from, to: props.scope.to })
}
watch(() => [props.scope.from, props.scope.to], reset)

const grouping = ref<BreakdownGrouping>("dept_employee")
const department = ref<string | null>(null)
const search = ref("")
const collapsed = ref(new Set<string>())
const expandAll = () => (collapsed.value = new Set())

const data = ref<SalaryBreakdown | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
let requestId = 0
const filters = () => ({ company: props.scope.company, from: range.from, to: range.to, department: department.value })
// The dashboard's Refresh loads it again too
const refreshed = onDashboardRefresh(load)

async function load() {
	if (!range.from || !range.to || range.from > range.to) return
	refreshed.done()
	const id = ++requestId
	loading.value = true
	error.value = null
	try {
		const result = await getSalaryBreakdown(filters())
		if (id !== requestId) return
		data.value = result
		expandAll()
	} catch (e: any) {
		if (id === requestId) error.value = e?.messages?.[0] || e?.message || "Could not load the breakdown"
	} finally {
		if (id === requestId) loading.value = false
	}
}
watch(() => [props.scope.company, range.from, range.to, department.value], load, { immediate: true })

const months = computed(() => data.value?.months || [])
const money = (value: number) => formatCurrency(value, data.value?.currency)

// The search is applied here, so the totals are those of the rows shown
const term = computed(() => search.value.trim().toLowerCase())
const matches = (row: { employee: string; employee_name: string }) =>
	!term.value || row.employee.toLowerCase().includes(term.value) || (row.employee_name || "").toLowerCase().includes(term.value)
const groups = computed<BreakdownDepartment[]>(() => {
	const all = data.value?.department_groups || []
	if (!term.value) return all
	return all
		.map((group) => {
			const employees = group.employees.filter(matches)
			const shown = { ...group, employees, employee_count: employees.length, months: {}, ...blankFigures() } as BreakdownDepartment
			employees.forEach((row) => addFigures(shown, row))
			return shown
		})
		.filter((group) => group.employees.length)
})
const employees = computed(() => (data.value?.employee_list || []).filter(matches))
const hasRows = computed(() => (grouping.value === "employee" ? employees.value.length : groups.value.length) > 0)
const totals = computed(() => {
	const total = { headcount: employees.value.length, months: {} as Record<string, BreakdownFigures>, ...blankFigures() }
	employees.value.forEach((row) => addFigures(total, row))
	return total
})
function toggle(name: string) {
	const next = new Set(collapsed.value)
	if (next.has(name)) next.delete(name)
	else next.add(name)
	collapsed.value = next
}

const exporting = ref(false)
async function exportSheet() {
	exporting.value = true
	try {
		await exportSalaryBreakdown({ ...filters(), employee: search.value }, grouping.value)
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}
</script>
