<template>
	<div class="flex flex-col gap-3 px-5 pt-3">
		<div class="flex flex-wrap items-center gap-2">
			<SegmentedTabs v-model="view" :tabs="views" />
			<SegmentedTabs v-if="view === 'months'" v-model="cycles" :tabs="CYCLE_CHOICES" class="ml-auto" />
			<div v-else-if="searchable" class="relative ml-auto w-56">
				<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
				<input
					v-model="search"
					type="search"
					placeholder="Search analytics"
					aria-label="Search analytics"
					class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
				/>
			</div>
		</div>

		<SalaryBreakdownView v-if="view === 'breakdown'" :scope="scope" class="pb-4" />

		<div v-else-if="SLIP_VIEWS.includes(view)" class="grid grid-cols-2 gap-2 lg:grid-cols-4">
			<TintedStatCard color="teal" icon="lucide-wallet" label="Gross pay cost" :value="money(data?.totals?.gross_pay || 0)" :loading="loading" />
			<TintedStatCard icon="lucide-receipt" label="Total deductions" :value="money(data?.totals?.total_deduction || 0)" tone="amber" :loading="loading" />
			<TintedStatCard icon="lucide-banknote" label="Net payable" :value="money(data?.totals?.net_pay || 0)" tone="green" :loading="loading" />
			<TintedStatCard icon="lucide-file-text" label="Slips analysed" :value="formatNumber(data?.totals?.slips || 0)" tone="blue" :loading="loading" />
		</div>

		<template v-if="view === 'journal' && data?.summary">
			<p v-if="data.no_access" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-[13px] text-ch-amber-ink">
				Reading the books needs access to journal entries, so only the salary register shows.
			</p>
			<RecoSummary :summary="data.summary" :currency="recoCurrency" />
			<div class="flex flex-wrap items-center gap-2">
				<SegmentedTabs v-model="recoView" :tabs="RECO_VIEWS" />
				<SegmentedTabs v-if="recoView === 'employee'" v-model="journalFilter" :tabs="JOURNAL_FILTERS.map((f) => ({ ...f, count: journalCounts[f.value] }))" />
				<div class="ml-auto flex items-center gap-2">
					<Button size="sm" icon-left="lucide-file-spreadsheet" label="Export (Excel)" :disabled="!rows.length" :loading="exporting" @click="exportReco" />
					<Button size="sm" icon-left="lucide-external-link" label="Open report" tooltip="Salary Register vs GL in Desk, for any dates" @click="openReport" />
				</div>
			</div>
		</template>
		<p v-else-if="view === 'months'" class="text-[12.5px] text-ch-ink-3">
			The selected cycle and the {{ Number(cycles) - 1 }} before it. The bar compares each cycle's gross pay with the highest of them.
		</p>
	</div>

	<div v-if="view !== 'breakdown'" class="pt-3">
		<DataTable
			:columns="columns"
			:rows="rows"
			row-key="key"
			:clickable="view === 'employee' || (view === 'journal' && recoView === 'employee')"
			:loading="loading"
			:error="error"
			empty-icon="lucide-chart-column"
			:empty-message="search && searchable ? 'No row matches the search' : 'No salary slips in this cycle'"
			:min-width="view === 'journal' && recoView === 'employee' ? '1150px' : '1000px'"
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
			<template #cell-documents="{ row }">
				<div class="flex min-w-0 flex-col text-[12px] leading-[18px]">
					<a :href="`/desk/salary-slip/${encodeURIComponent(row.name)}`" target="_blank" class="truncate text-ch-primary hover:underline" :title="`Open salary slip ${row.name}`" @click.stop>
						<span class="text-ch-ink-3">SLIP</span> {{ row.name }}
					</a>
					<a v-if="row.journal_entry" :href="`/desk/journal-entry/${encodeURIComponent(row.journal_entry)}`" target="_blank" class="truncate text-ch-primary hover:underline" :title="`Open journal entry ${row.journal_entry}`" @click.stop>
						<span class="text-ch-ink-3">JV</span> {{ row.journal_entry }}
					</a>
				</div>
			</template>
			<template v-for="field in VARIANCES" :key="field" #[`cell-${field}`]="{ row }">
				<span v-if="row[field] === null || row[field] === undefined" class="text-ch-ink-3">—</span>
				<span v-else class="rounded-3 px-1.5 py-0.5 font-medium" :class="Math.abs(row[field]) < 1 ? 'bg-ch-green-bg text-ch-green-ink' : 'bg-ch-red-bg text-ch-red-ink'">{{ formatCurrency(row[field], row.currency) }}</span>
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
				<StatusBadge pill :tone="JOURNAL_TONES[row.journal_status]" :status="journalLabel(row)" :title="journalNote(row)" />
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
import { Button } from "frappe-ui"
import DataTable, { type Column } from "@/components/DataTable.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SalarySlipQuickView from "../SalarySlipQuickView.vue"
import EmployeeCell from "./EmployeeCell.vue"
import RecoSummary from "./RecoSummary.vue"
import SalaryBreakdownView from "./SalaryBreakdownView.vue"
import { cycleLabel } from "@/data/payroll"
import { exportGlReco, getAnalytics, useTabData, type Scope } from "@/data/payrollDashboard"
import { formatCurrency, formatNumber } from "@/utils/format"
import type { Tone } from "@/utils/status"

