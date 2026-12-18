<template>
	<div class="flex flex-col gap-3">
		<div class="grid grid-cols-2 gap-2 lg:grid-cols-5">
			<TintedStatCard v-for="card in cards" :key="card.label" v-bind="card" :loading="loading" />
		</div>

		<!-- The filters, each under its label, with the table actions at the end of the same line -->
		<div class="flex flex-wrap items-end gap-x-3 gap-y-2 rounded-5 border border-ch-line bg-ch-surface px-4 py-3 text-[13px]">
			<div>
				<span :class="LABEL">Date range</span>
				<div class="flex items-center gap-1">
					<div class="w-[118px]"><DatePicker v-model="range.from" :format="pickerDateFormat()" size="sm" placeholder="From" aria-label="Breakdown from" /></div>
					<span class="px-0.5 text-ch-ink-3">to</span>
					<div class="w-[118px]"><DatePicker v-model="range.to" :format="pickerDateFormat()" size="sm" placeholder="To" aria-label="Breakdown to" /></div>
					<Button size="sm" icon="lucide-rotate-ccw" aria-label="Back to the cycle's dates" tooltip="Back to the dates of the cycle" :disabled="!custom" @click="reset" />
				</div>
			</div>
			<label class="block w-[190px]">
				<span :class="LABEL">Group by</span>
				<select
					v-model="grouping"
					class="h-7 w-full rounded-3 border-0 bg-ch-subtle py-0 pl-2 pr-7 text-[13px] text-ch-ink focus:ring-2 focus:ring-[var(--ch-line-2)]"
				>
					<option v-for="option in GROUPINGS" :key="option.value" :value="option.value">{{ option.label }}</option>
				</select>
			</label>
			<div class="w-44">
				<span :class="LABEL">Department</span>
				<LinkField v-model="department" doctype="Department" placeholder="All departments" :filters="scope.company ? { company: scope.company } : undefined" />
			</div>
			<label class="block min-w-[150px] max-w-[220px] flex-1">
				<span :class="LABEL">Employee</span>
				<span class="relative block">
					<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
					<input
						v-model="search"
						type="search"
						placeholder="Search employee…"
						class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
					/>
				</span>
			</label>
			<div class="ml-auto flex items-center gap-2">
				<Button
					v-if="grouping === 'dept_employee'"
					size="sm"
					:icon-left="allOpen ? 'lucide-chevrons-down-up' : 'lucide-chevrons-up-down'"
					:label="allOpen ? 'Collapse all' : 'Expand all'"
					@click="allOpen ? (collapsed = new Set(groups.map((g) => g.department))) : expandAll()"
				/>
				<Button size="sm" variant="solid" icon-left="lucide-file-spreadsheet" label="Export Excel" :disabled="!hasRows" :loading="exporting" @click="exportSheet" />
			</div>
		</div>

		<p v-if="error" class="rounded-4 bg-ch-red-bg px-3 py-2 text-[13px] text-ch-red-ink" role="alert">{{ error }}</p>
		<div class="max-h-[65vh] overflow-auto rounded-5 border border-ch-line bg-ch-surface" :class="loading ? 'opacity-60' : ''">
			<table class="w-max min-w-full border-separate border-spacing-0 text-[13px]">
				<thead class="sticky top-0 z-[2] bg-ch-subtle text-ch-ink-3">
					<tr>
						<th rowspan="2" class="sticky left-0 z-[3] w-[250px] min-w-[250px] max-w-[250px] border-b border-ch-line bg-ch-subtle px-3 py-2 text-left font-normal">
							{{ grouping === "employee" ? "Employee" : "Department / Employee" }}
						</th>
						<th rowspan="2" class="sticky left-[250px] z-[3] w-[90px] min-w-[90px] border-b border-r border-ch-line bg-ch-subtle px-3 py-2 text-left font-normal">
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
								class="min-w-[104px] border-b border-ch-line px-2.5 py-1.5 text-right text-[11.5px] font-medium uppercase tracking-wide"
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
								<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" inline />
							</td>
							<td class="sticky left-[250px] z-[1] truncate border-b border-r border-ch-line bg-ch-surface px-3 py-1.5 text-ch-ink-2">{{ row.department }}</td>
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
								<td class="sticky left-[250px] z-[1] border-b border-r border-ch-line bg-ch-surface px-3 py-2">
									<span class="rounded-full bg-ch-subtle px-2 text-[12px] tabular-nums text-ch-ink-2">{{ group.employee_count }}</span>
								</td>
								<FigureCells :months="months" :figures="group.months" :money="money" />
							</tr>
							<template v-if="grouping === 'dept_employee' && !collapsed.has(group.department)">
								<tr v-for="row in group.employees" :key="row.employee" class="text-ch-ink-2 hover:bg-ch-hover">
									<td class="sticky left-0 z-[1] border-b border-ch-line bg-ch-surface py-1.5 pl-8 pr-3">
										<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="row.employee" inline />
									</td>
									<td class="sticky left-[250px] z-[1] border-b border-r border-ch-line bg-ch-surface px-3 py-1.5 text-ch-ink-3">—</td>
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
						<td class="sticky left-[250px] z-[3] border-r border-t border-ch-line bg-ch-subtle px-3 py-2 tabular-nums">{{ totals.headcount }}</td>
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
import TintedStatCard from "@/components/TintedStatCard.vue"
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

const LABEL = "mb-1 block text-[11px] font-medium uppercase tracking-wide text-ch-ink-3"
const GROUPINGS: { label: string; value: BreakdownGrouping }[] = [
	{ label: "Department → Employee", value: "dept_employee" },
	{ label: "Department", value: "department" },
	{ label: "Employee", value: "employee" },
]
const FIGURES: { key: keyof BreakdownFigures; label: string; class: string }[] = [
	{ key: "ctc", label: "CTC", class: "text-ch-blue-ink" },
	{ key: "gross_pay", label: "Gross pay", class: "font-medium text-ch-ink" },
	{ key: "deductions", label: "Deductions", class: "text-ch-amber-ink" },
	{ key: "net_pay", label: "Net pay", class: "font-medium text-ch-green-ink" },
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
								"whitespace-nowrap px-2.5 py-1.5 text-right tabular-nums",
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
const allOpen = computed(() => collapsed.value.size === 0)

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
const money = (value: number) => formatCurrency(value, data.value?.currency, true)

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
const share = (part: number, whole: number) => (whole ? `${formatNumber((part / whole) * 100, 1)}% of gross pay` : "")
const cards = computed(() => [
	{ label: "Total headcount", value: formatNumber(totals.value.headcount), sub: "Employees with a submitted slip", icon: "lucide-users", color: "blue" as const },
	{ label: "Total CTC", value: money(totals.value.ctc), sub: "Yearly cost to company", icon: "lucide-briefcase", color: "purple" as const },
	{ label: "Gross pay cost", value: money(totals.value.gross_pay), sub: "Before deductions", icon: "lucide-wallet", color: "teal" as const },
	{ label: "Total deductions", value: money(totals.value.deductions), sub: share(totals.value.deductions, totals.value.gross_pay), icon: "lucide-receipt", tone: "amber" as const },
	{ label: "Net payable", value: money(totals.value.net_pay), sub: share(totals.value.net_pay, totals.value.gross_pay), icon: "lucide-banknote", tone: "green" as const },
])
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
