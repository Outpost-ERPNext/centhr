<template>
	<div class="flex flex-col gap-3 px-5 pt-3">
		<div class="grid grid-cols-2 gap-2 xl:grid-cols-4">
			<!-- The arrows compare with the cycle before this one, whose figure is underneath -->
			<TintedStatCard color="blue" icon="lucide-users" label="Total headcount" :value="formatNumber(totals.headcount)" :change="change(totals.headcount, previous.headcount)" :sub="lastCycle(formatNumber(previous.headcount))" :loading="loading" />
			<TintedStatCard color="teal" icon="lucide-banknote" label="Total gross pay" :value="money(totals.gross_pay)" :change="change(totals.gross_pay, previous.gross_pay)" :sub="lastCycle(money(previous.gross_pay))" tone="blue" :loading="loading" />
			<TintedStatCard neutral-change icon="lucide-circle-minus" label="Total deductions" :value="money(totals.total_deduction)" :change="change(totals.total_deduction, previous.total_deduction)" :sub="lastCycle(money(previous.total_deduction))" tone="amber" :loading="loading" />
			<TintedStatCard icon="lucide-wallet" label="Total net pay" :value="money(totals.net_pay)" :change="change(totals.net_pay, previous.net_pay)" :sub="lastCycle(money(previous.net_pay))" tone="green" :loading="loading" />
		</div>

		<!-- Check-ins that never became attendance: payroll does not pay those days until they do -->
		<div v-if="mismatch?.employees" class="flex flex-wrap items-center gap-2 rounded-4 bg-ch-amber-bg px-3 py-2 text-[13px] text-ch-amber-ink" role="alert">
			<span class="lucide-fingerprint size-4 shrink-0" aria-hidden="true" />
			<span class="flex-1">
				{{ formatNumber(mismatch.employees) }} {{ mismatch.employees === 1 ? "employee has" : "employees have" }} check-ins on
				{{ formatNumber(mismatch.days) }} {{ mismatch.days === 1 ? "day" : "days" }} without attendance, or marked Absent. Payroll does not count
				those days as worked.
			</span>
			<Button v-if="dashboard?.openTab" size="sm" label="Open Pre-Check" @click="dashboard.openTab('audit')" />
			<Button v-if="can('Attendance').create" size="sm" variant="solid" icon-left="lucide-refresh-cw" label="Sync attendance now" :loading="syncing" @click="confirmSync" />
		</div>

		<CollapsibleSection title="Payroll entries" storage-key="dashboard-runs" :summary="runsSummary">
			<div class="flex flex-col gap-2">
				<div class="flex flex-wrap items-center gap-2 text-[13px] text-ch-ink-3">
					<span>
						{{ eligible }} active employees with a salary structure have no slip yet<template v-if="exited">, and {{ exited }} who left in this cycle</template>.
					</span>
					<div v-if="canGenerate" class="ml-auto">
						<Dropdown :options="generateOptions" align="end">
						<Button
							variant="solid"
							icon-left="lucide-play"
							icon-right="lucide-chevron-down"
							label="Generate"
							:tooltip="scope.company ? undefined : 'Choose a company to generate its payroll'"
							:disabled="!scope.company"
							:loading="generating"
						/>
						</Dropdown>
					</div>
				</div>
				<SegmentedTabs v-if="runStatuses.length > 2" v-model="runStatus" :tabs="runStatuses" />
				<PayrollRunCard v-for="run in shownRuns" :key="run.name" :run="run" :can-submit-slips="canSubmit" @changed="refresh" @show-slips="(name) => (payrollEntry = name)" />
			</div>
		</CollapsibleSection>

		<div class="flex flex-wrap items-center gap-2">
			<h3 class="text-[14px] font-medium text-ch-ink">Salary slips</h3>
			<SegmentedTabs v-model="status" :tabs="STATUSES.map((s) => ({ label: s, value: s, count: statusCounts[s] }))" />
			<!-- How the slips compare with the master sheet; each part filters the list or opens the reconciliation -->
			<div v-if="excelSummary" class="flex flex-wrap items-center gap-1 rounded-full bg-ch-subtle px-1 py-0.5 text-[12px] text-ch-ink-2">
				<span class="px-2">Excel</span>
				<button type="button" class="rounded-full px-2 py-0.5 hover:bg-ch-surface hover:text-ch-ink" :class="excelStatus === 'Matched' ? 'bg-ch-surface text-ch-green-ink' : ''" title="Show the slips that match the sheet" @click="toggleExcel('Matched')">
					{{ excelSummary.Matched }} matched
				</button>
				<button type="button" class="rounded-full px-2 py-0.5 hover:bg-ch-surface hover:text-ch-ink" :class="excelStatus === 'Discrepancy' ? 'bg-ch-surface text-ch-red-ink' : ''" title="Show the slips that differ from the sheet" @click="toggleExcel('Discrepancy')">
					{{ excelSummary.Discrepancy }} discrepancies
				</button>
				<button type="button" class="flex items-center gap-0.5 rounded-full px-2 py-0.5 hover:bg-ch-surface hover:text-ch-ink" title="Employees in the sheet without a salary slip" @click="openReconciliation(undefined, 'Missing in ERP')">
					{{ excelSummary["Missing in ERP"] }} missing in ERP <span class="lucide-arrow-up-right size-3" aria-hidden="true" />
				</button>
			</div>
		</div>

		<!-- Paid although no day is paid: the slip's days or its amounts are off -->
		<div v-if="zeroDays.length" class="flex flex-wrap items-center gap-1.5 rounded-4 bg-ch-amber-bg px-3 py-2 text-[13px] text-ch-amber-ink" role="alert">
			<span class="lucide-triangle-alert size-4 shrink-0" aria-hidden="true" />
			<span class="mr-1">Net pay with zero payment days:</span>
			<button
				v-for="slip in zeroDays.slice(0, ZERO_DAYS_SHOWN)"
				:key="slip.name"
				type="button"
				class="rounded-full bg-ch-surface px-2 py-0.5 text-[12px] text-ch-ink hover:underline"
				:title="`Open salary slip ${slip.name}`"
				@click="quickView = slip.name"
			>
				{{ slip.employee_name }} ({{ slip.employee }})
			</button>
			<span v-if="zeroDays.length > ZERO_DAYS_SHOWN">and {{ zeroDays.length - ZERO_DAYS_SHOWN }} more</span>
		</div>
	</div>

	<FilterBar v-model:search="search" :total="filtered.length" :active="hasFilters" search-placeholder="Search name, ID, department, structure, bank" noun="salary slip" @clear="clear">
		<FilterLink v-model="department" doctype="Department" placeholder="Department" :filters="scope.company ? { company: scope.company } : undefined" />
		<FilterSelect v-if="(data?.runs.length || 0) > 0" v-model="payrollEntry" :options="(data?.runs || []).map((r) => ({ label: r.name, value: r.name }))" placeholder="Payroll entry" />
		<FilterSelect v-if="reconciled?.rows?.length" v-model="excelStatus" :options="EXCEL_STATUSES" placeholder="Excel" />
		<SlipColumnsMenu v-model="chosenColumns" :options="columnOptions" :presets="COLUMN_PRESETS" />
		<Button v-if="negativeDrafts" theme="red" icon-left="lucide-trash-2" :label="`Delete ${negativeDrafts} negative drafts`" :loading="bulk === 'negative'" @click="confirmDeleteNegative" />
		<Button v-if="draftCount && can('Salary Slip').write" icon-left="lucide-refresh-cw" :label="`Recalculate drafts (${draftCount})`" :loading="bulk === 'drafts'" @click="confirmRecalculateDrafts" />
		<Button icon-left="lucide-scale" label="Reconcile with Excel" @click="openReconciliation()" />
		<Dropdown :options="exportOptions" align="end">
			<Button icon-left="lucide-file-spreadsheet" icon-right="lucide-chevron-down" label="Export (Excel)" :disabled="!filtered.length" :loading="exporting" />
		</Dropdown>
	</FilterBar>

	<div v-if="selected.length" class="mx-5 mb-2 flex flex-wrap items-center gap-2 rounded-4 bg-ch-subtle px-3 py-2 text-[13px]">
		<span class="font-medium">{{ selected.length }} selected</span>
		<Button v-if="canSubmit" size="sm" variant="solid" label="Submit" :loading="bulk === 'submit'" @click="runBulk('submit')" />
		<Button size="sm" icon-left="lucide-refresh-cw" label="Recalculate" :loading="bulk === 'recalculate'" @click="runBulk('recalculate')" />
		<Button size="sm" theme="red" icon-left="lucide-trash-2" label="Delete" :loading="bulk === 'delete'" @click="runBulk('delete')" />
		<Button size="sm" variant="ghost" label="Clear selection" class="ml-auto" @click="selected = []" />
	</div>

	<DataTable
		v-model:selected="selected"
		selectable
		:columns="columns"
		:rows="pageRows"
		:loading="loading"
		:error="error"
		:show-clear="hasFilters"
		:sort-field="sortField"
		:sort-order="sortOrder"
		:row-class="(row) => (excelRows[row.employee]?.status === 'Discrepancy' ? 'bg-ch-red-bg/40' : undefined)"
		empty-icon="lucide-receipt"
		:empty-message="hasFilters ? 'No salary slips match these filters' : 'No salary slips in this cycle yet'"
		mobile-aside="net_pay"
		:min-width="`${Math.max(1080, columns.length * 120)}px`"
		@sort="toggleSort"
		@row-click="(row) => (quickView = row.name)"
		@clear-filters="clear"
	>
		<template #cell-employee="{ row }">
			<EmployeeCell :employee="row.employee" :name="row.employee_name" :detail="[row.employee, row.department].filter(Boolean).join(' · ')" />
		</template>
		<template #cell-status="{ row }">
			<StatusBadge pill doctype="Salary Slip" :status="row.status" />
		</template>
		<template #cell-absent_days="{ row }">
			<span :class="row.absent_days ? 'font-medium text-ch-red-ink' : 'text-ch-ink-3'">{{ formatNumber(row.absent_days) }}</span>
		</template>
		<template #cell-leave_without_pay="{ row }">
			<span :class="row.leave_without_pay ? 'font-medium text-ch-amber-ink' : 'text-ch-ink-3'">{{ formatNumber(row.leave_without_pay) }}</span>
		</template>
		<template #cell-payment_days="{ row }">
			<span v-if="differs(row.employee, 'payment_days')" class="font-medium text-ch-amber-ink" :title="`ERP: ${formatNumber(row.payment_days)}d vs Excel: ${formatNumber(excelRows[row.employee].excel_payment_days)}d`">
				{{ formatNumber(row.payment_days) }}*
			</span>
			<span v-else>{{ formatNumber(row.payment_days) }}</span>
		</template>
		<template #cell-net_pay="{ row }">
			<span class="font-medium" :class="row.net_pay > 0 ? 'text-ch-green-ink' : 'text-ch-red-ink'">{{ formatCurrency(row.net_pay, row.currency) }}</span>
			<button
				v-if="differs(row.employee, 'net_pay')"
				type="button"
				class="ml-1 font-semibold text-ch-red-ink"
				:title="`ERP net vs Excel: ${formatCurrency(excelRows[row.employee].excel_net_pay, row.currency)} (difference ${formatCurrency(excelRows[row.employee].variance, row.currency)})`"
				:aria-label="`Net pay differs from the master sheet for ${row.employee_name}`"
				@click.stop="openReconciliation(row.employee, 'Discrepancy')"
			>
				≠
			</button>
		</template>
		<template #cell-excel="{ row }">
			<button v-if="excelRows[row.employee]" type="button" :title="excelTitle(row.employee)" @click.stop="openReconciliation(row.employee, excelRows[row.employee].status)">
				<StatusBadge pill :tone="RECONCILE_TONES[excelRows[row.employee].status]" :status="excelRows[row.employee].status" />
			</button>
		</template>
		<template #cell-actions="{ row }">
			<div v-if="row.docstatus === 0" class="flex justify-end gap-1" @click.stop>
				<Button size="sm" icon="lucide-refresh-cw" aria-label="Recalculate" tooltip="Recalculate" @click="runOne('recalculate', row.name)" />
				<Button size="sm" theme="red" icon="lucide-trash-2" aria-label="Delete" tooltip="Delete" @click="runOne('delete', row.name)" />
			</div>
		</template>
	</DataTable>
	<Pager v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" />

	<SalarySlipQuickView
		ref="quickViewRef"
		:name="quickView"
		:comparison="quickComparison"
		:busy="bulk === 'recalculate'"
		@close="quickView = null"
		@action="quickAction"
		@reconcile="openReconciliation(quickComparison?.employee, quickComparison?.status)"
	/>
	<ExcelReconcileDialog v-model:open="reconcileOpen" v-model:result="reconciled" :scope="scope" :loading="reconciling" :focus="reconcileFocus" />
	<PayrollCostCenterDialog v-model:open="costCenterAsk.open" :company="scope.company" :can-save="costCenterAsk.canSave" @chosen="costCenterAsk.then" />