const props = defineProps<{ scope: Scope }>()
// The salary slip a row was opened for
const quickView = ref<string | null>(null)

// Views that read the cycle's salary slips, with their totals above them
const SLIP_VIEWS = ["department", "component", "employee"]
// The register against the books slip by slip, by GL account or by accrual journal entry
const RECO_VIEWS = [
	{ label: "By employee", value: "employee" },
	{ label: "By account", value: "account" },
	{ label: "By journal entry", value: "journal" },
]
const VARIANCES = ["earnings_variance", "deductions_variance"]
const CYCLE_CHOICES = ["3", "6", "12", "24"].map((n) => ({ label: `${n} cycles`, value: n }))
// A slip off on its own, and one whose journal is off as a whole, are both discrepancies
const JOURNAL_FILTERS = [
	{ label: "All", value: "All" },
	{ label: "Confirmed", value: "Confirmed" },
	{ label: "Discrepancies", value: "Discrepancy" },
	{ label: "Missing JV", value: "Missing JV" },
]
const JOURNAL_LABELS: Record<string, string> = { Matched: "Confirmed", Variance: "Discrepancy", "JV variance": "Discrepancy" }
const journalLabel = (row: Record<string, any>) => JOURNAL_LABELS[row.journal_status] || row.journal_status
const JOURNAL_TONES: Record<string, Tone> = { Matched: "green", Variance: "red", "JV variance": "red", "Missing JV": "amber", "Not in GL": "amber", "Only in GL": "amber" }
// What the search box looks in, per view (the reco's by its own view)
const SEARCH_FIELDS: Record<string, string[]> = {
	department: ["department"],
	component: ["salary_component", "type"],
	employee: ["employee", "employee_name", "department"],
	account: ["account", "components"],
	journal: ["journal_entry", "payroll_entries"],
	reco_employee: ["employee", "employee_name", "department", "journal_entry", "name"],
}

const view = ref("breakdown")
const recoView = ref("employee")
const journalFilter = ref("All")
const cycles = ref("6")
const search = ref("")
// Accounts with a variance and slips without a journal, once the reco has been read
const journalIssues = ref<number | undefined>()

const views = computed(() => [
	{ label: "Executive breakdown", value: "breakdown" },
	{ label: "By department", value: "department" },
	{ label: "By salary component", value: "component" },
	{ label: "By employee", value: "employee" },
	{ label: "Multi-month comparison", value: "months" },
	{ label: "Salary Register vs GL Reco", value: "journal", count: journalIssues.value || undefined },
])

// The breakdown loads its own data, for dates of its own
const { data, loading, error, reload } = useTabData(props.scope, (scope) =>
	view.value === "breakdown" ? Promise.resolve(null) : getAnalytics(view.value, scope, view.value === "months" ? { cycles: Number(cycles.value) } : {})
)
watch(view, () => {
	data.value = null
	search.value = ""
	reload()
})
watch(cycles, reload)
watch(recoView, () => (search.value = ""))
watch(data, (value) => {
	if (view.value === "journal" && value?.summary) journalIssues.value = value.summary.accounts_with_variance + value.summary.unbooked
})
watch(
	() => [props.scope.company, props.scope.from, props.scope.to],
	() => (journalIssues.value = undefined)
)

const money = (v: number) => formatCurrency(v)
const journalCounts = computed(() =>
	Object.fromEntries(JOURNAL_FILTERS.map(({ value }) => [value, (data.value?.rows || []).filter((r: any) => value === "All" || journalLabel(r) === value).length]))
)

const recoCurrency = computed(() => data.value?.rows?.[0]?.currency)
function journalNote(row: Record<string, any>) {
	if (row.journal_status === "Missing JV") return row.docstatus ? "Submitted, but no accrual journal booked it" : "A draft slip is booked once it is submitted"
	if (row.journal_status === "JV variance") return "The journal as a whole differs from its slips, and does not say for which employee"
	return undefined
}

const searchable = computed(() => [...SLIP_VIEWS, "journal"].includes(view.value))
const searchFields = computed(() => SEARCH_FIELDS[view.value === "journal" ? (recoView.value === "employee" ? "reco_employee" : recoView.value) : view.value] || [])

