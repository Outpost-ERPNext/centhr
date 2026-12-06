<template>
	<div class="flex flex-col gap-3 px-5 pt-3">
		<SegmentedTabs v-model="view" :tabs="VIEWS" />

		<template v-if="view === 'journal' && data?.summary">
			<p v-if="data.no_access" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-[13px] text-ch-amber-ink">
				Reading the books needs access to journal entries, so only the salary register shows.
			</p>
			<div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
				<StatCard
					label="Journal entries matched"
					:value="`${data.summary.matched_journals} / ${data.summary.journals}`"
					:tone="data.summary.matched_journals === data.summary.journals ? 'green' : 'red'"
					:sub="data.summary.journals ? `${data.summary.accounts_with_variance} accounts with a variance` : 'No accrual booked yet'"
				/>
				<StatCard label="Debits: register" :value="money(data.summary.register_debit)" sub="Earnings HRMS books to the ledger" />
				<StatCard label="Debits: GL" :value="money(data.summary.gl_debit)" tone="blue" />
				<StatCard label="Debit variance" :value="money(data.summary.debit_variance)" :tone="Math.abs(data.summary.debit_variance) >= 1 ? 'red' : 'green'" />
				<StatCard
					label="Slips without a JV"
					:value="`${data.summary.missing}`"
					:tone="data.summary.missing ? 'amber' : 'green'"
					sub="Submitted, not booked by an accrual"
				/>
				<StatCard label="Credits: register" :value="money(data.summary.register_credit)" sub="Deductions and net pay payable" />
				<StatCard label="Credits: GL" :value="money(data.summary.gl_credit)" tone="amber" />
				<StatCard label="Credit variance" :value="money(data.summary.credit_variance)" :tone="Math.abs(data.summary.credit_variance) >= 1 ? 'red' : 'green'" />
			</div>
			<div class="flex flex-wrap items-center gap-2">
				<SegmentedTabs v-model="recoView" :tabs="RECO_VIEWS" />
				<SegmentedTabs v-if="recoView === 'employee'" v-model="journalFilter" :tabs="JOURNAL_FILTERS.map((f) => ({ label: f, value: f, count: journalCounts[f] }))" />
			</div>
		</template>
		<p v-else-if="view === 'months'" class="text-[12.5px] text-ch-ink-3">The selected cycle and the five before it.</p>
	</div>

	<div class="pt-3">
		<DataTable
			:columns="columns"
			:rows="rows"
			row-key="key"
			:clickable="view === 'employee' || (view === 'journal' && recoView === 'employee')"
			:loading="loading"
			:error="error"
			empty-icon="lucide-chart-column"
			empty-message="No salary slips in this cycle"
			min-width="1000px"
			@row-click="(row) => (view === 'employee' || recoView === 'employee') && (quickView = row.name)"
		>
			<template #cell-journal_entry="{ row }">
				<a
					v-if="row.journal_entry"
					:href="`/desk/journal-entry/${encodeURIComponent(row.journal_entry)}`"
					target="_blank"
					class="text-ch-primary hover:underline"
					:title="`Open journal entry ${row.journal_entry}`"
					@click.stop
				>
					{{ row.journal_entry }}
				</a>
				<span v-else class="text-ch-ink-3">—</span>
			</template>
			<template #cell-employee_name="{ row }">
				<EmployeeCell :employee="row.employee" :name="row.employee_name" />
			</template>
			<template #cell-share="{ row }">
				<div class="flex items-center gap-2">
					<div class="h-1.5 flex-1 overflow-hidden rounded-full bg-ch-subtle">
						<div class="h-full rounded-full bg-ch-primary" :style="{ width: `${Math.min(100, row.share)}%` }" />
					</div>
					<span class="w-12 text-right tabular-nums text-ch-ink-3">{{ row.share.toFixed(1) }}%</span>
				</div>
			</template>
			<template #cell-type="{ row }">
				<StatusBadge :tone="row.type === 'Earning' ? 'green' : 'red'" :status="row.type" />
			</template>
			<template #cell-journal_status="{ row }">
				<StatusBadge pill :tone="JOURNAL_TONES[row.journal_status]" :status="row.journal_status" />
			</template>
			<template #cell-status="{ row }">
				<StatusBadge pill :tone="JOURNAL_TONES[row.status]" :status="row.status" />
			</template>
		</DataTable>
	</div>

	<SalarySlipQuickView :name="quickView" readonly @close="quickView = null" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import StatCard from "@/components/StatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SalarySlipQuickView from "../SalarySlipQuickView.vue"
import EmployeeCell from "./EmployeeCell.vue"
import { cycleLabel } from "@/data/payroll"
import { getAnalytics, useTabData, type Scope } from "@/data/payrollDashboard"
import { formatCurrency, formatNumber } from "@/utils/format"
import type { Tone } from "@/utils/status"

const props = defineProps<{ scope: Scope }>()
// The salary slip a row was opened for
const quickView = ref<string | null>(null)