</template>

<script setup lang="ts">
import { computed, inject, onActivated, onDeactivated, ref, watch } from "vue"
import { Button, Dropdown, dialog, toast } from "frappe-ui"
import CollapsibleSection from "@/components/CollapsibleSection.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import Pager from "@/components/Pager.vue"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import TintedStatCard from "@/components/TintedStatCard.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import ExcelReconcileDialog from "../ExcelReconcileDialog.vue"
import PayrollCostCenterDialog from "../PayrollCostCenterDialog.vue"
import PayrollRunCard from "../PayrollRunCard.vue"
import type { ReconcileFocus } from "../ReconcileResultTable.vue"
import SalarySlipQuickView from "../SalarySlipQuickView.vue"
import EmployeeCell from "./EmployeeCell.vue"
import SlipColumnsMenu, { type SlipColumnOption } from "./SlipColumnsMenu.vue"
import { cycleLabel } from "@/data/payroll"
import { RECONCILE_TONES, getReconciliation, type ReconcileRow, type ReconcileStatus } from "@/data/masterSheet"
import {
	DASHBOARD,
	REFRESH,
	change,
	deleteNegativeSlips,
	exportSalaryRegister,
	exportSlips,
	getCheckinMismatch,
	getPayrollCostCenter,
	getProcessing,
	recalculateDraftSlips,
	syncCheckinAttendance,
	updateSlips,
	useTabData,
	type BulkResult,
	type Scope,
	type Slip,
	type Totals,
} from "@/data/payrollDashboard"
import { generatePayroll, generatePayrollBatches, type PayrollBatch } from "@/data/payrollRun"
import { can } from "@/data/permissions"
import type { SalaryRow } from "@/data/salaryOverview"
import { formatCurrency, formatDate, formatNumber } from "@/utils/format"
import { readStorage, writeStorage } from "@/utils/storage"