// The reco's account and journal views have rows of their own
const sourceRows = computed<Record<string, any>[]>(() => {
	if (view.value !== "journal" || recoView.value === "employee") return data.value?.rows || []
	return (recoView.value === "account" ? data.value?.accounts : data.value?.journals) || []
})
const rows = computed(() => {
	const term = search.value.trim().toLowerCase()
	const list = sourceRows.value
		.filter((r) => view.value !== "journal" || recoView.value !== "employee" || journalFilter.value === "All" || journalLabel(r) === journalFilter.value)
		.filter((r) => !term || !searchable.value || searchFields.value.some((key) => String(r[key] ?? "").toLowerCase().includes(term)))
	// Shares are of the whole cycle, whatever the search shows
	const all = sourceRows.value
	const totalGross = data.value?.totals?.gross_pay || 1
	const peakGross = Math.max(...all.map((r) => r.gross_pay || 0), 1)
	const totalAmount = all.reduce((sum, r) => sum + (r.net_pay ?? r.amount ?? 0), 0) || 1
	return list.map((r, index) => ({
		...r,
		key: r.name || r.account || r.journal_entry || r.department || (r.salary_component && `${r.salary_component}-${r.type}`) || r.from_date || index,
		share: shareOf(r, totalGross, peakGross, totalAmount),
		period: r.from_date ? cycleLabel(r.from_date, r.to_date) : undefined,
		average: r.headcount ? r.net_pay / r.headcount : undefined,
	}))
})

/** Departments by their share of gross pay, cycles against the peak cycle, the rest by their share of the total. */
function shareOf(row: Record<string, any>, totalGross: number, peakGross: number, totalAmount: number) {
	if (view.value === "department") return ((row.gross_pay || 0) / totalGross) * 100
	if (view.value === "months") return ((row.gross_pay || 0) / peakGross) * 100
	return row.share ?? ((row.net_pay ?? row.amount ?? 0) / totalAmount) * 100
}

const amount = (label: string, key: string): Column => ({ key, label, width: "minmax(120px,1fr)", align: "right", format: (v, r) => (v === null || v === undefined ? "—" : formatCurrency(v, r.currency)) })
// Six amounts, a status and the documents share one line in the reco
const narrow = (label: string, key: string): Column => ({ ...amount(label, key), width: `minmax(${label.length > 18 ? 122 : 108}px,1fr)` })
const count = (label: string, key: string): Column => ({ key, label, width: "100px", align: "right", format: (v) => formatNumber(v) })
const share = (label = "Share of total"): Column => ({ key: "share", label, width: "minmax(160px,1.4fr)" })
const employee: Column = { key: "employee_name", label: "Employee", width: "minmax(200px,1.8fr)", class: "font-medium" }

const recoStatus: Column = { key: "journal_status", label: "Status", width: "120px" }
const recoColumns = computed<Record<string, Column[]>>(() => ({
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
		{ ...employee, width: "minmax(140px,1.6fr)" },
		narrow("Salary earnings", "earnings"),
		narrow("Journal expense", "journal_earnings"),
		narrow("Earnings variance", "earnings_variance"),
		narrow("Salary deductions", "deductions"),
		narrow("Journal provisions", "journal_deductions"),
		narrow("Deductions variance", "deductions_variance"),
		{ key: "journal_status", label: "Journal status", width: "112px" },
		{ key: "documents", label: "Linked documents", width: "minmax(150px,1.6fr)" },
	],
}))

const columns = computed<Column[]>(() => {
	switch (view.value) {
		case "department":
			return [{ key: "department", label: "Department", width: "minmax(180px,1.6fr)", class: "font-medium" }, count("Headcount", "headcount"), amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), amount("Average net", "average"), share("Share of cost")]
		case "component":
			return [{ key: "salary_component", label: "Salary component", width: "minmax(200px,1.8fr)", class: "font-medium" }, { key: "type", label: "Type", width: "110px" }, count("Employees", "employees"), amount("Amount", "amount"), share()]
		case "employee":
			return [employee, { key: "department", label: "Department", width: "minmax(130px,1.2fr)" }, amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), share()]
		case "months":
			return [{ key: "period", label: "Pay cycle", width: "minmax(180px,1.6fr)", class: "font-medium" }, count("Headcount", "headcount"), amount("Gross", "gross_pay"), amount("Deductions", "total_deduction"), amount("Net pay", "net_pay"), share("Gross vs. peak")]
		default:
			return recoColumns.value[recoView.value]
	}
})

const exporting = ref(false)
async function exportReco() {
	exporting.value = true
	try {
		await exportGlReco(recoView.value, props.scope, recoView.value === "employee" ? journalFilter.value : undefined, search.value.trim())
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}

/** The same reco in Desk, where any dates can be chosen; it opens on the cycle. */
function openReport() {
	const query = new URLSearchParams({ from_date: props.scope.from, to_date: props.scope.to, view: recoView.value })
	if (props.scope.company) query.set("company", props.scope.company)
	window.open(`/desk/query-report/Salary Register vs GL?${query}`, "_blank")
}
</script>