const VIEWS = [
	{ label: "By department", value: "department" },
	{ label: "By salary component", value: "component" },
	{ label: "By employee", value: "employee" },
	{ label: "Multi-month comparison", value: "months" },
	{ label: "Salary Register vs GL Reco", value: "journal" },
]
// The register against the books by GL account, by accrual journal entry, or slip by slip
const RECO_VIEWS = [
	{ label: "By account", value: "account" },
	{ label: "By journal entry", value: "journal" },
	{ label: "By employee", value: "employee" },
]
const JOURNAL_FILTERS = ["All", "Matched", "Variance", "JV variance", "Missing JV"]
const JOURNAL_TONES: Record<string, Tone> = { Matched: "green", Variance: "red", "JV variance": "red", "Missing JV": "amber", "Not in GL": "amber", "Only in GL": "amber" }

const view = ref("department")
const recoView = ref("account")
const journalFilter = ref("All")
const { data, loading, error, reload } = useTabData(props.scope, (scope) => getAnalytics(view.value, scope))
watch(view, () => {
	data.value = null
	reload()
})

const money = (v: number) => formatCurrency(v)
const journalCounts = computed(() =>
	Object.fromEntries(JOURNAL_FILTERS.map((f) => [f, (data.value?.rows || []).filter((r: any) => f === "All" || r.journal_status === f).length]))
)

// The reco's account and journal views have rows of their own
const sourceRows = computed(() => {
	if (view.value !== "journal" || recoView.value === "employee") return data.value?.rows || []
	return (recoView.value === "account" ? data.value?.accounts : data.value?.journals) || []
})
const rows = computed(() => {
	const list = sourceRows.value.filter((r: any) => view.value !== "journal" || recoView.value !== "employee" || journalFilter.value === "All" || r.journal_status === journalFilter.value)
	const total = list.reduce((sum: number, r: any) => sum + (r.net_pay ?? r.amount ?? 0), 0) || 1
	return list.map((r: any, index: number) => ({
		...r,
		key: r.name || r.account || r.journal_entry || r.department || (r.salary_component && `${r.salary_component}-${r.type}`) || r.from_date || index,
		share: r.share ?? ((r.net_pay ?? r.amount ?? 0) / total) * 100,
		period: r.from_date ? cycleLabel(r.from_date, r.to_date) : undefined,
		average: r.headcount ? r.net_pay / r.headcount : undefined,
	}))
})

const amount = (label: string, key: string): Column => ({ key, label, width: "minmax(120px,1fr)", align: "right", format: (v, r) => formatCurrency(v, r.currency) })
const count = (label: string, key: string): Column => ({ key, label, width: "100px", align: "right", format: (v) => formatNumber(v) })
const share: Column = { key: "share", label: "Share of total", width: "minmax(160px,1.4fr)" }
const employee: Column = { key: "employee_name", label: "Employee", width: "minmax(200px,1.8fr)", class: "font-medium" }

const recoStatus: Column = { key: "journal_status", label: "Status", width: "120px" }
const recoColumns: Record<string, Column[]> = {
	account: [
		{ key: "account", label: "GL account", width: "minmax(200px,1.6fr)", class: "font-medium" },
		{ key: "side", label: "Side", width: "70px" },
		{ key: "components", label: "Salary components", width: "minmax(180px,1.6fr)" },
		amount("Salary register", "register"),
		amount("GL", "gl"),
		amount("Variance", "variance"),
		{ ...recoStatus, key: "status" },
	],
	journal: [
		{ key: "journal_entry", label: "Journal entry", width: "minmax(150px,1.2fr)" },
		{ key: "payroll_entries", label: "Payroll entry", width: "minmax(150px,1.2fr)" },
		count("Slips", "slips"),
		amount("Net pay (register)", "register"),
		amount("Payroll payable (GL)", "gl"),
		amount("Variance", "variance"),
		{ ...recoStatus, key: "status" },
	],
	employee: [
		employee,
		{ key: "pay_period", label: "Pay period", width: "minmax(130px,1fr)", format: (_, r) => (r.start_date ? cycleLabel(r.start_date, r.end_date) : "") },
		amount("Earnings", "gross_pay"),
		amount("Deductions", "total_deduction"),
		amount("Net pay", "net_pay"),
		amount("Payable (GL)", "journal_net"),
		amount("Variance", "variance"),
		{ key: "journal_entry", label: "Journal entry", width: "minmax(140px,1.1fr)" },
		recoStatus,
	],
}

const columns = computed<Column[]>(() => {
	switch (view.value) {
		case "department":
			return [{ key: "department", label: "Department", width: "minmax(180px,1.6fr)", class: "font-medium" }, count("Headcount", "headcount"), amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), amount("Average net", "average"), share]
		case "component":
			return [{ key: "salary_component", label: "Salary component", width: "minmax(200px,1.8fr)", class: "font-medium" }, { key: "type", label: "Type", width: "110px" }, count("Employees", "employees"), amount("Amount", "amount"), share]
		case "employee":
			return [employee, { key: "department", label: "Department", width: "minmax(130px,1.2fr)" }, amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), share]
		case "months":
			return [{ key: "period", label: "Pay cycle", width: "minmax(180px,1.6fr)", class: "font-medium" }, count("Headcount", "headcount"), amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), share]
		default:
			return recoColumns[recoView.value]
	}
})
</script>