const props = defineProps<{ scope: Scope; employees: SalaryRow[] }>()
const emit = defineEmits<{ changed: [] }>()
const { data, loading, error, reload } = useTabData(props.scope, getProcessing)
const dashboard = inject(DASHBOARD, null)

// Failed is not a slip status: it lists the slips of payroll entries that failed
const STATUSES = ["All", "Draft", "Submitted", "Withheld", "Failed"]
const EMPTY: Totals = { headcount: 0, gross_pay: 0, total_deduction: 0, net_pay: 0 }
const ZERO_DAYS_SHOWN = 8

const status = ref("All")
const search = ref("")
const department = ref("")
// The run whose slips the list shows; set from a payroll entry's slip count
const payrollEntry = ref("")
const selected = ref<string[]>([])
const page = ref(1)
const pageSize = ref(20)
const bulk = ref<string | null>(null)
const generating = ref(false)
const exporting = ref(false)

const totals = computed(() => data.value?.totals || EMPTY)
const previous = computed(() => data.value?.previous || EMPTY)
// The totals are in the company's currency, also when some salaries are paid in another
const currency = computed(() => data.value?.totals.currency || data.value?.slips[0]?.currency)
const money = (v: number) => formatCurrency(v, currency.value)
const lastCycle = (value: string) => {
	const before = data.value?.previous
	if (!before?.from_date) return undefined
	return before.headcount ? `vs ${value} in ${cycleLabel(before.from_date, before.to_date!)}` : `No slips in ${cycleLabel(before.from_date, before.to_date!)}`
}
const canGenerate = computed(() => can("Payroll Entry").create && can("Payroll Entry").submit)
// The Salary Slip permission and the submitter roles of CentHR Settings
const canSubmit = computed(() => data.value?.can_submit_slips ?? !!can("Salary Slip").submit)
const leftInCycle = (r: SalaryRow) => !!r.relieving_date && r.relieving_date >= props.scope.from && r.relieving_date <= props.scope.to
/** Confidential salary structure -> its batch, for the batches this user may run. */
const confidential = computed(() => data.value?.confidential_batches || {})
/** The batch that pays an employee: their structure's confidential batch, else Exited or Regular. */
const batchOf = (r: SalaryRow): PayrollBatch => (r.salary_structure && confidential.value[r.salary_structure]) || (leftInCycle(r) ? "Exited" : "Regular")
// Someone on a payroll entry of the cycle whose slip is gone gets it back from that entry, not a new one
const listed = computed(() => new Set(data.value?.listed_employees || []))
/** Employees with a salary structure who wait for a slip and are on no payroll entry of the cycle. */
const waitingRows = computed(() =>
	props.employees.filter((r) => r.assignment && !r.salary_slip && (r.status === "Active" || leftInCycle(r)) && !listed.value.has(r.name))
)
const waiting = computed(() => {
	const counts: Record<PayrollBatch, number> = {}
	for (const r of waitingRows.value) counts[batchOf(r)] = (counts[batchOf(r)] || 0) + 1
	return counts
})
/** How many payroll entries a batch gets: one per payroll payable account, currency and department of its employees. */
const entriesFor = (batch: PayrollBatch) => {
	const groups = data.value?.pay_groups || {}
	return new Set(waitingRows.value.filter((r) => batchOf(r) === batch).map((r) => `${groups[r.name] || ""}|${r.department || ""}`)).size
}
const eligible = computed(() => waiting.value.Regular || 0)
// Employees who left in the cycle are paid in their own batch
const exited = computed(() => waiting.value.Exited || 0)
const hasRun = (batch: PayrollBatch) => (data.value?.runs || []).some((r) => r.company === props.scope.company && r.batch === batch)
const BATCH_NOTES: Record<string, { label: string; icon: string; waiting: string }> = {
	Regular: { label: "Regular payroll", icon: "lucide-users", waiting: "employees waiting" },
	Exited: { label: "Exited employees", icon: "lucide-user-minus", waiting: "left in this cycle" },
}
const batches = computed(() => ["Regular", "Exited", ...new Set(Object.values(confidential.value))])
const generateOptions = computed(() => {
	const options = batches.value.map((batch) => {
		const note = BATCH_NOTES[batch] || { label: `${batch} batch`, icon: "lucide-lock", waiting: "employees waiting" }
		const count = waiting.value[batch] || 0
		// Generated before: a new entry pays only those still without a slip, such as late joiners
		const again = hasRun(batch)
		return {
			label: again && count ? `${note.label}: ${count} remaining` : note.label,
			description: again ? (count ? "Adds a supplementary payroll entry" : "Generated for this cycle") : `${count} ${note.waiting}`,
			icon: note.icon,
			disabled: !count,
			onClick: () => withCostCenter((costCenter) => confirmGenerate(batch, costCenter)),
		}
	})
	const ready = batches.value.filter((batch) => waiting.value[batch])
	if (ready.length > 1) {
		const count = ready.reduce((sum, batch) => sum + waiting.value[batch], 0)
		options.unshift({
			label: "All batches",
			description: `${ready.length} batches, ${count} employees`,
			icon: "lucide-layers",
			disabled: false,
			onClick: () => withCostCenter((costCenter) => confirmGenerateAll(ready, costCenter)),
		})
	}
	return options
})

// Entries by their status, once there is more than one kind
const runStatus = ref("All")
const runStatuses = computed(() => {
	const runs = data.value?.runs || []
	return [
		{ label: "All", value: "All", count: runs.length },
		...[...new Set(runs.map((r) => r.status))].map((s) => ({ label: s, value: s, count: runs.filter((r) => r.status === s).length })),
	]
})
const shownRuns = computed(() => (data.value?.runs || []).filter((r) => runStatus.value === "All" || r.status === runStatus.value))
const failedEntries = computed(() => new Set((data.value?.runs || []).filter((r) => r.status === "Failed").map((r) => r.name)))
const matchesStatus = (slip: { status: string; payroll_entry: string | null }, wanted: string) =>
	wanted === "All" || (wanted === "Failed" ? !!slip.payroll_entry && failedEntries.value.has(slip.payroll_entry) : slip.status === wanted)

const slips = computed(() => data.value?.slips || [])
const negativeDrafts = computed(() => slips.value.filter((s) => s.docstatus === 0 && s.net_pay < 0).length)
const draftCount = computed(() => slips.value.filter((s) => s.docstatus === 0).length)
const hasAdvanceDeductions = computed(() => slips.value.some((s) => s.iou_deduction))
const zeroDays = computed(() => slips.value.filter((s) => !s.payment_days && s.net_pay > 0))

// Check-ins without attendance; loaded apart, as the slips are polled while a run is queued
const { data: mismatch, reload: reloadMismatch } = useTabData(props.scope, getCheckinMismatch)
const syncing = ref(false)
function confirmSync() {
	const found = mismatch.value!
	dialog.confirm({
		title: "Sync attendance from check-ins",
		message: `Mark Present the ${found.days} days on which ${found.employees} employees checked in but have no attendance, or are marked Absent? An Absent day is cancelled and amended, so its record shows the change. Recalculate the draft slips afterwards so they count these days.`,
		confirmLabel: "Sync",
		onConfirm: async () => {
			syncing.value = true
			try {
				const result = await syncCheckinAttendance(props.scope, found.names)
				const skipped = result.failed.length ? `; ${result.failed.length} skipped: ${result.failed[0].error}` : ""
				;(result.failed.length ? toast.warning : toast.success)(`${result.days} days of ${result.employees} employees marked Present${skipped}`)
				await reloadMismatch()
			} finally {
				syncing.value = false
			}
		},
	})
}

// Opened from a row; the full slip is one click further
const quickView = ref<string | null>(null)
const quickViewRef = ref<InstanceType<typeof SalarySlipQuickView> | null>(null)
const reconcileOpen = ref(false)
const reconcileFocus = ref<ReconcileFocus | null>(null)
// The cycle's master sheet against its slips; the dialog replaces it after an upload or a new mapping
const { data: reconciled, loading: reconciling, reload: reconcile } = useTabData(props.scope, getReconciliation)
const EXCEL_STATUSES = ["Matched", "Discrepancy", "Missing in Excel"]
const excelStatus = ref("")
/** Each employee's row of the reconciliation: the badge, the cues on the slip and the filter come from it. */
const excelRows = computed<Record<string, ReconcileRow>>(() => Object.fromEntries((reconciled.value?.rows || []).map((r) => [r.employee, r])))
const differs = (employee: string, key: string) => !!excelRows.value[employee]?.differences.includes(key)
const excelTitle = (employee: string) => {
	const row = excelRows.value[employee]
	return [row.remarks.join("; "), row.sheet_remarks && `Note: ${row.sheet_remarks}`].filter(Boolean).join("\n")
}
// The open slip's row of the reconciliation, for its quick view
const quickComparison = computed(() => (quickView.value && reconciled.value?.rows?.find((r) => r.salary_slip === quickView.value)) || null)
/** Opens the reconciliation; from a slip, on that employee and their status. */
function openReconciliation(employee?: string, status?: ReconcileStatus) {
	quickView.value = null
	reconcileFocus.value = employee || status ? { employee, status } : null
	reconcileOpen.value = true
}
// Without a compared sheet the Excel filter is hidden, so it must not go on filtering
watch(reconciled, (value) => !value?.rows?.length && (excelStatus.value = ""))
const excelSummary = computed(() => (reconciled.value?.rows?.length ? reconciled.value.summary : undefined))
const toggleExcel = (value: string) => (excelStatus.value = excelStatus.value === value ? "" : value)
// Who a payroll run pays: active employees with a salary structure and no slip in the cycle yet
const runsSummary = computed(() => {
	const runs = data.value?.runs || []
	return runs.length ? `${runs.length} in this cycle` : "None yet"
})

const statusCounts = computed(() => Object.fromEntries(STATUSES.map((s) => [s, slips.value.filter((x) => matchesStatus(x, s)).length])))
const SEARCHED: (keyof Slip)[] = ["employee", "employee_name", "department", "designation", "salary_structure", "branch", "grade", "channel", "bank_name", "bank_account_no"]
const filtered = computed(() => {
	const term = search.value.trim().toLowerCase()
	const rows = slips.value
		.filter((s) => matchesStatus(s, status.value))
		.filter((s) => !term || SEARCHED.some((key) => String(s[key] ?? "").toLowerCase().includes(term)))
		.filter((s) => !department.value || s.department === department.value)
		.filter((s) => !payrollEntry.value || s.payroll_entry === payrollEntry.value)
		.filter((s) => !excelStatus.value || excelRows.value[s.employee]?.status === excelStatus.value)
	return sortField.value ? sortRows(rows) : rows
})
const pageRows = computed(() => filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value))
const hasFilters = computed(() => !!(search.value || department.value || payrollEntry.value || excelStatus.value || status.value !== "All"))
watch([status, search, department, payrollEntry, excelStatus, pageSize], () => (page.value = 1))
// A reload keeps the slips still listed selected; a new company or cycle starts over
watch(
	() => [props.scope.company, props.scope.from, props.scope.to],
	() => (selected.value = [])
)
watch(data, (value) => {
	const listed = new Set((value?.slips || []).map((s) => s.name))
	if (selected.value.some((name) => !listed.has(name))) selected.value = selected.value.filter((name) => listed.has(name))
})

// Any column sorts; numbers as numbers, and empty values last whichever way
const sortField = ref("")
const sortOrder = ref<"asc" | "desc">("asc")
function toggleSort(key: string) {
	if (sortField.value !== key) {
		sortField.value = key
		sortOrder.value = "asc"
	} else if (sortOrder.value === "asc") sortOrder.value = "desc"
	else sortField.value = ""
	page.value = 1
}
function sortRows(rows: Slip[]) {
	const key = (sortField.value === "employee" ? "employee_name" : sortField.value) as keyof Slip
	const value = (s: Slip) => (sortField.value === "excel" ? excelRows.value[s.employee]?.status : s[key])
	const sign = sortOrder.value === "asc" ? 1 : -1
	return [...rows].sort((a, b) => {
		const x = value(a)
		const y = value(b)
		if (x === y) return 0
		if (x === null || x === undefined || x === "") return 1
		if (y === null || y === undefined || y === "") return -1
		if (typeof x === "number" && typeof y === "number") return (x - y) * sign
		return String(x).localeCompare(String(y), undefined, { numeric: true }) * sign
	})
}

// HRMS creates and submits large payrolls in a background job. The dashboard polls while one is queued
// and reloads the employees; the open tab reloads its runs and slips on each tick, and everything,
// the comparison with the master sheet too, once the queue is empty
const queued = computed(() => !!data.value?.runs.some((r) => r.status === "Queued"))
// An entry queued from here (generated, or retried from its card) starts the dashboard's polling
watch(queued, (now) => now && dashboard?.reloadCounts())
const dashboardRefresh = inject(REFRESH, null)
let active = true
onActivated(() => (active = true))
onDeactivated(() => (active = false))
if (dashboardRefresh) watch(dashboardRefresh.poll, () => active && reload())

/** A step changes slips everywhere on the dashboard, so the other tabs reload too. */
async function refresh() {
	// Changed slips compare differently with the master sheet
	await Promise.all([reload(), reconcile()])
	emit("changed")
}

function clear() {
	search.value = department.value = payrollEntry.value = excelStatus.value = ""
	status.value = "All"
}

function generatedNote(result: { advances_recovered: number; attendance_marked: number }) {
	return [
		result.attendance_marked && `${result.attendance_marked} days of auto attendance marked`,
		result.advances_recovered && `${result.advances_recovered} overdue advances scheduled for deduction`,
	]
		.filter(Boolean)
		.map((note) => `; ${note}`)
		.join("")
}

/** Payroll is booked to the company's cost center in CentHr Settings; without one, it is asked for first. */
const costCenterAsk = ref({ open: false, canSave: false, then: (_costCenter: string) => {} })
async function withCostCenter(generate: (costCenter?: string) => void) {
	const { cost_center, can_edit } = await getPayrollCostCenter(props.scope.company)
	if (cost_center) return generate()
	costCenterAsk.value = { open: true, canSave: can_edit, then: generate }
}

function confirmGenerate(batch: PayrollBatch, costCenter?: string) {
	const count = waiting.value[batch] || 0
	const entries = entriesFor(batch)
	const who = batch === "Exited" ? "employees who left in this cycle" : batch === "Regular" ? "employees" : `employees of the ${batch} batch`
	const split = entries > 1 ? ` Their salary structure assignments use ${entries} payroll payable accounts or currencies, so ${entries} payroll entries are created.` : ""
	const again = hasRun(batch) ? " This batch already has a payroll entry in this cycle; the new one pays only those still without a slip." : ""
	dialog.confirm({
		title: batch === "Exited" ? "Generate payroll for exited employees" : batch === "Regular" ? "Generate regular payroll" : `Generate ${batch} payroll`,
		message: `Create the payroll for ${props.scope.company}, ${cycleLabel(props.scope.from, props.scope.to)}? A payroll entry is submitted and draft salary slips are created for ${count} ${who}.${split}${again} Review the Pre-Check Audit first.`,
		confirmLabel: "Generate",
		onConfirm: async () => {
			generating.value = true
			try {
				const result = await generatePayroll(props.scope.company, props.scope.from, props.scope.to, batch, costCenter)
				const names = result.runs?.length ? result.runs : [result.name]
				toast.success(`Payroll ${names.length === 1 ? "entry" : "entries"} ${names.join(", ")} created${generatedNote(result)}`)
				await Promise.all([refresh(), reloadMismatch()])
			} finally {
				generating.value = false
			}
		},
	})
}

function confirmGenerateAll(ready: PayrollBatch[], costCenter?: string) {
	dialog.confirm({
		title: "Generate all batches",
		message: `Create the payroll of ${props.scope.company}, ${cycleLabel(props.scope.from, props.scope.to)}, for each batch with employees waiting: ${ready.join(", ")}? Each batch gets its own payroll entry and draft salary slips. A batch that fails does not stop the others. Review the Pre-Check Audit first.`,
		confirmLabel: "Generate",
		onConfirm: async () => {
			generating.value = true
			try {
				const result = await generatePayrollBatches(props.scope.company, props.scope.from, props.scope.to, costCenter)
				const created = result.outcomes.flatMap((o) => o.runs || [])
				if (created.length) toast.success(`Payroll entries ${created.join(", ")} created${generatedNote(result)}`)
				for (const outcome of result.outcomes.filter((o) => o.error)) {
					// A batch can fail after some of its entries were made; those are kept and named
					const kept = outcome.runs?.length ? ` Kept: ${outcome.runs.join(", ")}.` : ""
					toast.error(`${outcome.batch}: ${outcome.error}${kept}`)
				}
				await Promise.all([refresh(), reloadMismatch()])
			} finally {
				generating.value = false
			}
		},
	})
}

/** Recalculating keeps the slip open and shows it again once done; deleting closes it. */
async function quickAction(action: "recalculate" | "delete", name: string) {
	if (action === "delete") {
		runOne(action, name)
		return
	}
	await apply(action, [name])
	await quickViewRef.value?.reload()
}

function runOne(action: "recalculate" | "delete", name: string) {
	if (action === "delete") {
		dialog.confirm({
			title: "Delete salary slip",
			message: `Delete draft salary slip ${name}?`,
			confirmLabel: "Delete",
			theme: "red",
			onConfirm: async () => {
				if (quickView.value === name) quickView.value = null
				await apply(action, [name])
			},
		})
	} else apply(action, [name])
}

const BULK_MESSAGES = {
	submit: "The slips of each payroll entry are submitted together and its accrual journal entry is booked with them. Slips with a net pay below zero are skipped.",
	recalculate: "Only drafts are changed.",
	delete: "Only drafts are changed.",
}
function runBulk(action: "submit" | "recalculate" | "delete") {
	const verb = { submit: "Submit", recalculate: "Recalculate", delete: "Delete" }[action]
	dialog.confirm({
		title: `${verb} salary slips`,
		message: `${verb} ${selected.value.length} selected salary slips? ${BULK_MESSAGES[action]}`,
		confirmLabel: verb,
		theme: action === "delete" ? "red" : undefined,
		onConfirm: () => apply(action, [...selected.value]),
	})
}

function apply(action: "submit" | "recalculate" | "delete", names: string[]) {
	return report(action, () => updateSlips(action, names))
}

function confirmDeleteNegative() {
	dialog.confirm({
		title: "Delete negative draft slips",
		message: `Delete the ${negativeDrafts.value} draft salary slips of this cycle whose net pay is below zero? Correct their cause, then create them again with Create missing slips on their payroll entry. Submitted slips and slips of exactly zero are kept.`,
		confirmLabel: "Delete",
		theme: "red",
		onConfirm: () => report("negative", () => deleteNegativeSlips(props.scope)),
	})
}

function confirmRecalculateDrafts() {
	dialog.confirm({
		title: "Recalculate draft slips",
		message: `Work out the ${draftCount.value} draft salary slips of this cycle again, from the attendance, leave and salary structures as they are now? Submitted slips are not changed.`,
		confirmLabel: "Recalculate",
		onConfirm: () =>
			report("drafts", async () => {
				const result = await recalculateDraftSlips(props.scope)
				if (result.queued) toast.info(`Recalculating ${result.count} draft slips in the background. Refresh in a few minutes to see them.`)
				return result
			}),
	})
}

/** Runs a bulk action on slips and says how many were done and why any were skipped. */
async function report(action: string, run: () => Promise<BulkResult>) {
	bulk.value = action
	try {
		const result = await run()
		if (result.done.length) toast.success(`${result.done.length} salary slips done`)
		if (result.failed.length) toast.warning(`${result.failed.length} skipped: ${result.failed[0].error}`)
		await refresh()
	} finally {
		bulk.value = null
	}
}

const exportOptions = computed(() => [
	{ label: "Payroll sheet (for reconciliation)", icon: "lucide-file-spreadsheet", onClick: () => download(exportSlips) },
	{ label: "Salary register (by component)", icon: "lucide-table", onClick: () => download(exportSalaryRegister) },
])
/** The file has the slips the table shows, in the same order. */
async function download(exporter: (scope: Scope, slips: string[]) => Promise<unknown>) {
	exporting.value = true
	try {
		await exporter(props.scope, filtered.value.map((s) => s.name))
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}

// Columns: the employee, status and net pay always show; the rest is the user's choice, kept in this browser
const days = (label: string, key: string): Column => ({ key, label, width: "80px", align: "right", sortable: true, format: (v) => formatNumber(v) })
const text = (label: string, key: string): Column => ({ key, label, width: "minmax(110px,1fr)", sortable: true, format: (v) => v || "—" })
const date = (label: string, key: string): Column => ({ key, label, width: "110px", sortable: true, format: (v) => (v ? formatDate(v) : "—") })
const amount = (label: string, key: string): Column => ({ key, label, width: "minmax(110px,1fr)", align: "right", sortable: true, format: (v, r) => formatCurrency(v, r.currency) })
const OPTIONAL: { group: string; column: Column }[] = [
	{ group: "Days", column: days("Work days", "total_working_days") },
	{ group: "Days", column: days("Absent", "absent_days") },
	{ group: "Days", column: days("LWP", "leave_without_pay") },
	{ group: "Days", column: days("Pay days", "payment_days") },
	{ group: "Pay", column: amount("Gross", "gross_pay") },
	{ group: "Pay", column: amount("Deductions", "total_deduction") },
	{ group: "Pay", column: amount("Rounded total", "rounded_total") },
	{ group: "Pay", column: amount("Gross year to date", "gross_year_to_date") },
	{ group: "Employee", column: text("Designation", "designation") },
	{ group: "Employee", column: text("Branch", "branch") },
	{ group: "Employee", column: text("Employment type", "employment_type") },
	{ group: "Employee", column: date("Date of joining", "date_of_joining") },
	{ group: "Employee", column: date("Relieving date", "relieving_date") },
	{ group: "Employee", column: text("Grade", "grade") },
	{ group: "Employee", column: text("Gender", "gender") },
	{ group: "Employee", column: text("Cost center", "payroll_cost_center") },
	{ group: "Employee", column: text("Shift", "default_shift") },
	{ group: "Employee", column: text("Channel", "channel") },
	{ group: "Slip", column: text("Salary structure", "salary_structure") },
	{ group: "Slip", column: date("Posting date", "posting_date") },
	{ group: "Banking", column: text("Paid by", "mode_of_payment") },
	{ group: "Banking", column: text("Bank", "bank_name") },
	{ group: "Banking", column: text("Account number", "bank_account_no") },
]
const DEFAULT_COLUMNS = ["total_working_days", "absent_days", "leave_without_pay", "payment_days", "gross_pay", "total_deduction"]
const COLUMN_PRESETS = [
	{ label: "Default", columns: DEFAULT_COLUMNS },
	{ label: "HR view", columns: ["designation", "branch", "employment_type", "date_of_joining", "grade", "total_working_days", "absent_days", "payment_days"] },
	{ label: "Banking", columns: ["mode_of_payment", "bank_name", "bank_account_no", "gross_pay", "total_deduction"] },
	{ label: "All", columns: OPTIONAL.map((o) => o.column.key) },
]
// Channel is offered only on a site whose employees have one
const hasChannel = computed(() => slips.value.some((s) => s.channel))
const columnOptions = computed<SlipColumnOption[]>(() =>
	OPTIONAL.filter((o) => o.column.key !== "channel" || hasChannel.value).map((o) => ({ key: o.column.key, label: o.column.label, group: o.group }))
)
const STORAGE_KEY = "centhr-slip-columns"
function readColumns(): string[] {
	try {
		const saved = JSON.parse(readStorage(STORAGE_KEY, "null"))
		return Array.isArray(saved) ? saved : DEFAULT_COLUMNS
	} catch {
		return DEFAULT_COLUMNS
	}
}
const chosenColumns = ref<string[]>(readColumns())
watch(chosenColumns, (value) => writeStorage(STORAGE_KEY, JSON.stringify(value)))

const columns = computed<Column[]>(() => [
	{ key: "employee", label: "Employee", width: "minmax(200px,1.8fr)", sortable: true },
	{ key: "status", label: "Status", width: "100px", sortable: true },
	...(reconciled.value?.rows?.length ? [{ key: "excel", label: "Excel", width: "140px", sortable: true } as Column] : []),
	...OPTIONAL.filter((o) => chosenColumns.value.includes(o.column.key)).map((o) => o.column),
	// Advance recovery is part of the deductions; shown apart, as it is not a cost of the salary
	...(hasAdvanceDeductions.value ? [amount("IOU deduction", "iou_deduction")] : []),
	{ key: "net_pay", label: "Net pay", width: "minmax(120px,1fr)", align: "right", sortable: true },
	{ key: "actions", label: "", width: "84px", align: "right" },
])
</script>
